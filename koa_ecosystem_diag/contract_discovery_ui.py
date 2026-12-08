"""A12 local workspace: discovery, declared roles, review dossiers, no source writes."""
import json,queue,threading,hashlib,uuid
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from pathlib import Path
from .contract_consolidation import for_root, owner_packet, owner_markdown, write_campaign
from .contract_discovery import collect,summary,prepare_candidate
from .contract_catalog import latest_inventory
from .alignment_qualification import private_base
from .alignment_sync import atomic
from .alignment_operations import _plain
from .report_actions_ui import ReportActions,open_local


def open_discovery(parent,root,*,embedded=False,guard=lambda: True):
    w=ttk.Frame(parent) if embedded else tk.Toplevel(parent)
    if not embedded: w.title('Découverte contractuelle et revue C0');w.geometry('1250x740');w.minsize(800,500)
    status=tk.StringVar(value='Prêt — cliquer sur Observer les dépôts. Lecture seule, aucune qualification.');search=tk.StringVar(); family=tk.StringVar(value='Toutes')
    ttk.Label(w,textvariable=status,wraplength=1150).pack(fill='x',padx=10,pady=6)
    controls=ttk.Frame(w);controls.pack(fill='x',padx=10,pady=5);ttk.Label(controls,text='Recherche').pack(side='left');ttk.Entry(controls,textvariable=search,width=36).pack(side='left',padx=5)
    ttk.Label(controls,text='Famille (matrice)').pack(side='left',padx=5);ttk.Combobox(controls,textvariable=family,state='readonly',width=25,values=['Toutes','INTERNAL_INTERACTION','EXTERNAL_INTEGRATION','GOVERNANCE_REFERENCE','DOMAIN_SEMANTIC','PLATFORM','UPSTREAM_PIN']).pack(side='left')
    bar=ttk.Progressbar(w,mode='indeterminate');bar.pack(fill='x',padx=10); notebook=ttk.Notebook(w);notebook.pack(fill='both',expand=True,padx=10,pady=8)
    views={};rows={};state={'busy':False,'dossier':None,'plan':None,'campaign_path':None};w.nav_state=state;q=queue.Queue()
    def tab(name,columns,widths):
        f=ttk.Frame(notebook);notebook.add(f,text=name);f.columnconfigure(0,weight=1);f.rowconfigure(0,weight=1)
        t=ttk.Treeview(f,columns=tuple(range(len(columns))),show='headings',selectmode='extended');t.grid(row=0,column=0,sticky='nsew');v=ttk.Scrollbar(f,orient='vertical',command=t.yview);v.grid(row=0,column=1,sticky='ns');h=ttk.Scrollbar(f,orient='horizontal',command=t.xview);h.grid(row=1,column=0,sticky='ew');t.configure(yscrollcommand=v.set,xscrollcommand=h.set)
        for i,(label,width) in enumerate(zip(columns,widths)):t.heading(i,text=label);t.column(i,width=width,minwidth=75,stretch=False)
        views[name]=t
    tab('Couverture',['Dépôt','Fichiers candidats','Limites'],[420,130,600]);tab('Découvertes',['Dépôt','Chemin','Type','Version','SHA-256'],[330,500,170,140,500]);tab('Propositions C0',['Dépôt','Contrat','Version','État','Catalogue'],[300,410,125,180,400]);tab('Matrice',['Famille','Contrat','Version','État catalogue','Rôle','Composante','Constat'],[180,390,100,180,100,300,190]);tab('Flux historiques',['ID','Revue','Source','Destination','Rapprochement','Profils possibles'],[190,130,310,310,220,580]);tab('Mandats IA',['Dépôt','Priorité','Fichiers','Preuves','Flux obligatoires','Limites'],[330,80,80,80,120,250]);tab('Consolidation',['SHA-256','Occurrences','Dépôts','Constat','Références C0'],[390,100,90,230,450])
    def fill():
        val=search.get().strip().casefold()
        for name,t in views.items():
            selected=set(t.selection());t.delete(*t.get_children())
            for key,values in rows.get(name,[]):
                if val and val not in ' '.join(str(x) for x in values).casefold():continue
                if name=='Matrice' and family.get()!='Toutes' and values[0]!=family.get():continue
                t.insert('','end',iid=key,values=values)
                if key in selected:t.selection_add(key)
    def endpoint(f,k):
        return f[k] or ('Candidat : '+f[k+'_candidate'] if f[k+'_candidate'] else 'Participant logique : '+f[k+'_logical'] if f[k+'_logical'] else 'Non résolue')
    def display(dossier):
        for t in views.values():t.selection_remove(*t.selection())
        d=dossier['observation'];s=summary(d)
        status.set(f"{s['repositories']} dépôts · {s['candidates']} fichiers candidats · {s['repositories_with_gaps']} dépôts avec limites · {s['matrix_rows']} rôles déclarés · aucune qualification")
        def put(name,vals):rows[name]=[(str(i),v) for i,v in enumerate(vals)]
        put('Couverture',[(r['repo'],r['candidates'],', '.join(r['gaps']) or 'Partiel — aucune limite rencontrée') for r in d['repositories']]);put('Découvertes',[(r['repo'],r['path'],r['kind'],r['version'] or 'Non déclarée',r['sha256']) for r in d['candidates']]);put('Propositions C0',[(r['repo'],r['id'] or '—',r['version'] or '—',r['status'],r['path']) for r in d['offers']]);put('Matrice',[(r['family'],r['contract'],r['version'] or '—',r['state'],r['role'],r['repo'] or ('Participant logique : ' if r['endpoint_kind']=='LOGICAL_PARTICIPANT' else 'Non résolue : ')+r['label'],r['status']) for r in d['matrix']]);put('Flux historiques',[(r['id'],r['review'],endpoint(r,'source'),endpoint(r,'target'),r['match_kind'],', '.join(r['profile_candidates'])) for r in d['historical_review']]);
        try:
            plan=for_root(root,dossier);state['plan']=plan
            put('Mandats IA',[(r['repo'],r['priority'],r['candidate_count'],r['request_counts'].get('NATIVE_PROOF_REQUEST',0),r['request_counts'].get('HISTORICAL_REQUIRED_REVIEW',0),', '.join(r['gap_codes'])) for r in plan['queue']])
            put('Consolidation',[(g['sha256'],g['occurrences'],g['repository_count'],g['review_status'],', '.join(f['contract'] for f in g['baseline_references'])) for g in plan['groups']])
            stats=plan['summary'];status.set(status.get()+f" · {stats['distinct_candidate_hashes']} empreintes distinctes · {stats['work_queue_repositories']} dépôts à revoir")
        except (ValueError,OSError,KeyError,TypeError) as e:
            state['plan']=None;put('Mandats IA',[]);put('Consolidation',[]);status.set(status.get()+' · Consolidation refusée : '+type(e).__name__)
        fill()
    def job(kind,fn):
        if state['busy'] or not guard():return
        state['busy']=True;bar.start(12);status.set('Lecture et vérification des sources locales…')
        def run():
            try:q.put((kind,fn(),None))
            except Exception as e:q.put((kind,None,type(e).__name__+' '+(str(e) if isinstance(e,ValueError) and str(e).isupper() else '')))
        threading.Thread(target=run,daemon=True).start()
    def scan():
        if state['busy'] or not guard():return
        state['dossier']=None;state['plan']=None;state['campaign_path']=None;campaign_folder.configure(state='disabled');job('scan',lambda:collect(root,linked_run=latest_inventory(root))[1])
    def export():
        d=state['dossier']
        if state['busy'] or not d or not guard():return
        try:
            p=_plain(private_base(root)/'discovery-reviews'/(d['observation']['run_id']+'.json'));atomic(p,d);reports.set_report(p)
        except Exception as e:status.set('Export refusé : '+type(e).__name__)
    def export_mandate():
        d=state['dossier'];plan=state['plan'];sel=views['Mandats IA'].selection()
        if not guard():return
        if state['busy'] or not d or not plan or len(sel)!=1:messagebox.showinfo('Mandat IA','Observer puis sélectionner un dépôt dans Mandats IA.',parent=w.winfo_toplevel());return
        try:
            fresh=for_root(root,d);repo=plan['queue'][int(sel[0])]['repo'];name=hashlib.sha256(repo.encode()).hexdigest()[:16]+'.md';p=_plain(private_base(root)/'consolidation-mandates'/d['observation']['run_id']/name);p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('x',encoding='utf-8',newline='\n') as f:f.write(owner_markdown(owner_packet(fresh,repo)))
            reports.set_report(p)
        except Exception as e:status.set('Export refusé : '+type(e).__name__)
    def export_plan():
        if state['busy'] or not state['plan'] or not guard():return
        try:
            plan=for_root(root,state['dossier']);p=_plain(private_base(root)/'consolidation-reviews'/(plan['source_run']+'.json'));atomic(p,plan);reports.set_report(p)
        except Exception as e:status.set('Export refusé : '+type(e).__name__)
    def campaign():
        if state['busy'] or not state['plan'] or not guard():return
        plan=state['plan'];sel=views['Mandats IA'].selection();chosen=[plan['queue'][int(i)]['repo'] for i in sel] if sel else None
        count=len(chosen) if chosen else len(plan['queue'])
        if not messagebox.askyesno('Campagne privée',f'Exporter {count} dossiers propriétaires (sélection ou totalité si aucune sélection) ? Données historiques privées, aucune exécution.',parent=w.winfo_toplevel()):return
        target=filedialog.asksaveasfilename(parent=w.winfo_toplevel(),title='Exporter la campagne privée',initialdir=str(Path.home()/'Downloads') if (Path.home()/'Downloads').is_dir() else str(Path.home()),initialfile='kOA-consolidation-'+plan['source_run']+'.zip',defaultextension='.zip',filetypes=[('ZIP','*.zip')])
        if target and guard():
            try:
                fresh=for_root(root,state['dossier']);dest=write_campaign(fresh,target,chosen);state['campaign_path']=dest;campaign_folder.configure(state='normal');status.set('Campagne privée : '+str(dest))
            except Exception as e:status.set('Export refusé : '+type(e).__name__)
    def open_campaign_folder():
        if not guard() or state['busy'] or not state['campaign_path']:return
        try:open_local(_plain(state['campaign_path']).parent)
        except (OSError,ValueError):status.set('Ouverture du dossier refusée')
    def proposal():
        d=state['dossier']
        if state['busy'] or not d or not guard():return
        selected=[d['observation']['offers'][int(i)] for i in views['Propositions C0'].selection()]
        ids=[r['id'] for r in selected if r['status'] in ('NEW_REVIEW','CHANGE_REVIEW')]
        if not ids or len(ids)!=len(selected):messagebox.showinfo('Proposition C0','Sélectionner exclusivement les lignes NEW_REVIEW ou CHANGE_REVIEW dans Propositions C0.',parent=w.winfo_toplevel());return
        if not messagebox.askyesno('Proposition privée','Construire une proposition de registre pour les lignes sélectionnées ? Aucun fichier C0 ne sera modifié.',parent=w.winfo_toplevel()):return
        def build():
            data=prepare_candidate(root,d,ids);p=_plain(private_base(root)/'discovery-proposals'/(d['observation']['run_id']+'-'+uuid.uuid4().hex[:8]+'.json'));atomic(p,data);return p
        job('proposal',build)
    def poll():
        try:
            kind,data,error=q.get_nowait();state['busy']=False;bar.stop()
            if error:status.set('Opération refusée : '+error+(' — anciennes lignes affichées, non exportables' if kind=='scan' and rows else ''))
            elif kind=='scan':state['dossier']=data;display(data)
            else:status.set('Proposition privée créée, C0 inchangé');reports.set_report(data)
        except queue.Empty:pass
        if w.winfo_exists():state['poll_id']=w.after(150,poll)
    buttons=ttk.Frame(w);buttons.pack(fill='x',padx=10,pady=8)
    ttk.Button(buttons,text='Observer les dépôts',command=scan).pack(side='left');ttk.Button(buttons,text='Exporter revue + mandats IA',command=export).pack(side='left',padx=6)
    contextual=ttk.Frame(w);contextual.pack(fill='x',padx=10)
    prop_btn=ttk.Button(contextual,text='Préparer proposition C0 (sélection)',command=proposal)
    mandate_btn=ttk.Button(contextual,text='Exporter mandat sélectionné',command=export_mandate)
    campaign_btn=ttk.Button(contextual,text='Exporter campagne ZIP…',command=campaign)
    campaign_folder=ttk.Button(contextual,text='Ouvrir dossier ZIP',command=open_campaign_folder,state='disabled')
    plan_btn=ttk.Button(contextual,text='Exporter consolidation',command=export_plan)
    def context(_=None):
        prop_btn.pack_forget();mandate_btn.pack_forget();campaign_btn.pack_forget();campaign_folder.pack_forget();plan_btn.pack_forget()
        tabname=notebook.tab(notebook.select(),'text')
        if tabname=='Propositions C0':prop_btn.pack(side='left')
        if tabname=='Mandats IA':mandate_btn.pack(side='left');campaign_btn.pack(side='left',padx=6);campaign_folder.pack(side='left')
        if tabname=='Consolidation':plan_btn.pack(side='left')
    notebook.bind('<<NotebookTabChanged>>',context)
    reports=ReportActions(w,lambda:private_base(root),('discovery-reviews','consolidation-reviews'),guard=lambda:not state['busy'] and guard());reports.pack(fill='x',padx=10,pady=(0,8))
    search.trace_add('write',lambda *_:fill());family.trace_add('write',lambda *_:fill());state['poll_id']=w.after(150,poll)
    def cleanup(event):
        if event.widget is w and state.get('poll_id'):
            w.after_cancel(state['poll_id']);state['poll_id']=None
    w.bind('<Destroy>',cleanup,add='+')
    def select_view(name):
        for child in notebook.tabs():
            if notebook.tab(child,'text')==name:notebook.select(child);break
    w.select_view=select_view;w.scan_now=scan
    return w
