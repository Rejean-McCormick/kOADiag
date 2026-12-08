"""Direct manual scenario workspace; existing owner launcher remains separate."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from . import e2e_planning as p
from .alignment_qualification import private_base
from .report_actions_ui import ReportActions

class E2EPlanningPage(ttk.Frame):
    def __init__(self,parent,app,tool):
        super().__init__(parent);self.app=app;self.tool=tool;self.data=None
        self.status=tk.StringVar(self,value='Plan à préparer manuellement. Aucun test implicite.')
        ttk.Label(self,text='Campagnes E2E — A19',font=('Segoe UI',17,'bold')).pack(anchor='w',padx=12,pady=8)
        ttk.Label(self,textvariable=self.status,wraplength=900).pack(anchor='w',padx=12,pady=4)
        row=ttk.Frame(self);row.pack(fill='x',padx=12,pady=5)
        ttk.Button(row,text='Préparer le plan local',command=self.prepare).pack(side='left',padx=3)
        ttk.Button(row,text='Qualification A18',command=lambda:app.navigate('qualification')).pack(side='left',padx=3)
        ttk.Button(row,text='Exporter plan privé',command=self.export).pack(side='left',padx=3)
        self.launch=ttk.Button(row,text='Ouvrir le lanceur IK officiel',command=self.open_ik,state='disabled');self.launch.pack(side='left',padx=3)
        frame=ttk.Frame(self);frame.pack(fill='both',expand=True,padx=12,pady=6);frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
        cols=('Source','Cible','Scénario','Kit','A18 daté')
        self.tree=ttk.Treeview(frame,columns=cols,show='headings',selectmode='browse');self.tree.grid(row=0,column=0,sticky='nsew')
        v=ttk.Scrollbar(frame,orient='vertical',command=self.tree.yview);v.grid(row=0,column=1,sticky='ns');h=ttk.Scrollbar(frame,orient='horizontal',command=self.tree.xview);h.grid(row=1,column=0,sticky='ew');self.tree.configure(yscrollcommand=v.set,xscrollcommand=h.set)
        for col,w in zip(cols,(130,130,185,210,170)):self.tree.heading(col,text=col);self.tree.column(col,width=w,stretch=False)
        self.tree.tag_configure('blocked',background='#e8d6fa');self.tree.tag_configure('candidate',background='#dbeafe')
        ttk.Label(self,text='Le kit existant est un aller-retour unique. Son PASS ne prouve ni les tests négatifs par flux ni les révisions déployées. Aucun vert, aucun transfert Audit A19.',wraplength=900).pack(anchor='w',padx=12,pady=6)
        self.reports=ReportActions(self,lambda:private_base(self.root()),('e2e-scenario-plans',),guard=lambda:bool(self.root()));self.reports.pack(fill='x',padx=12,pady=6)
        self.trace=app.rootvar.trace_add('write',self.reset);self.bind('<Destroy>',self.destroy_trace,add='+')
    def destroy_trace(self,event):
        if event.widget is self:self.app.rootvar.trace_remove('write',self.trace)
    def root(self):
        text=self.app.rootvar.get().strip();return str(Path(text).expanduser().resolve()) if text else None
    def reset(self,*_):
        self.data=None;self.tree.delete(*self.tree.get_children());self.launch.configure(state='disabled');self.status.set('Plan à préparer manuellement. Aucun test implicite.');self.reports.path=None;self.reports.message.set('Aucun rapport sélectionné')
    def prepare(self):
        self.reset()
        if not self.root():return
        try:
            g=self.app.qualification_gate_page
            a=g.data if not g.busy and g.context==self.root() else None
            self.data=p.plan(self.root(),self.tool,a)
            for r in self.data['scenarios']:
                self.tree.insert('','end',values=(r['source_label'],r['target_label'],r['scenario'],r['route_status'],r['readiness_at_assessment']),tags=('candidate' if r['route_status']=='OWNER_KIT_AVAILABLE' else 'blocked',))
            self.launch.configure(state='normal' if self.data['ik_route_available'] else 'disabled')
            self.status.set(f"PLAN DATÉ {self.data['as_of']} — {len(self.data['scenarios'])} flux obligatoires. A18 historique seulement. Aucune qualification.")
        except (ValueError,OSError,KeyError,TypeError) as exc:self.status.set('Plan refusé : '+str(exc)[:160])
    def export(self):
        if self.data and self.root():
            try:self.reports.set_report(p.export(self.root(),self.data))
            except (OSError,ValueError) as exc:self.status.set('Export refusé : '+str(exc)[:160])
    def open_ik(self):
        if not self.data or not self.root():return
        try:
            fresh=p.plan(self.root(),self.tool)
            if not fresh['ik_route_available'] or fresh['boundary_sha256']!=self.data['boundary_sha256'] or fresh['kit_sha256']!=self.data['kit_sha256']:
                self.reset();self.status.set('Entrées modifiées — préparer un nouveau plan.');return
            self.app.open_advanced(self.app.tab_validation);self.app.hub_views.select(self.app.hub_ik)
        except (OSError,ValueError) as exc:self.status.set('Lanceur non consultable : '+str(exc)[:160])
