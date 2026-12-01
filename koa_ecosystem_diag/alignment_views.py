"""A4/A5 Tk views, operating only on archived or in-memory observations."""
from __future__ import annotations
import json
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from .alignment_history import matrix_data, list_runs, load_run, compare, simulate, create_baseline, load_baseline

COLORS={'MISALIGNED':'#f6b5b5','BLOCKED':'#dcc5f3','REVALIDATE':'#ffd38b','UNKNOWN':'#e5e7eb','NOT_APPLICABLE':'#dbeafe','ALIGNED':'#bfe7cd'}
ORDER={'MISALIGNED':5,'BLOCKED':4,'REVALIDATE':3,'UNKNOWN':2,'NOT_APPLICABLE':1,'ALIGNED':0}
SYMBOL={'MISALIGNED':'!','BLOCKED':'B','REVALIDATE':'R','UNKNOWN':'?','NOT_APPLICABLE':'N','ALIGNED':'V'}


def text_window(parent,title,value):
    win=tk.Toplevel(parent); win.title(title); win.geometry('1000x650')
    box=tk.Text(win,wrap='word'); bar=ttk.Scrollbar(win,orient='vertical',command=box.yview); box.configure(yscrollcommand=bar.set)
    bar.pack(side='right',fill='y'); box.pack(fill='both',expand=True)
    box.insert('1.0',value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2)); box.configure(state='disabled')
    return win


