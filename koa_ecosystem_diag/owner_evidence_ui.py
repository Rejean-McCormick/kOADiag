"""Direct, manual-only owner evidence workspace."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from . import owner_evidence as e
from .contract_catalog import sha
from .contract_consolidation import encoded
from .report_actions_ui import open_local, ReportActions
from .alignment_qualification import private_base


class OwnerEvidencePage(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent);self.app=app;self.context=None;self.data=None
        self.status=tk.StringVar(self,value='Private owner evidence — select a campaign. No automatic scan or qualification.')
        self.campaign=tk.StringVar(self);self.repo=tk.StringVar(self);self.filter=tk.StringVar(self,value='All requests')
        ttk.Label(self,text='Preuves propriétaires — A17',font=('Segoe UI',17,'bold')).pack(anchor='w',padx=12,pady=8)
        ttk.Label(self,textvariable=self.status,wraplength=950).pack(anchor='w',padx=12)
        row=ttk.Frame(self);row.pack(fill='x',padx=12,pady=4)
        for label,fn in [('Enregistrer campagne ZIP…',self.register),('Importer réponse ZIP…',self.import_return),('Ouvrir le dossier',self.open_folder)]:ttk.Button(row,text=label,command=lambda f=fn:self.run(f)).pack(side='left',padx=3)
        row=ttk.Frame(self);row.pack(fill='x',padx=12,pady=4);ttk.Label(row,text='Campagne (SHA-256)').pack(side='left')
        self.campaign_box=ttk.Combobox(row,textvariable=self.campaign,state='readonly',width=66);self.campaign_box.pack(side='left',fill='x',expand=True,padx=4);self.campaign_box.bind('<<ComboboxSelected>>',lambda _:self.run(self.refresh))
        row=ttk.Frame(self);row.pack(fill='x',padx=12,pady=4);ttk.Label(row,text='Dépôt').pack(side='left');self.repo_box=ttk.Combobox(row,textvariable=self.repo,state='readonly',width=37);self.repo_box.pack(side='left',padx=4)
        for label,fn in [('Approuver clé…',self.enroll),('Révoquer clé…',self.revoke),('Exporter modèle JSON…',self.template)]:ttk.Button(row,text=label,command=lambda f=fn:self.run(f)).pack(side='left',padx=2)
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill='both',expand=True,padx=12,pady=5)
        def table(name,columns):
            frame=ttk.Frame(self.tabs);self.tabs.add(frame,text=name);frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
            t=ttk.Treeview(frame,columns=[x[0] for x in columns],show='headings',selectmode='browse');t.grid(row=0,column=0,sticky='nsew');v=ttk.Scrollbar(frame,orient='vertical',command=t.yview);v.grid(row=0,column=1,sticky='ns');h=ttk.Scrollbar(frame,orient='horizontal',command=t.xview);h.grid(row=1,column=0,sticky='ew');t.configure(yscrollcommand=v.set,xscrollcommand=h.set)
            for col,w in columns:t.heading(col,text=col);t.column(col,width=w,stretch=False)
            return t
        self.requests=table('Matrice des retours',[('Dépôt',245),('Type',180),('Sujet',345),('État',245)])
        self.returns=table('Réponses / revue',[('Dépôt',220),('SHA-256 ZIP',440),('Revue',130),('Résultats',85)])
        row=ttk.Frame(self);row.pack(fill='x',padx=12,pady=4)
        for label,fn in [('Actualiser',self.refresh),('Revérifier sources locales',lambda:self.refresh(True)),('Examiner réponse…',self.inspect),('Accepter…',lambda:self.review('ACCEPT')),('Rejeter…',lambda:self.review('REJECT')),('Exporter matrice',self.export)]:ttk.Button(row,text=label,command=lambda f=fn:self.run(f)).pack(side='left',padx=2)
        self.reports=ReportActions(self,lambda:private_base(self.root()),('owner-evidence-reviews',),guard=lambda:bool(self.context and self.root()==self.context));self.reports.pack(fill='x',padx=12,pady=4)
        app.rootvar.trace_add('write',self.invalidate)
    def root(self):
        s=self.app.rootvar.get().strip();return str(Path(s).expanduser().resolve()) if s else None
    def invalidate(self,*_):
        self.context=None;self.data=None;self.campaign.set('');self.repo.set('');self.campaign_box.configure(values=[]);self.repo_box.configure(values=[]);self.requests.delete(*self.requests.get_children());self.returns.delete(*self.returns.get_children());self.reports.path=None;self.reports.message.set('Aucun rapport sélectionné');self.status.set('Racine modifiée — actualiser les campagnes.')
    def enter(self):
        # Navigation reads only filenames; no Git, evidence verification or source scan.
        if self.root()!=self.context:
            self.invalidate();self.context=self.root()
        if self.context:
            try:self.campaign_box.configure(values=e.list_hashes(self.context,'campaigns','.zip'))
            except Exception as exc:self.status.set('Lecture refusée : '+type(exc).__name__)
    def run(self,fn):
        try:
            if not self.root() or not Path(self.root()).is_dir():raise ValueError('ROOT_REQUIRED')
            if self.context!=self.root():self.enter()
            a=self.app.alignment_page
            if a.busy or a.operations.busy or a.operations.sync_panel.busy or a.operations.other_busy():raise ValueError('OPERATION_IN_PROGRESS')
            fn()
        except Exception as exc:self.status.set('Action refusée : '+type(exc).__name__+' '+str(exc)[:220])
    def ask(self,title,text):return simpledialog.askstring(title,text,parent=self.winfo_toplevel())
    def choose(self,title):return filedialog.askopenfilename(parent=self.winfo_toplevel(),title=title,filetypes=[('ZIP','*.zip')])
    def register(self):
        path=self.choose('Campagne A16 locale');
        if not path:return
        h=sha(e.read(path));approved=self.ask('Campagne approuvée','SHA-256 calculé :\n'+h+'\nComparer avec votre export local fiable puis saisir son SHA-256 exact.');
        if approved is None:return
        e.register_campaign(self.context,path,approved.strip().lower());self.campaign_box.configure(values=e.list_hashes(self.context,'campaigns','.zip'));self.campaign.set(h);self.refresh()
    def enroll(self):
        repo=self.repo.get();public=self.ask('Clé publique propriétaire',repo+' — Ed25519 raw, 64 caractères hexadécimaux. Ne jamais fournir la clé privée.');
        if public is None:return
        fingerprint=self.ask('Approbation indépendante','Saisir le SHA-256 de la clé publique brute, confirmé par un canal fiable du propriétaire.');
        if fingerprint is None:return
        e.enroll(self.context,repo,public.strip().lower(),fingerprint.strip().lower());self.status.set('Clé publique approuvée localement. Aucun test exécuté.')
    def revoke(self):
        repo=self.repo.get();h=self.ask('Révocation locale',repo+' — empreinte SHA-256 de la clé à révoquer définitivement.');
        if h and messagebox.askyesno('Révocation','Les retours de cette clé ne seront plus admissibles. Confirmer ?',parent=self):e.revoke(self.context,repo,h.strip().lower());self.refresh()
    def template(self):
        data=e.template(self.context,self.campaign.get(),self.repo.get());path=filedialog.asksaveasfilename(parent=self,defaultextension='.json',filetypes=[('JSON','*.json')]);
        if path:
            with e._plain(path).open('xb') as f:f.write(encoded(data))
            self.status.set('Modèle privé exporté : '+path)
    def import_return(self):
        path=self.choose('Réponse signée du propriétaire');
        if not path:return
        p,r=e.import_response(self.context,path);self.campaign.set(r['campaign_sha256']);self.refresh();self.tabs.select(1);self.status.set('Signature et artefacts vérifiés — revue requise : '+p.stem)
    def refresh(self,recheck=False):
        self.data=None;self.requests.delete(*self.requests.get_children());self.returns.delete(*self.returns.get_children())
        h=self.campaign.get();self.campaign_box.configure(values=e.list_hashes(self.context,'campaigns','.zip'))
        if not h:self.status.set('Sélectionner une campagne enregistrée.');return
        packets=e.get_campaign(self.context,h);self.repo_box.configure(values=sorted(packets));
        if self.repo.get() not in packets:self.repo.set(sorted(packets)[0])
        data=e.matrix(self.context,h,recheck=recheck);self.data=data;returns={}
        for row in data['rows']:
            self.requests.insert('','end',values=(row['repo'],row['kind'],row['subject'],row['status']))
            for r in row['returns']:
                v=returns.setdefault(r['sha256'],[row['repo'],r['review'],0]);v[2]+=1
        for k,v in returns.items():self.returns.insert('','end',iid=k,values=(v[0],k,v[1],v[2]))
        self.status.set(f"{len(packets)} dépôts · {len(data['rows'])} demandes · {len(returns)} retours · {len(data['invalid_returns'])} retours invalides/non vérifiables. Aucune qualification. "+('Sources vérifiées à cet instant.' if recheck else 'État archivé, sources non revérifiées.'))
    def selected(self):
        s=self.returns.selection()
        if len(s)!=1:raise ValueError('SELECT_RETURN')
        return s[0]
    def inspect(self):
        h=self.selected();r,p,items=e.load_response(self.context,h);w=tk.Toplevel(self);w.title('Signed owner response — private');w.geometry('840x570');t=tk.Text(w,wrap='word');t.pack(fill='both',expand=True);t.insert('1.0',encoded({'response':r,'requested_items':{v['request_id']:items[v['request_id']] for v in r['results']}}).decode());t.configure(state='disabled')
        ttk.Button(w,text='Ouvrir dossier ZIP (inspecter les artefacts hors exécution)',command=lambda root=self.context:open_local(e.folder(root)/'returns')).pack(pady=4)
    def review(self,decision):
        h=self.selected();note=self.ask('Revue explicite',decision+' — après inspection du contenu et des artefacts, saisir le motif. Ne constitue pas une qualification.');
        if note is None:return
        e.review(self.context,h,decision,note);self.refresh();self.tabs.select(1)
    def export(self):
        if self.data is None:raise ValueError('REFRESH_REQUIRED')
        raw=encoded(self.data);p=e.put(private_base(self.context)/'owner-evidence-reviews'/(sha(raw)+'.json'),raw);self.reports.set_report(p)
    def open_folder(self):
        p=e.folder(self.context);p.mkdir(parents=True,exist_ok=True);open_local(p)
