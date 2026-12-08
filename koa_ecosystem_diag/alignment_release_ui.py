"""Read-only evidence workbench; no native commands or remote publication."""
import json, threading, queue
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .tk_lifecycle import owned_after
from .alignment_analysis import digest
from .report_actions_ui import ReportActions
from .alignment_qualification import (private_base, proof_requests, evaluate, mandates, mandates_markdown, audit_projection, validate_audit, read_json_file, write_private, scoped_review, review_catalog)

LABELS={
 'fr':('Preuves et mandats IA — observation historique','Demandes de preuves','Mandats IA (JSON/MD)','Export Audit privé','Évaluer les preuves…','Revue locale des PASS…','Aucune qualification globale. Aucun test propriétaire lancé.','Prêt','En cours…','Export privé : ','Erreur : ','Politique revue ?','Confirmer la politique après revue des exigences et empreintes : ','Accepter les frontières PASS de cette observation uniquement ?','Locale','Dossier C0 (candidats)'),
 'en':('Evidence and AI mandates — historical observation','Proof requests','AI mandates (JSON/MD)','Private Audit export','Assess evidence…','Local review of PASS…','No global qualification. No owner tests executed.','Ready','Working…','Private export: ','Error: ','Policy reviewed?','Confirm policy after reviewing requirements and digests: ','Accept PASS boundaries for this observation only?','Locale','C0 review dossier')}


def open_release(parent, root, result, analysis):
    window=tk.Toplevel(parent); window.title(LABELS['fr'][0]); window.geometry('1050x650')
    locale=tk.StringVar(value='fr'); status=tk.StringVar(value=LABELS['fr'][6]); panel=ttk.Frame(window); panel.pack(fill='x',padx=10,pady=10)
    body=ttk.Frame(window); body.pack(fill='both',expand=True,padx=10,pady=4)
    text=tk.Text(body,wrap='word'); text.pack(side='left',fill='both',expand=True); text.configure(state='disabled')
    scroll=ttk.Scrollbar(body,command=text.yview); scroll.pack(side='right',fill='y'); text.configure(yscrollcommand=scroll.set)
    ttk.Label(window,textvariable=status,wraplength=1000).pack(fill='x',padx=10,pady=5)
    progress=ttk.Progressbar(window,mode='indeterminate'); progress.pack(fill='x',padx=10,pady=5)
    messages=queue.Queue(); state={'busy':False,'assessment':None,'policy':None,'directory':None,'accepted':None}; buttons=[]
    def L(i): return LABELS[locale.get()][i]
    def show(data):
        text.configure(state='normal'); text.delete('1.0','end'); text.insert('1.0',json.dumps(data,ensure_ascii=False,indent=2)); text.configure(state='disabled')
    def work(category,fn):
        if state['busy']: return
        state['busy']=True; status.set(L(8)); progress.start(12)
        for b in buttons: b.configure(state='disabled')
        def run():
            try:
                data,md=fn(); path=write_private(private_base(root),category,data,markdown=md); messages.put(('done',(data,path)))
            except Exception as exc: messages.put(('error',type(exc).__name__))
        threading.Thread(target=run,daemon=True).start()
    def poll():
        try:
            kind,value=messages.get_nowait(); state['busy']=False; progress.stop()
            for b in buttons: b.configure(state='normal')
            if kind=='done':
                data,path=value; show(data); status.set(L(9)+str(path));reports.set_report(path)
                if data['format']=='koa.alignment.proof-assessment.v1': state['assessment']=data
            else: status.set(L(10)+value)
        except queue.Empty: pass
        if window.winfo_exists(): owned_after(window, 120, poll)
    def assessment():
        path=filedialog.askopenfilename(parent=window,title='Proof policy JSON',filetypes=[('JSON','*.json')]);
        if not path: return
        directory=filedialog.askdirectory(parent=window,title='Evidence directory');
        if not directory: return
        try: policy,_=read_json_file(path); accepted=digest(policy)
        except Exception as exc: status.set(L(10)+type(exc).__name__); return
        review_window=tk.Toplevel(window); review_window.title(L(11)); review_window.geometry('900x600'); review_window.transient(window)
        ttk.Label(review_window,text=L(12)+accepted,wraplength=850).pack(fill='x',padx=10,pady=6)
        area=ttk.Frame(review_window); area.pack(fill='both',expand=True,padx=10)
        view=tk.Text(area,wrap='word'); view.pack(side='left',fill='both',expand=True); bar=ttk.Scrollbar(area,command=view.yview); bar.pack(side='right',fill='y'); view.configure(yscrollcommand=bar.set); view.insert('1.0',json.dumps(policy,ensure_ascii=False,indent=2)); view.configure(state='disabled')
        def accept():
            review_window.destroy()
            state.update(assessment=None,policy=policy,directory=directory,accepted=accepted)
            work('assessments',lambda:(evaluate(result,analysis,policy,directory,accepted_policy_sha256=accepted),None))
        ttk.Button(review_window,text='Accepter / Accept',command=accept).pack(side='left',padx=10,pady=6)
        ttk.Button(review_window,text='Annuler / Cancel',command=review_window.destroy).pack(side='left')
        review_window.grab_set()
    def review():
        a=state['assessment']
        if not a: status.set('ASSESSMENT_REQUIRED'); return
        ids=[r['edge_id'] for r in a['results'] if r['state']=='CURRENT_PASS']; expected=digest(a)
        if not ids: status.set('NO_CURRENT_PASS'); return
        if not messagebox.askyesno(L(0),L(13)+f'\n{len(ids)}\n{expected}',parent=window): return
        def again():
            fresh=evaluate(result,analysis,state['policy'],state['directory'],accepted_policy_sha256=state['accepted']); return scoped_review(fresh,ids,accepted_assessment_sha256=expected),None
        work('scoped-reviews',again)
    def export_mandates():
        lang=locale.get()
        def generate():
            m=mandates(result,analysis); return m,mandates_markdown(m,lang)
        work('mandates',generate)
    for idx,fn in [(1,lambda:work('proof-requests',lambda:(proof_requests(result,analysis),None))),(2,export_mandates),(3,lambda:work('audit-candidates',lambda:(validate_audit(audit_projection(result,analysis)),None))),(4,assessment),(5,review)]:
        b=ttk.Button(panel,text=L(idx),command=fn); b.pack(side='left',padx=3); buttons.append(b)
    ttk.Combobox(panel,textvariable=locale,values=('fr','en'),state='readonly',width=4).pack(side='right')
    review_button=ttk.Button(window,text=L(15),command=lambda:work('review-catalogs',lambda:(review_catalog(result,analysis),None)))
    review_button.pack(anchor='w',padx=10,pady=3); buttons.append(review_button)
    def localize(*_):
        window.title(L(0))
        for idx,b in enumerate(buttons[:-1],1): b.configure(text=L(idx))
        review_button.configure(text=L(15))
    reports=ReportActions(window,lambda:private_base(root),('mandates','proof-requests','assessments','audit-candidates','scoped-reviews','review-catalogs'),guard=lambda:not state['busy'],markdown=True);reports.pack(fill='x',padx=10,pady=5)
    locale.trace_add('write',localize)
    owned_after(window, 120, poll)
    return window
