"""A2/A3 local analysis view; no automatic qualification or owner execution."""
from __future__ import annotations
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog
from .tk_lifecycle import owned_after
from .version_inventory import observe, Cancelled
from .alignment_cli import validate, save, validate_analysis
from .alignment_analysis import analyse, load_reference
from .alignment_history import history_directory, latest_reference, archive, csv_export, load_run
from .alignment_views import show_matrix, show_history, show_simulation


class AlignmentView(ttk.Frame):
    def __init__(self, parent, rootvar):
        super().__init__(parent)
        self.rootvar = rootvar
        self.messages = queue.Queue(); self.cancel = threading.Event()
        self.busy = False; self.result = None; self.analysis = None; self.reference = None; self.reference_path = None; self.skip_reference=False; self.active_root=None
        self.status = tk.StringVar(value='Observation locale uniquement — aucune compatibilité évaluée.')
        self.query = tk.StringVar(); self.scope = tk.StringVar(value='Tous'); self.filter_status = tk.StringVar(value='Tous')
        self.reference_label = tk.StringVar(value='Référence : dernière observation archivée automatiquement')
        self.summary = tk.StringVar(value='')
        toolbar = ttk.Frame(self); toolbar.pack(fill='x', padx=12, pady=8)
        ttk.Label(toolbar, text='Racine C0').pack(side='left')
        ttk.Entry(toolbar, textvariable=rootvar, width=38).pack(side='left', padx=5)
        self.start_btn = ttk.Button(toolbar, text='Observer', command=self.start); self.start_btn.pack(side='left', padx=4)
        self.cancel_btn = ttk.Button(toolbar, text='Annuler', command=self.request_cancel, state='disabled'); self.cancel_btn.pack(side='left')
        self.save_btn = ttk.Button(toolbar, text='Exporter JSON privé…', command=self.export, state='disabled'); # Export accessible from the actions menu.
        self.plan_btn=ttk.Button(toolbar,text='Plan d’action…',command=self.show_plan,state='disabled'); # Plan accessible from the actions menu.
        refpanel = ttk.Frame(self)
        self.ref_btn=ttk.Button(refpanel,text='Choisir référence…',command=self.choose_reference); self.ref_btn.pack(side='left')
        self.clear_btn=ttk.Button(refpanel,text='Effacer',command=self.clear_reference); self.clear_btn.pack(side='left',padx=4)
        ttk.Label(refpanel,textvariable=self.reference_label).pack(side='left',padx=6)
        tools=ttk.Frame(self); tools.pack(fill='x',padx=12,pady=(0,4))
        self.history_btn=ttk.Button(tools,text='Historique / baselines…',command=self.open_history); # History accessible from the actions menu and sidebar.
        def reference_options():
            if refpanel.winfo_manager():refpanel.pack_forget()
            else:refpanel.pack(fill='x',padx=12,pady=(0,4),before=tools)
        ttk.Button(tools,text='Référence du scan…',command=reference_options).pack(side='left',padx=4)
        self.matrix_btn=ttk.Button(tools,text='Matrice des dépendances…',command=lambda:show_matrix(self,self.result,self.analysis),state='disabled'); self.matrix_btn.pack(side='left',padx=4)
        self.sim_btn=ttk.Button(tools,text='Simulation…',command=lambda:show_simulation(self,self.result,self.analysis),state='disabled'); # Simulation accessible from the actions menu.
        self.csv_btn=ttk.Button(tools,text='Exporter CSV privé…',command=self.export_csv,state='disabled'); # CSV accessible from the actions menu.
        self.release_btn=ttk.Button(tools,text='Preuves d’alignement…',command=self.open_release,state='disabled'); # Proofs accessible from the actions menu.
        more=ttk.Menubutton(tools,text='Actions et exports…');menu=tk.Menu(more,tearoff=False)
        secondary=[self.plan_btn,self.save_btn,self.csv_btn,self.release_btn,self.sim_btn,self.history_btn]
        def menu_state():
            for i,b in enumerate(secondary):menu.entryconfigure(i,state='disabled' if b.instate(['disabled']) else 'normal')
        for b in secondary:menu.add_command(label=b.cget('text'),command=b.invoke)
        menu.configure(postcommand=menu_state);more.configure(menu=menu);more.pack(side='left',padx=5)
        columns=ttk.Menubutton(tools,text='Colonnes…');cm=tk.Menu(columns,tearoff=False);columns.configure(menu=cm);columns.pack(side='left',padx=5)
        from .alignment_operations_ui import OperationsPanel
        self.operations=OperationsPanel(self,self); self.operations.pack(fill='x',padx=12,pady=3)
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
        ttk.Combobox(filters,textvariable=self.filter_status,values=('Tous','MISALIGNED','BLOCKED','REVALIDATE','UNKNOWN','CANDIDATE','IMPACT','CHANGED'),state='readonly',width=16).pack(side='left',padx=6)
        self.filter_status.trace_add('write',lambda *_:self.render())
        ttk.Label(self,textvariable=self.summary,wraplength=1200).pack(anchor='w',padx=12)
        self.query.trace_add('write', lambda *_: self.render()); self.scope.trace_add('write', lambda *_: self.render())
        panel = ttk.Frame(self); panel.pack(fill='both', expand=True, padx=12, pady=6)
        cols = ('repo','component','scope','local','revision','remote','release','target','qualified','dirty','coverage','compat','change','impact')
        self.tree = ttk.Treeview(panel, columns=cols, show='tree headings', selectmode='browse')
        titles = ('Dépôt','Composante','Périmètre','Locale','SHA HEAD','Distante','Publiée','Cible','Qualifiée','Git','Couverture','Alignement','Évolution','Impact potentiel')
        for col, title in zip(cols, titles):
            self.tree.heading(col, text=title); self.tree.column(col, width=210 if col in ('repo','component') else 115, stretch=False)
        self.tree.heading('#0',text='Dépôt'); self.tree.column('#0',width=175,minwidth=110,stretch=True)
        self.column_order=('local','compat','change','impact','dirty','revision','scope','coverage','remote','release','target','qualified')
        self.column_vars={key:tk.BooleanVar(self,value=key in ('local','compat','change','impact','dirty')) for key in self.column_order}
        def set_columns():self.tree.configure(displaycolumns=tuple(k for k in self.column_order if self.column_vars[k].get()))
        for key in self.column_order:cm.add_checkbutton(label=self.tree.heading(key,'text'),variable=self.column_vars[key],command=set_columns)
        set_columns()
        self.tree.column('repo',width=180); self.tree.column('component',width=180); self.tree.column('compat',width=112); self.tree.column('change',width=96); self.tree.column('impact',width=100); self.tree.column('local',width=110); self.tree.column('dirty',width=75)
        for code, color in [('MISSING','#fce1e2'),('DIRTY','#e1efff'),('UNKNOWN','#e8e8e8'),('PARTIAL','#fff1d8'),('MISALIGNED','#f6cccc'),('BLOCKED','#ead9fa'),('REVALIDATE','#ffe3b3'),('IMPACT','#e1efff'),('CHANGED','#d7e7ff'),('CANDIDATE','#fff1d8')]:
            self.tree.tag_configure(code, background=color, foreground='#182d38')
        sy = ttk.Scrollbar(panel, orient='vertical', command=self.tree.yview); sx = ttk.Scrollbar(panel, orient='horizontal', command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.tree.grid(row=0,column=0,sticky='nsew'); sy.grid(row=0,column=1,sticky='ns'); sx.grid(row=1,column=0,sticky='ew')
        panel.rowconfigure(0,weight=1); panel.columnconfigure(0,weight=1)
        detail_panel=ttk.Frame(self); detail_panel.pack(side='bottom',fill='x',padx=12,pady=(0,8),before=panel)
        self.details = tk.Text(detail_panel, height=4, wrap='word', state='disabled'); self.details.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(detail_panel,orient='vertical',command=self.details.yview); scroll.pack(side='right',fill='y'); self.details.configure(yscrollcommand=scroll.set)
        self.tree.bind('<<TreeviewSelect>>', self.show_details)
        owned_after(self, 120, self.poll)
        self.rootvar.trace_add('write',self.root_changed)

    def root_changed(self,*_):
        from pathlib import Path
        current=self.rootvar.get().strip()
        try:
            if self.active_root and current and Path(current).resolve()==Path(self.active_root).resolve():return
        except (OSError,ValueError):pass
        if self.busy:self.request_cancel()
        self.reference_path=None;self.reference=None;self.skip_reference=False
        self.reference_label.set('Référence : dernière archive de la racine sélectionnée')
        self.result=None;self.analysis=None;self.summary.set('');self.render()
        for b in (self.save_btn,self.plan_btn,self.matrix_btn,self.sim_btn,self.csv_btn,self.release_btn):b.configure(state='disabled')
        if not self.busy:self.progress_value.set(0);self.progress_text.set('Prêt — 0 %');self.status.set('Racine modifiée — consulter les archives ou observer à la demande.')

    def choose_reference(self):
        if self.busy: return
        folder=filedialog.askdirectory(title='Choisir le dossier d’une observation exportée (avec SHA256SUMS.json)')
        if folder:
            # File reading/validation happens in the worker, not the UI thread.
            self.reference_path=folder; self.reference=None; self.skip_reference=False
            self.reference_label.set('Référence : dossier choisi — sera vérifié au scan')

    def clear_reference(self):
        if self.busy: return
        self.reference_path=None; self.reference=None; self.skip_reference=True
        self.reference_label.set('Référence : aucune pour le prochain scan')

    def request_cancel(self):
        if self.busy:
            self.cancel.set()
            self.cancel_btn.configure(state='disabled')
            self.status.set('Annulation demandée — fin de l’opération locale en cours…')

    def start(self):
        if self.busy or self.operations.busy or self.operations.other_busy() or self.operations.sync_panel.busy:
            self.status.set('Autre opération en cours — aucun nouveau scan lancé.'); return
        root = self.rootvar.get().strip()
        if not root:
            self.status.set('Racine requise.'); return
        refpath=self.reference_path; skip=self.skip_reference; self.active_root=root
        try:
            from .alignment_qualification import private_base
            base=private_base(root)
        except (OSError,ValueError) as exc:
            self.status.set('Racine invalide : '+type(exc).__name__); return
        self.busy=True; self.cancel.clear(); self.result=None; self.analysis=None; self.render(); self.summary.set(''); self.operations.started()
        self.ref_btn.configure(state='disabled'); self.clear_btn.configure(state='disabled')
        self.start_btn.configure(state='disabled'); self.cancel_btn.configure(state='normal'); self.save_btn.configure(state='disabled'); self.plan_btn.configure(state='disabled')
        for b in (self.matrix_btn,self.sim_btn,self.csv_btn,self.history_btn,self.release_btn): b.configure(state='disabled')
        self.progress_value.set(0); self.progress_text.set('Préparation — 0 %')
        self.status.set('Lecture des registres C0…')
        def worker():
            try:
                if refpath:
                    rr,aa=load_run(refpath); ref=(*rr,aa[2] if aa else None)
                else: ref=None if skip else latest_reference(base)
                result=observe(root, stop=self.cancel.is_set, progress=lambda i,n,r:self.messages.put(('progress',(i,n,r))))
                validate(result[0])
                analysis=analyse(root,*result,reference=ref,stop=self.cancel.is_set,progress=lambda i,n,r:self.messages.put(('analysis_progress',(i,n,r))),verify_progress=lambda i,n,r:self.messages.put(('verification_progress',(i,n,r))))
                validate_analysis(result[0],*analysis); self.messages.put(('done',(result,analysis,ref)))
            except Cancelled: self.messages.put(('cancel',None))
            except Exception as exc: self.messages.put(('error',type(exc).__name__))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            while True:
                kind, data = self.messages.get_nowait()
                if kind in ('progress','analysis_progress','verification_progress'):
                    if self.cancel.is_set(): continue
                    completed, total, repo = data
                    percent = completed * 100 // total if total else 0
                    # 100% is reserved for a successfully validated inventory.
                    percent = min(99, percent*70//100 if kind=='progress' else 70+percent*15//100 if kind=='analysis_progress' else 85+percent*14//100)
                    percent=max(percent,int(self.progress_value.get()))
                    self.progress_value.set(percent)
                    self.progress_text.set(f'{completed}/{total} dépôts — {percent} %')
                    if repo is None:
                        self.status.set('Vérification des entrées et analyse des impacts…' if kind=='analysis_progress' else 'Inventaire terminé — collecte des dépendances…')
                    else:
                        phase={'progress':'Observation locale','analysis_progress':'Dépendances','verification_progress':'Vérification des révisions'}[kind]
                        self.status.set(f'{phase} : {repo} ({completed+1}/{total})')
                else:
                    self.busy=False; self.history_btn.configure(state='normal'); self.start_btn.configure(state='normal'); self.cancel_btn.configure(state='disabled'); self.ref_btn.configure(state='normal'); self.clear_btn.configure(state='normal')
                    if kind=='done' and not self.cancel.is_set():
                        self.result,self.analysis,ref=data; self.render();
                        for b in (self.matrix_btn,self.sim_btn,self.csv_btn,self.release_btn): b.configure(state='normal')
                        self.save_btn.configure(state='normal'); self.plan_btn.configure(state='normal')
                        count = self.result[1]['registry_count']
                        extra=self.analysis[2]; statuses=list(extra['repository_status'].values())
                        self.summary.set(f"{len(self.analysis[0]['edges'])} dépendances candidates · {len(extra['historical_flows'])} flux historiques · {len(extra['changes'])} modifiés · {len(extra['potential_impacts'])} impacts potentiels · {statuses.count('MISALIGNED')} à aligner · {statuses.count('REVALIDATE')} à vérifier · {statuses.count('BLOCKED')} bloqués · {len(extra['candidate_discrepancies'])} écarts candidats")
                        if not self.reference_path:
                            self.skip_reference=False
                            self.reference_label.set('Référence du prochain scan : dernière archive locale')
                        else:
                            self.reference_label.set('Référence fixée : '+ref[0]['run_id'])
                        self.progress_value.set(100); self.progress_text.set(f'{count}/{count} dépôts — 100 %')
                        self.status.set(f'{count} dépôts — couverture PARTIELLE, aucune qualification ; référence comparée : {extra["reference_run_id"] or "aucune"}.')
                        try:
                            from .alignment_qualification import private_base
                            archive(private_base(self.active_root),self.result,self.analysis)
                            self.status.set(self.status.get()+' Archive locale enregistrée.')
                            self.operations.finished(True)
                        except Exception as exc:
                            self.status.set(self.status.get()+' Archive ou suivi en erreur : '+type(exc).__name__)
                            self.operations.finished(False)
                    elif kind=='error' and not self.cancel.is_set():
                        self.progress_text.set('Échec — scan incomplet')
                        self.status.set('Observation échouée : '+str(data)); self.operations.finished(False)
                    else:
                        self.progress_text.set('Annulé — scan incomplet')
                        self.status.set('Observation annulée ; aucun résultat enregistré.'); self.operations.finished(False)
        except queue.Empty: pass
        owned_after(self, 120, self.poll)

    def render(self):
        for item in self.tree.get_children(): self.tree.delete(item)
        self.details.configure(state='normal'); self.details.delete('1.0','end'); self.details.configure(state='disabled')
        if not self.result: return
        groups={}
        for row in self.result[0]['components']: groups.setdefault(row['repo_id'],[]).append(row)
        for rid,rows in groups.items():
            parent=next((r for r in rows if r['component_kind']=='repository'),None)
            if parent is None: continue
            if self.scope.get()!='Tous' and parent['scope']!=self.scope.get(): continue
            matches=[r for r in rows if self.query.get().casefold() in r['id'].casefold()]
            if not matches: continue
            for row in [parent]+[r for r in rows if r is not parent and (not self.query.get() or r in matches or parent in matches)]:
                local=row['positions']['local'] or {}; dirty=row['dirty']; coverage=row['coverage']
                extra=self.analysis[2] if self.analysis else {}; rid=row['repo_id']
                status=extra.get('repository_status',{}).get(rid,'UNKNOWN')
                changed=rid in extra.get('changes',{}); impacted=rid in extra.get('potential_impacts',{}); candidate=rid in extra.get('candidate_discrepancies',{})
                choice=self.filter_status.get()
                if choice!='Tous' and not (choice==status or choice=='IMPACT' and impacted or choice=='CHANGED' and changed or choice=='CANDIDATE' and candidate): continue
                tag=status if status!='UNKNOWN' else coverage if coverage in ('MISSING','UNKNOWN') else 'CANDIDATE' if candidate else 'CHANGED' if changed else 'IMPACT' if impacted else dirty if dirty=='DIRTY' else 'UNKNOWN'
                label={'MISALIGNED':'À aligner','BLOCKED':'Bloqué','REVALIDATE':'À revalider','UNKNOWN':'Inconnu'}[status]
                if status=='UNKNOWN' and candidate: label='Écart candidat'
                version=local.get('version') or 'Inconnue'
                if row is parent and not local.get('version'):
                    packages=[(r['positions']['local'] or {}).get('version') for r in rows if r is not parent]
                    if len(packages)==1 and packages[0]: version=packages[0]+' (pkg)'
                    elif packages: version=f'{len(packages)} packages'
                self.tree.insert('' if row is parent else parent['id'], 'end', iid=row['id'], text=rid.split('/')[-1] if row is parent else row['id'].split('::')[-1], open=bool(self.query.get()), tags=(tag,), values=(row['repo_id'].split('/')[-1],row['id'].split('::')[-1] if '::' in row['id'] else '(dépôt)', row['scope'],version, (local.get('revision') or '—')[:12], 'Inconnue','Inconnue','Inconnue','Inconnue',dirty,coverage,label,'Modifié' if changed else 'Dirty' if dirty=='DIRTY' else '—','Potentiel' if impacted else '—'))

    def show_details(self, _=None):
        selected=self.tree.selection()
        if not selected or not self.result: return
        rid=selected[0].split('::')[0]
        record=next((r for r in self.result[1]['repositories'] if r['repo_id']==rid),None)
        if record is None: return
        import json
        if self.analysis:
            deps,report,extra=self.analysis
            byid={r['edge_id']:r for r in report['results']}
            relevant=[e for e in deps['edges'] if e['consumer'].split('::')[0]==rid or e['provider'].split('::')[0]==rid]
            record={'repository':record,'status':extra['repository_status'].get(rid),'changes':extra['changes'].get(rid,[]),'uncertainties':extra['uncertainties'].get(rid,[]),'potential_impacts':extra['potential_impacts'].get(rid,{}),'dependencies':[{'edge':e,'result':byid[e['edge_id']],'observation':extra['observations'][e['edge_id']]} for e in relevant],'actions':[a for a in report['actions'] if a['owner']==rid],'historical_flows':[f for f in extra['historical_flows'] if rid in (f['source'],f['target'])],'gaps':[g for g in extra['gaps'] if g['repo_id'] in (None,rid)]}
        self.details.configure(state='normal'); self.details.delete('1.0','end'); self.details.insert('1.0',json.dumps(record,ensure_ascii=False,indent=2)); self.details.configure(state='disabled')

    def show_plan(self):
        if not self.analysis or self.busy: return
        deps,report,extra=self.analysis; byid={e['edge_id']:e for e in deps['edges']}
        window=tk.Toplevel(self); window.title('Plan de revue et d’alignement — non qualifié'); window.geometry('1000x620')
        panel=ttk.Frame(window); panel.pack(fill='both',expand=True,padx=12,pady=12)
        text=tk.Text(panel,wrap='word'); text.pack(side='left',fill='both',expand=True)
        scrollbar=ttk.Scrollbar(panel,orient='vertical',command=text.yview); scrollbar.pack(side='right',fill='y'); text.configure(yscrollcommand=scrollbar.set)
        lines=['Plan indicatif : aucune commande propriétaire lancée.', 'Les actions REVIEW ne sont pas des migrations obligatoires.', 'Les cycles sont des lots à coordonner, sans ordre interne imposé.','']
        for group in extra['coordination_cycles']: lines.append('CYCLE : '+ ' ↔ '.join(group))
        for i,a in enumerate(report['actions'],1):
            e=byid[a['edge_ids'][0]]; lines.extend([f'{i}. {a["kind"]} — {a["owner"]}',f'    {e["capability"]} ← {e["provider"]}', '    '+', '.join(a['reasons'])])
        lines.append('\nFlux historiques à revoir (sens de dépendance non déduit) :')
        for f in extra['historical_flows']:
            if f['reason'] not in ('FLOW_NOT_DEPENDENCY','INACTIVE_REVIEW'):
                lines.append(f'{f["source_label"]} → {f["target_label"]} | {f["contract"]} | {f["reason"]}')
        if extra['retired_dependencies']:
            lines.append('\nDépendances précédemment observées, non retrouvées :')
            for r in extra['retired_dependencies']: lines.append(f'{r["consumer_repo"]} → {r["provider_repo"]}')
        text.insert('1.0','\n'.join(lines)); text.configure(state='disabled')

    def export(self):
        if not self.result or self.busy: return
        folder=filedialog.askdirectory(title='Choisir un dossier privé de rapports')
        if not folder: return
        try: self.status.set('Export local : '+str(save(*self.result,folder,analysis=self.analysis)))
        except Exception as exc: self.status.set('Export refusé : '+type(exc).__name__)

    def open_history(self):
        if self.busy: return
        from tkinter import messagebox
        def use(path):
            self.reference_path=str(path); self.skip_reference=False
            self.reference_label.set('Référence fixée : '+path.name)
        try: show_history(self,history_directory(self.rootvar.get()),use)
        except Exception as exc: messagebox.showerror('Historique',str(exc),parent=self)

    def export_csv(self):
        if self.busy or not self.result: return
        path=filedialog.asksaveasfilename(title='Exporter CSV privé (nouveau fichier)',defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if not path: return
        try: self.status.set('Export CSV local : '+str(csv_export(path,self.result,self.analysis)))
        except Exception as exc: self.status.set('Export CSV refusé : '+type(exc).__name__)

    def open_release(self):
        if self.busy or not self.result or not self.analysis: return
        from .alignment_release_ui import open_release
        open_release(self,self.active_root,self.result,self.analysis)
