"""A14 read-only archive landing page and scoped report shortcuts.
Navigation never restores an archived result into the live alignment engine.
"""
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from datetime import datetime
from .alignment_history import list_runs, load_run
from .alignment_qualification import private_base
from .alignment_operations import dashboard, _plain
from .alignment_views import show_matrix
from .report_actions_ui import ReportActions, open_local

LABELS={'MISALIGNED':'À aligner','BLOCKED':'Bloqué','REVALIDATE':'À revalider','UNKNOWN':'Inconnu'}

def archive_snapshot(root):
    """Read and verify the latest local archive only. No fallback on corruption."""
    if not str(root).strip(): raise ValueError('ROOT_REQUIRED')
    base=private_base(root)
    paths=list_runs(base)
    if not paths:return None
    path=_plain(paths[0]);result,analysis=load_run(path)
    return path,result,analysis

class ArchiveHome(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent);self.app=app;self.snapshot=None;self.scope=None
        self.status=tk.StringVar(self,value='Aucune archive chargée.');self.metrics=tk.StringVar(self,value='—')
        title=ttk.Frame(self);title.pack(fill='x',padx=14,pady=(12,5))
        ttk.Label(title,text='Vue d’ensemble',font=('Segoe UI',17,'bold')).pack(side='left')
        ttk.Button(title,text='Actualiser les archives',command=self.refresh).pack(side='right')
        rootrow=ttk.Frame(self);rootrow.pack(fill='x',padx=14,pady=4)
        ttk.Label(rootrow,text='Racine des dépôts').pack(side='left');ttk.Entry(rootrow,textvariable=app.rootvar,width=40).pack(side='left',padx=5);ttk.Button(rootrow,text='Choisir…',command=app.choose_root).pack(side='left')
        ttk.Label(self,textvariable=self.status,wraplength=850).pack(anchor='w',padx=14,pady=5)
        ttk.Label(self,textvariable=self.metrics,font=('Segoe UI',11,'bold'),wraplength=850).pack(anchor='w',padx=14,pady=5)
        actions=ttk.LabelFrame(self,text='Opérations courantes — déclenchement explicite');actions.pack(fill='x',padx=14,pady=6)
        for i,(label,cmd) in enumerate([('Observer les dépôts',lambda:app.navigate('observe')),('Découvrir les contrats',lambda:app.navigate('discover')),('Mandats IA',lambda:app.navigate('mandates')),('Rapports privés',lambda:app.navigate('reports')),('Synchroniser Audit',lambda:app.navigate('sync-now')),('Preuves propriétaires',lambda:app.navigate('owner-evidence'))]):
            ttk.Button(actions,text=label,command=cmd).grid(row=i//3,column=i%3,sticky='ew',padx=4,pady=4);actions.columnconfigure(i%3,weight=1)
        row=ttk.Frame(self);row.pack(fill='x',padx=14,pady=5)
        ttk.Label(row,text='Derniers états archivés — lecture seule',font=('Segoe UI',10,'bold')).pack(side='left')
        self.matrix=ttk.Button(row,text='Matrice de cette archive',command=self.open_matrix,state='disabled');self.matrix.pack(side='right')
        self.folder=ttk.Button(row,text='Ouvrir le dossier',command=self.open_folder,state='disabled');self.folder.pack(side='right',padx=5)
        table=ttk.Frame(self);table.pack(fill='both',expand=True,padx=14,pady=(0,8))
        self.tree=ttk.Treeview(table,columns=('repo','version','status','git'),show='headings',height=8)
        for key,label,width in [('repo','Dépôt',245),('version','Version locale',160),('status','Alignement archivé',150),('git','Git',90)]:self.tree.heading(key,text=label);self.tree.column(key,width=width,minwidth=65,stretch=True)
        for key,color in [('REVALIDATE','#ffe3b3'),('MISALIGNED','#f6cccc'),('BLOCKED','#ead9fa'),('UNKNOWN','#edf1f4')]:self.tree.tag_configure(key,background=color,foreground='#182d38')
        sy=ttk.Scrollbar(table,orient='vertical',command=self.tree.yview);self.tree.configure(yscrollcommand=sy.set);self.tree.pack(side='left',fill='both',expand=True);sy.pack(side='right',fill='y')
        app.rootvar.trace_add('write',self.invalidate)
    def root(self):
        v=self.app.rootvar.get().strip();return str(Path(v).expanduser().resolve()) if v else None
    def invalidate(self,*_):
        self.snapshot=None;self.scope=None;self.tree.delete(*self.tree.get_children());self.metrics.set('—');self.status.set('Racine modifiée — actualiser les archives pour cette racine.');self.matrix.configure(state='disabled');self.folder.configure(state='disabled')
    def refresh(self):
        self.invalidate()
        try:
            root=self.root()
            if not root:raise ValueError('ROOT_REQUIRED')
            snap=archive_snapshot(root)
            if snap is None:self.status.set('Aucune observation archivée pour cette racine. Observer les dépôts à la demande.');return
            path,result,analysis=snap;inv,details=result;self.scope=root
            stamp=datetime.fromisoformat(inv['as_of'].replace('Z','+00:00')).astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
            if analysis:
                d=dashboard(result,analysis);c=d['statuses'];self.metrics.set(f"{d['repositories']} dépôts  ·  {c['MISALIGNED']} à aligner  ·  {c['REVALIDATE']} à revalider  ·  {c['BLOCKED']} bloqués  ·  {c['UNKNOWN']} inconnus\n{d['changed']} modifiés  ·  {d['impacts']} impacts potentiels  ·  {d['candidates']} écarts candidats")
            else:self.metrics.set(f"{details['registry_count']} dépôts — archive sans analyse des dépendances")
            status=analysis[2]['repository_status'] if analysis else {};packages={}
            for r in inv['components']:
                if r['component_kind']!='repository':packages.setdefault(r['repo_id'],[]).append((r['positions']['local'] or {}).get('version'))
            for r in sorted((x for x in inv['components'] if x['component_kind']=='repository'),key=lambda x:x['repo_id'].casefold()):
                rid=r['repo_id'];s=status.get(rid,'UNKNOWN');v=(r['positions']['local'] or {}).get('version');pk=packages.get(rid,[])
                if not v and len(pk)==1 and pk[0]:v=pk[0]+' (pkg)'
                elif not v and pk:v=f'{len(pk)} packages'
                self.tree.insert('','end',values=(rid.split('/')[-1],v or 'Inconnue',LABELS.get(s,s),r['dirty']),tags=(s,))
            self.snapshot=snap;self.status.set(f'ARCHIVE — {stamp} · {inv["run_id"]}\nCouverture partielle ; aucune qualification. Les fichiers actuels ne sont pas vérifiés.')
            self.matrix.configure(state='normal' if analysis else 'disabled');self.folder.configure(state='normal')
        except Exception as exc:self.invalidate();self.status.set('Archive non consultable : '+type(exc).__name__+' — aucun résultat substitué.')
    def valid(self):return self.snapshot is not None and self.scope==self.root()
    def open_matrix(self):
        if self.valid() and self.snapshot[2]:
            w=show_matrix(self,*self.snapshot[1:]);w.title('Matrice historique — '+self.snapshot[0].name)
    def open_folder(self):
        if self.valid():
            try:open_local(self.snapshot[0])
            except (ValueError,OSError) as exc:self.status.set('Ouverture refusée : '+type(exc).__name__)

class ReportsHome(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent);self.app=app
        ttk.Label(self,text='Rapports privés',font=('Segoe UI',17,'bold')).pack(anchor='w',padx=14,pady=12)
        ttk.Label(self,text='Derniers exports locaux de la racine sélectionnée. Aucun nouveau scan.',wraplength=800).pack(anchor='w',padx=14)
        self.groups=[]
        for label,category in [('Découverte et demandes de preuves','discovery-reviews'),('Catalogue C0','contract-reviews'),('Consolidation contractuelle','consolidation-reviews'),('Retours propriétaires','owner-evidence-reviews'),('Préparation qualification','qualification-readiness'),('Plans E2E','e2e-scenario-plans')]:
            group=ttk.LabelFrame(self,text=label);group.pack(fill='x',padx=14,pady=8)
            panel=ReportActions(group,self.base,(category,),guard=lambda:bool(app.rootvar.get().strip()));panel.pack(fill='x',padx=8,pady=8);self.groups.append(panel)
        ttk.Button(self,text='Rapports de validation…',command=app.open_reports).pack(anchor='w',padx=14,pady=8)
        app.rootvar.trace_add('write',self.reset)
    def base(self):
        if not self.app.rootvar.get().strip():raise ValueError('ROOT_REQUIRED')
        return private_base(self.app.rootvar.get())
    def reset(self,*_):
        for panel in self.groups:panel.path=None;panel.message.set('Rapport privé : aucun export sélectionné')

class SettingsHome(ttk.Frame):
    """Same settings variables and same handlers as the existing operational panels."""
    def __init__(self,parent,app):
        super().__init__(parent);self.app=app;ops=app.alignment_page.operations;sync=ops.sync_panel
        ttk.Label(self,text='Paramètres et synchronisation',font=('Segoe UI',17,'bold')).pack(anchor='w',padx=14,pady=12)
        ttk.Label(self,textvariable=app.rootvar).pack(anchor='w',padx=14)
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill='both',expand=True,padx=14,pady=8)
        self.monitor=ttk.Frame(self.tabs);self.audit=ttk.Frame(self.tabs);self.tabs.add(self.monitor,text='Surveillance');self.tabs.add(self.audit,text='Audit privé')
        def guarded(fn):
            def call():
                if ops.busy or ops.view.busy or ops.other_busy() or sync.busy:
                    ops.info.set('Une opération est en cours. Réglage non modifié.');return
                fn()
            return call
        self.controls=[]
        def add(parent,widget):widget.pack(anchor='w',padx=12,pady=5);self.controls.append(widget);return widget
        ttk.Label(self.monitor,text='Observation locale — planification facultative',font=('Segoe UI',11,'bold')).pack(anchor='w',padx=12,pady=8)
        add(self.monitor,ttk.Checkbutton(self.monitor,text='Observer au démarrage',variable=ops.startup,command=ops.update_settings))
        row=ttk.Frame(self.monitor);row.pack(fill='x',padx=12,pady=5)
        ttk.Label(row,text='Intervalle automatique (minutes, 0 = arrêt)').pack(side='left')
        from .alignment_operations import INTERVALS
        cb=ttk.Combobox(row,textvariable=ops.interval,values=tuple(str(i) for i in INTERVALS),state='readonly',width=6);cb.pack(side='left',padx=6);cb.bind('<<ComboboxSelected>>',lambda _:ops.update_settings());self.controls.append(cb)
        for var in (ops.schedule,ops.info,ops.proof):ttk.Label(self.monitor,textvariable=var,wraplength=780).pack(anchor='w',padx=12,pady=3)
        add(self.monitor,ttk.Button(self.monitor,text='Configurer la veille des preuves…',command=guarded(ops.configure_proof)))
        add(self.monitor,ttk.Button(self.monitor,text='Désactiver la veille des preuves',command=guarded(ops.clear_proof)))
        ttk.Label(self.audit,text='Transferts locaux — autorisation distincte de la planification',font=('Segoe UI',11,'bold'),wraplength=790).pack(anchor='w',padx=12,pady=8)
        for label,var,fn in [('Autoriser les transferts privés vers Audit',sync.enabled,sync.toggle),('Synchroniser automatiquement',sync.automatic,sync.toggle_automatic),('Contrats C0 (privé)',sync.contract_enabled,sync.toggle_contracts),('Découverte contractuelle (privé)',sync.discovery_enabled,sync.toggle_discovery)]:add(self.audit,ttk.Checkbutton(self.audit,text=label,variable=var,command=fn))
        ttk.Label(self.audit,textvariable=sync.text,wraplength=780).pack(anchor='w',padx=12,pady=8)
        add(self.audit,ttk.Button(self.audit,text='Synchroniser maintenant',command=sync.now))
        add(self.audit,ttk.Button(self.audit,text='Transfert historique A6…',command=guarded(ops.transfer)))
        ttk.Label(self.audit,text='Les autorisations existantes sont conservées. Aucun réseau ou publication implicite.',wraplength=780).pack(anchor='w',padx=12,pady=6)
    def enter(self):
        ops=self.app.alignment_page.operations
        try:ops.refresh_scope();ops.sync_panel.refresh()
        except (ValueError,OSError,RuntimeError) as exc:ops.info.set('Réglages non consultables : '+type(exc).__name__)