def show_matrix(parent,result,analysis):
    ids,cells=matrix_data(result,analysis)
    win=tk.Toplevel(parent); win.title('Matrice — consommateur (ligne) → fournisseur (colonne)'); win.geometry('1200x760')
    ttk.Label(win,text='Dépendances observées seulement · ! À aligner | B Bloqué | R À revalider | ? Inconnu | N Non applicable | — Non observé (pas une preuve d’absence)',wraplength=1100).pack(anchor='w',padx=10,pady=6)
    bar=ttk.Frame(win); bar.pack(fill='x',padx=10)
    query=tk.StringVar(); ttk.Label(bar,text='Filtrer les deux axes').pack(side='left'); ttk.Entry(bar,textvariable=query,width=35).pack(side='left',padx=6)
    related=tk.BooleanVar(value=False); ttk.Checkbutton(bar,text='Dépôts avec dépendances observées seulement',variable=related).pack(side='left')
    pane=ttk.Frame(win); pane.pack(fill='both',expand=True)
    canvas=tk.Canvas(pane,background='white',highlightthickness=0); sx=ttk.Scrollbar(pane,orient='horizontal',command=canvas.xview); sy=ttk.Scrollbar(pane,orient='vertical',command=canvas.yview); canvas.configure(xscrollcommand=sx.set,yscrollcommand=sy.set)
    canvas.grid(row=0,column=0,sticky='nsew'); sx.grid(row=1,column=0,sticky='ew'); sy.grid(row=0,column=1,sticky='ns'); pane.rowconfigure(0,weight=1); pane.columnconfigure(0,weight=1)
    label=tk.StringVar(value='Sélectionner une cellule pour consulter les contrats.'); ttk.Label(win,textvariable=label,wraplength=1100).pack(anchor='w',padx=10,pady=5)
    shown=[]; left=230; top=170; cell=34
    def draw(*_):
        canvas.delete('all'); shown[:]=[r for r in ids if query.get().casefold() in r.casefold() and (not related.get() or any(r in k for k in cells))]
        for i,r in enumerate(shown):
            canvas.create_text(left-5,top+i*cell+cell/2,text=r.split('/')[-1],anchor='e',fill='#162d39')
            canvas.create_text(left+i*cell+cell/2,top-6,text=r.split('/')[-1],angle=90,anchor='w',fill='#162d39')
        for i,c in enumerate(shown):
            for j,p in enumerate(shown):
                rows=cells.get((c,p),[]); status=max((r['result']['status'] for r in rows),key=ORDER.get) if rows else None
                x=left+j*cell; y=top+i*cell
                canvas.create_rectangle(x,y,x+cell,y+cell,fill=COLORS[status] if status else ('#e2e8f0' if c==p else '#fafafa'),outline='#d9dfe4')
                if rows: canvas.create_text(x+cell/2,y+cell/2,text=SYMBOL[status]+str(len(rows)),fill='#172d37')
        canvas.configure(scrollregion=(0,0,left+cell*len(shown)+20,top+cell*len(shown)+20)); canvas.xview_moveto(0); canvas.yview_moveto(0)
    def select(event):
        i=int((canvas.canvasy(event.y)-top)//cell); j=int((canvas.canvasx(event.x)-left)//cell)
        if 0<=i<len(shown) and 0<=j<len(shown):
            c,p=shown[i],shown[j]; rows=cells.get((c,p),[]); label.set(f'{c} → {p} : {len(rows)} dépendances observées')
            if rows: text_window(win,'Détail de la frontière — non qualifié',rows)
    canvas.bind('<Button-1>',select); query.trace_add('write',draw); related.trace_add('write',draw); draw()
    return win


def show_history(parent,base,use_reference):
    win=tk.Toplevel(parent); win.title('Historique privé des observations'); win.geometry('900x560')
    ttk.Label(win,text=str(base),wraplength=850).pack(anchor='w',padx=8,pady=8)
    paths=list_runs(base); lookup={p.name:p for p in paths}; values=list(lookup)
    old=tk.StringVar(value=values[1] if len(values)>1 else (values[0] if values else '')); new=tk.StringVar(value=values[0] if values else '')
    for title,var in [('Avant / référence',old),('Après / observation',new)]:
        row=ttk.Frame(win); row.pack(fill='x',padx=8,pady=5); ttk.Label(row,text=title,width=22).pack(side='left'); ttk.Combobox(row,textvariable=var,values=values,state='readonly',width=40).pack(side='left')
    def guarded(fn):
        try: fn()
        except Exception as exc: messagebox.showerror('Historique',f'Opération refusée : {type(exc).__name__} — {exc}',parent=win)
    def reference():
        p=lookup[old.get()]; load_run(p); use_reference(p); win.destroy()
    def baseline():
        name=simpledialog.askstring('Baseline candidate','Nom de la configuration (aucune qualification) :',parent=win)
        if name is not None: messagebox.showinfo('Baseline candidate',str(create_baseline(base,lookup[new.get()],name)),parent=win)
    for label,fn in [('Comparer les deux observations',lambda:text_window(win,'Comparaison historique — impacts potentiels',compare(load_run(lookup[old.get()]),load_run(lookup[new.get()])))),('Utiliser Avant comme référence du prochain scan',reference),('Consulter la matrice de Après',lambda:show_matrix(win,*load_run(lookup[new.get()]))),('Créer une baseline candidate de Après',baseline)]:
        ttk.Button(win,text=label,command=lambda f=fn:guarded(f),state='normal' if values else 'disabled').pack(anchor='w',padx=8,pady=4)
    ttk.Button(win,text='Voir les baselines candidates',command=lambda:guarded(lambda:text_window(win,'Baselines candidates — non qualifiées', [load_baseline(base,p) for p in sorted((base/'baselines').glob('*.json'))]))).pack(anchor='w',padx=8,pady=4)
    ttk.Label(win,text='Les observations sont archivées automatiquement après un scan réussi. Les références ne sont pas des preuves de qualification.',wraplength=820).pack(anchor='w',padx=8,pady=8)
    return win


def show_simulation(parent,result,analysis):
    win=tk.Toplevel(parent); win.title('Simulation isolée — aucune modification des sources'); win.geometry('1040x660')
    rows=result[0]['components']; byid={r['id']:r for r in rows}; ids=list(byid)
    component=tk.StringVar(value=ids[0] if ids else ''); version=tk.StringVar()
    ttk.Label(win,text='Sélectionner un dépôt ou package. Une version cible est facultative ; les impacts restent hypothétiques.',wraplength=1000).pack(anchor='w',padx=8,pady=5)
    row=ttk.Frame(win); row.pack(fill='x',padx=8)
    ttk.Combobox(row,textvariable=component,values=ids,state='readonly',width=76).pack(side='left'); ttk.Label(row,text='Version cible').pack(side='left',padx=5); ttk.Entry(row,textvariable=version,width=18).pack(side='left')
    panel=ttk.Frame(win); panel.pack(fill='both',expand=True,padx=8,pady=8)
    tree=ttk.Treeview(panel,columns=('path','status'),show='tree headings'); tree.heading('#0',text='Dépôt / chemin de dépendance'); tree.heading('path',text='Distance'); tree.heading('status',text='Action indicative'); tree.column('#0',width=540); tree.column('path',width=80); tree.column('status',width=160)
    sy=ttk.Scrollbar(panel,orient='vertical',command=tree.yview); tree.configure(yscrollcommand=sy.set); sy.pack(side='right',fill='y'); tree.pack(fill='both',expand=True)
    current={}; edge_map={e['edge_id']:e for e in analysis[0]['edges']}
    def run():
        try:
            sim=simulate(result,analysis,component.get(),version.get().strip() or None); current.clear(); current.update(sim)
            for i in tree.get_children(): tree.delete(i)
            seed=byid[component.get()]['repo_id']; root=tree.insert('','end',text=seed,values=(0,'Changement simulé'),open=True)
            for consumer,paths in sorted(sim['potential_impacts'].items(),key=lambda x:(len(x[1][seed]),x[0])):
                path=paths[seed]; node=tree.insert(root,'end',text=consumer,values=(len(path),'À examiner'),open=False)
                for eid in path:
                    e=edge_map[eid]; tree.insert(node,'end',text=e['provider']+' → '+e['consumer'],values=(' ',e['capability']))
            for edge in sim['direct']:
                tree.insert(root,'end',text=edge['consumer']+' | '+edge['capability'],values=(1,edge['hypothetical_constraint']))
        except Exception as exc: messagebox.showerror('Simulation',str(exc),parent=win)
    ttk.Button(row,text='Simuler',command=run).pack(side='left',padx=5)
    ttk.Button(win,text='Détails JSON de la simulation',command=lambda:text_window(win,'Simulation — non qualifiée',current) if current else None).pack(anchor='w',padx=8,pady=5)
    ttk.Label(win,text='Chemins orientés fournisseur → consommateur. Aucun changement de contrat inconnu n’est déduit ; pas de verdict réel, pas d’archivage automatique.',wraplength=1000).pack(anchor='w',padx=8,pady=6)
    return win
