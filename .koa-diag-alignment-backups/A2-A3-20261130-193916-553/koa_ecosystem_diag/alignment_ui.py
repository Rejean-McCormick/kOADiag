"""Early A1 inventory view. No compatibility calculation or native validation."""
from __future__ import annotations
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog
from .version_inventory import observe, Cancelled
from .alignment_cli import validate, save


class AlignmentView(ttk.Frame):
    def __init__(self, parent, rootvar):
        super().__init__(parent)
        self.rootvar = rootvar
        self.messages = queue.Queue(); self.cancel = threading.Event()
        self.busy = False; self.result = None
        self.status = tk.StringVar(value='Observation locale uniquement — aucune compatibilité évaluée.')
        self.query = tk.StringVar(); self.scope = tk.StringVar(value='Tous')
        toolbar = ttk.Frame(self); toolbar.pack(fill='x', padx=12, pady=8)
        ttk.Label(toolbar, text='Racine C0').pack(side='left')
        ttk.Entry(toolbar, textvariable=rootvar, width=38).pack(side='left', padx=5)
        self.start_btn = ttk.Button(toolbar, text='Observer', command=self.start); self.start_btn.pack(side='left', padx=4)
        self.cancel_btn = ttk.Button(toolbar, text='Annuler', command=self.request_cancel, state='disabled'); self.cancel_btn.pack(side='left')
        self.save_btn = ttk.Button(toolbar, text='Exporter JSON privé…', command=self.export, state='disabled'); self.save_btn.pack(side='left', padx=4)
        ttk.Label(self, textvariable=self.status, wraplength=1100).pack(anchor='w', padx=12)
        progress_panel = ttk.Frame(self); progress_panel.pack(fill='x', padx=12, pady=(6,2))
        self.progress_value = tk.DoubleVar(value=0)
        self.progress_text = tk.StringVar(value='Prêt — 0 %')
        self.progress_bar = ttk.Progressbar(progress_panel, mode='determinate', maximum=100, variable=self.progress_value)
        self.progress_bar.pack(side='left', fill='x', expand=True)
        ttk.Label(progress_panel, textvariable=self.progress_text, width=26, anchor='e').pack(side='right', padx=(8,0))
        filters = ttk.Frame(self); filters.pack(fill='x', padx=12, pady=6)
        ttk.Label(filters, text='Recherche').pack(side='left')
        ttk.Entry(filters, textvariable=self.query, width=30).pack(side='left', padx=6)
        ttk.Combobox(filters, textvariable=self.scope, values=('Tous','C0','COMPANION'), state='readonly', width=13).pack(side='left')
        self.query.trace_add('write', lambda *_: self.render()); self.scope.trace_add('write', lambda *_: self.render())
        panel = ttk.Frame(self); panel.pack(fill='both', expand=True, padx=12, pady=6)
        cols = ('repo','component','scope','local','revision','remote','release','target','qualified','dirty','coverage','compat')
        self.tree = ttk.Treeview(panel, columns=cols, show='headings', selectmode='browse')
        titles = ('Dépôt','Composante','Périmètre','Locale','SHA HEAD','Distante','Publiée','Cible','Qualifiée','Git','Couverture','Compatibilité')
        for col, title in zip(cols, titles):
            self.tree.heading(col, text=title); self.tree.column(col, width=210 if col in ('repo','component') else 115, stretch=False)
        for code, color in [('MISSING','#fce1e2'),('DIRTY','#e1efff'),('UNKNOWN','#e8e8e8'),('PARTIAL','#fff1d8')]:
            self.tree.tag_configure(code, background=color, foreground='#182d38')
        sy = ttk.Scrollbar(panel, orient='vertical', command=self.tree.yview); sx = ttk.Scrollbar(panel, orient='horizontal', command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.tree.grid(row=0,column=0,sticky='nsew'); sy.grid(row=0,column=1,sticky='ns'); sx.grid(row=1,column=0,sticky='ew')
        panel.rowconfigure(0,weight=1); panel.columnconfigure(0,weight=1)
        self.details = tk.Text(self, height=7, wrap='word', state='disabled'); self.details.pack(fill='x', padx=12, pady=(0,8))
        self.tree.bind('<<TreeviewSelect>>', self.show_details)
        self.after(120, self.poll)

    def request_cancel(self):
        if self.busy:
            self.cancel.set()
            self.cancel_btn.configure(state='disabled')
            self.status.set('Annulation demandée — fin de l’opération locale en cours…')

    def start(self):
        if self.busy: return
        root = self.rootvar.get().strip()
        if not root:
            self.status.set('Racine requise.'); return
        self.busy=True; self.cancel.clear(); self.result=None; self.render()
        self.start_btn.configure(state='disabled'); self.cancel_btn.configure(state='normal'); self.save_btn.configure(state='disabled')
        self.progress_value.set(0); self.progress_text.set('Préparation — 0 %')
        self.status.set('Lecture des registres C0…')
        def worker():
            try:
                result=observe(root, stop=self.cancel.is_set, progress=lambda i,n,r:self.messages.put(('progress',(i,n,r))))
                validate(result[0]); self.messages.put(('done',result))
            except Cancelled: self.messages.put(('cancel',None))
            except Exception as exc: self.messages.put(('error',type(exc).__name__))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            while True:
                kind, data = self.messages.get_nowait()
                if kind=='progress':
                    if self.cancel.is_set(): continue
                    completed, total, repo = data
                    percent = completed * 100 // total if total else 0
                    # 100% is reserved for a successfully validated inventory.
                    percent = min(percent, 99)
                    self.progress_value.set(percent)
                    self.progress_text.set(f'{completed}/{total} dépôts — {percent} %')
                    if repo is None:
                        self.status.set('Collecte terminée — validation du format de l’inventaire…')
                    else:
                        self.status.set(f'Observation locale : {repo} ({completed+1}/{total})')
                else:
                    self.busy=False; self.start_btn.configure(state='normal'); self.cancel_btn.configure(state='disabled')
                    if kind=='done' and not self.cancel.is_set():
                        self.result=data; self.render(); self.save_btn.configure(state='normal')
                        count = data[1]['registry_count']
                        self.progress_value.set(100); self.progress_text.set(f'{count}/{count} dépôts — 100 %')
                        self.status.set(f'{data[1]["registry_count"]} dépôts — {data[0]["as_of"]} — compatibilité NON ÉVALUÉE ; références distantes non interrogées.')
                    elif kind=='error' and not self.cancel.is_set():
                        self.progress_text.set('Échec — scan incomplet')
                        self.status.set('Observation échouée : '+str(data))
                    else:
                        self.progress_text.set('Annulé — scan incomplet')
                        self.status.set('Observation annulée ; aucun résultat enregistré.')
        except queue.Empty: pass
        self.after(120,self.poll)

    def render(self):
        for item in self.tree.get_children(): self.tree.delete(item)
        self.details.configure(state='normal'); self.details.delete('1.0','end'); self.details.configure(state='disabled')
        if not self.result: return
        for row in self.result[0]['components']:
            if self.scope.get()!='Tous' and row['scope']!=self.scope.get(): continue
            if self.query.get().casefold() not in row['id'].casefold(): continue
            local=row['positions']['local'] or {}; dirty=row['dirty']; coverage=row['coverage']
            tag=coverage if coverage in ('MISSING','UNKNOWN') else dirty if dirty=='DIRTY' else 'PARTIAL'
            self.tree.insert('', 'end', iid=row['id'], tags=(tag,), values=(row['repo_id'].split('/')[-1],row['id'].split('::')[-1] if '::' in row['id'] else '(dépôt)', row['scope'],local.get('version') or 'Inconnue', (local.get('revision') or '—')[:12], 'Inconnue','Inconnue','Inconnue','Inconnue',dirty,coverage,'NON ÉVALUÉE'))

    def show_details(self, _=None):
        selected=self.tree.selection()
        if not selected or not self.result: return
        rid=selected[0].split('::')[0]
        record=next((r for r in self.result[1]['repositories'] if r['repo_id']==rid),None)
        if record is None: return
        import json
        self.details.configure(state='normal'); self.details.delete('1.0','end'); self.details.insert('1.0',json.dumps(record,ensure_ascii=False,indent=2)); self.details.configure(state='disabled')

    def export(self):
        if not self.result or self.busy: return
        folder=filedialog.askdirectory(title='Choisir un dossier privé de rapports')
        if not folder: return
        try: self.status.set('Export local : '+str(save(*self.result,folder)))
        except Exception as exc: self.status.set('Export refusé : '+type(exc).__name__)
