"""Manual A18 readiness workspace; no implicit scan, no test execution or sync."""
from pathlib import Path
import queue, threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from . import qualification_gate as g, owner_evidence as e
from .alignment_qualification import private_base
from .report_actions_ui import ReportActions
from .tk_lifecycle import owned_after

COLORS={'NOT_REQUIRED':'#f3f4f6','UNKNOWN':'#e5e7eb','BLOCKED':'#e8d6fa','STATIC_DRIFT':'#f7cccc','MISSING_EVIDENCE':'#fde6ad','REVIEW_REQUIRED':'#fde6ad','OWNER_FAIL':'#f7cccc','READY_FOR_E2E':'#dbeafe','STATIC_MATCH_ONLY':'#dbeafe'}
class QualificationGatePage(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent);self.app=app;self.data=None;self.context=None;self.busy=False;self.cancel=threading.Event();self.events=queue.Queue();self.status=tk.StringVar(self,value='Évaluation manuelle — aucune qualification globale.');self.campaign=tk.StringVar(self)
        ttk.Label(self,text='Qualification — A18',font=('Segoe UI',17,'bold')).pack(anchor='w',padx=12,pady=8)
        ttk.Label(self,textvariable=self.status,wraplength=920).pack(anchor='w',padx=12)
        bar=ttk.Frame(self);bar.pack(fill='x',padx=12,pady=5);ttk.Label(bar,text='Campagne A17 (facultative)').pack(side='left');self.combo=ttk.Combobox(bar,textvariable=self.campaign,state='readonly',width=66);self.combo.pack(side='left',fill='x',expand=True,padx=4);self.combo.bind('<<ComboboxSelected>>',self.invalidate_result)
        row=ttk.Frame(self);row.pack(fill='x',padx=12,pady=5)
        self.start_btn=ttk.Button(row,text='Évaluer les entrées locales',command=self.start);self.start_btn.pack(side='left',padx=3)
        ttk.Button(row,text='Annuler',command=self.cancel.set).pack(side='left',padx=3)
        ttk.Button(row,text='Exporter rapport / contextes',command=self.export).pack(side='left',padx=3)
        ttk.Button(row,text='Transférer à Audit…',command=self.transfer).pack(side='left',padx=3)
        ttk.Button(row,text='Campagnes E2E',command=lambda:self.app.navigate('e2e')).pack(side='left',padx=3)
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill='both',expand=True,padx=12,pady=6);self.trees={}
        for name,cols in [('Flux',('ID','Source','Cible','Contrat','État','Motif')),('Dépendances',('ID','Fournisseur','Consommateur','Statique','État')),('Contrats',('Contrat','Propriétaire','Version','État')),('Versions',('Dépôt','Versions','Révision','Identité','État')),('Impacts potentiels',('Dépôt','Origine','Chemin')),('Couverture',('Type','Dépôt','Motif'))]:
            frame=ttk.Frame(self.tabs);self.tabs.add(frame,text=name);frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
            t=ttk.Treeview(frame,columns=cols,show='headings');t.grid(row=0,column=0,sticky='nsew');v=ttk.Scrollbar(frame,orient='vertical',command=t.yview);v.grid(row=0,column=1,sticky='ns');h=ttk.Scrollbar(frame,orient='horizontal',command=t.xview);h.grid(row=1,column=0,sticky='ew');t.configure(yscrollcommand=v.set,xscrollcommand=h.set)
            for col in cols:t.heading(col,text=col);t.column(col,width=190 if col not in ('Motif','Chemin') else 340,stretch=False)
            for state,color in COLORS.items():t.tag_configure(state,background=color)
            self.trees[name]=t
        ttk.Button(self,text='Exporter contexte du flux sélectionné…',command=self.export_context).pack(anchor='w',padx=12,pady=2)
        self.reports=ReportActions(self,lambda:private_base(self.root()),('qualification-readiness',),guard=lambda:bool(self.root()));self.reports.pack(fill='x',padx=12,pady=4)
        app.rootvar.trace_add('write',self.invalidate);self.bind('<Destroy>',lambda ev:self.cancel.set() if ev.widget is self else None,add='+')
    def root(self):
        s=self.app.rootvar.get().strip();return str(Path(s).expanduser().resolve()) if s else None
    def invalidate_result(self,*_):
        self.data=None
        for t in self.trees.values():t.delete(*t.get_children())
        self.status.set('Évaluation à lancer explicitement. Les archives restent historiques.')
    def invalidate(self,*_):
        self.cancel.set();self.context=None;self.campaign.set('');self.combo.configure(values=[]);self.invalidate_result();self.reports.path=None;self.reports.message.set('Aucun rapport sélectionné')
    def enter(self):
        if self.context!=self.root():self.invalidate();self.context=self.root()
        if self.context:
            try:self.combo.configure(values=['',*e.list_hashes(self.context,'campaigns','.zip')])
            except Exception as ex:self.status.set('Campagnes non consultables : '+str(ex)[:150])
    def start(self):
        a=self.app.alignment_page
        if self.busy or a.busy or a.operations.busy or a.operations.sync_panel.busy or a.operations.other_busy():self.status.set('Autre opération en cours.');return
        root=self.root();ch=self.campaign.get() or None
        if not root:return
        self.invalidate_result();self.context=root;self.cancel.clear();self.busy=True;self.start_btn.configure(state='disabled');self.combo.configure(state='disabled');self.status.set('Observation locale explicite et vérification des retours…')
        def work():
            try:self.events.put(('done',root,ch,g.assess(root,ch,stop=self.cancel.is_set,progress=lambda i,n,r:self.events.put(('progress',root,ch,f'{i}/{n} dépôts — {r or "analyse"}')))))
            except Exception as ex:self.events.put(('error',root,ch,type(ex).__name__+' '+str(ex)[:180]))
        threading.Thread(target=work,daemon=True).start();owned_after(self,100,self.poll)
    def poll(self):
        try:
            while True:
                kind,root,ch,value=self.events.get_nowait();same=root==self.root() and ch==(self.campaign.get() or None) and not self.cancel.is_set()
                if kind=='progress':
                    if same:self.status.set(value)
                    continue
                self.busy=False;self.start_btn.configure(state='normal');self.combo.configure(state='readonly')
                if same and kind=='done':self.data=value;self.render()
                elif same:self.status.set('Évaluation refusée : '+value)
                else:self.status.set('Évaluation annulée ou contexte modifié.')
        except queue.Empty:pass
        if self.busy:owned_after(self,100,self.poll)
    def render(self):
        d=self.data
        for t in self.trees.values():t.delete(*t.get_children())
        for i,f in enumerate(d['flows']):self.trees['Flux'].insert('','end',iid=str(i),values=(f['id'],f['source'],f['target'],f['contract'],f['state'],f['reason']),tags=(f['state'],))
        for r in d['dependencies']:self.trees['Dépendances'].insert('','end',values=(r['id'],r['provider'],r['consumer'],r['static_status'],r['state']),tags=(r['state'],))
        for r in d['contracts']:self.trees['Contrats'].insert('','end',values=(r['id'],r['owner'],r['version'],r['state']),tags=(r['state'],))
        for rid,r in sorted(d['repositories'].items()):self.trees['Versions'].insert('','end',values=(rid,', '.join(r['versions']),r['revision'],r['identity'],r['dirty']))
        for rid,paths in sorted(d['potential_impacts'].items()):
            for source,path in paths.items():self.trees['Impacts potentiels'].insert('','end',values=(rid,source,' → '.join(path)))
        for r in d['coverage_gaps']['inventory']:self.trees['Couverture'].insert('','end',values=('Inventaire',r['repo'],r['coverage']+' — '+', '.join(r['codes'])))
        for r in d['coverage_gaps']['analysis']:self.trees['Couverture'].insert('','end',values=('Analyse',r.get('repo_id'),r['code']))
        for r in d['coverage_gaps']['catalogue_references']:self.trees['Couverture'].insert('','end',values=('Référence catalogue',r['repo'],r['status']+' — '+r['path']))
        self.status.set(f"OBSERVATION DATÉE {d['as_of']} — {len(d['flows'])} flux, {len(d['dependencies'])} dépendances, {sum(f['state']=='READY_FOR_E2E' for f in d['flows'])} prêts pour E2E indépendant. Aucune qualification globale.")
    def export(self):
        if self.data and self.context==self.root():
            try:self.reports.set_report(g.export(self.root(),self.data))
            except Exception as ex:self.status.set('Export refusé : '+str(ex)[:200])
    def export_context(self):
        if not self.data or self.context!=self.root():return
        selected=self.trees['Flux'].selection()
        if len(selected)!=1:self.status.set('Sélectionner un seul flux.');return
        flow=self.data['flows'][int(selected[0])]
        if not flow['context']:self.status.set('Contexte non établi pour ce flux.');return
        path=filedialog.asksaveasfilename(parent=self,defaultextension='.json',filetypes=[('JSON','*.json')],initialfile='flow-context-'+flow['context_sha256'][:16]+'.json')
        if path:
            try:
                with e._plain(path).open('xb') as out:out.write(g.encoded({'format':'koa.flow-context-export.v1','classification':'PRIVATE','qualification':'NOT_EVALUATED','context_sha256':flow['context_sha256'],'context':flow['context']}))
                self.status.set('Contexte privé exporté — vérifier avant partage.')
            except Exception as ex:self.status.set('Export refusé : '+str(ex)[:200])
    def transfer(self):
        if not self.data or self.context!=self.root() or self.busy:return
        if not messagebox.askyesno('Audit privé','Transférer uniquement la projection minimale de cette observation datée ? Aucun artefact, contexte signé ou clé. Aucun réseau.',parent=self):return
        try:
            from .qualification_gate_sync import transfer
            ack=transfer(self.root(),self.data);self.status.set('Audit privé : '+ack['state']+' — observation historique, aucune qualification.')
        except Exception as ex:self.status.set('Transfert refusé : '+str(ex)[:200])
