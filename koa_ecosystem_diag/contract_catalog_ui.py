"""A11 local contract catalogue review, separate from the dependency matrix."""
import json, queue, threading
import tkinter as tk
from tkinter import ttk, messagebox
from .contract_catalog import observe, summary, latest_inventory, review_dossier
from .alignment_qualification import private_base
from .alignment_sync import atomic


def open_catalog(parent,root):
    w=tk.Toplevel(parent);w.title('A11 — Catalogue contractuel C0');w.geometry('1050x680')
    status=tk.StringVar(value='Lecture seule — qualification non évaluée.'); ttk.Label(w,textvariable=status,wraplength=1000).pack(fill='x',padx=10,pady=8)
    bar=ttk.Progressbar(w,mode='indeterminate');bar.pack(fill='x',padx=10)
    frame=ttk.Frame(w);frame.pack(fill='both',expand=True,padx=10,pady=8)
    text=tk.Text(frame,wrap='word');text.pack(side='left',fill='both',expand=True);scroll=ttk.Scrollbar(frame,command=text.yview);scroll.pack(side='right',fill='y');text.configure(yscrollcommand=scroll.set,state='disabled')
    q=queue.Queue(); state={'data':None,'busy':False}
    def show(d):
        text.configure(state='normal');text.delete('1.0','end');text.insert('1.0',json.dumps(d,ensure_ascii=False,indent=2));text.configure(state='disabled')
    def scan():
        if state['busy']:return
        state.update(busy=True,data=None);bar.start(12);status.set('Lecture des références et copies…')
        def worker():
            try:q.put((observe(root,linked_run=latest_inventory(root)),None))
            except Exception as e:q.put((None,type(e).__name__+' '+(str(e) if isinstance(e,ValueError) and str(e).isupper() else '')))
        threading.Thread(target=worker,daemon=True).start()
    def poll():
        try:
            data,error=q.get_nowait();state.update(busy=False,data=data);bar.stop()
            if error:status.set('Observation refusée : '+error);show({})
            else:status.set('Catalogue : '+str(len(data['contracts']))+' contrats / références — aucune qualification');show({'summary':summary(data),'contracts':data['contracts'],'references':data['references'],'historical_flows':data['historical_flows']})
        except queue.Empty:pass
        if w.winfo_exists():w.after(150,poll)
    def export():
        d=state['data']
        if not d:return
        try:
            p=private_base(root)/'contract-reviews'/(d['run_id']+'.json');atomic(p,{'observation':d,'review_candidates':review_dossier(d)});status.set('Dossier privé : '+str(p));messagebox.showinfo('Dossier privé',str(p),parent=w)
        except Exception as e:status.set('Export refusé : '+type(e).__name__)
    row=ttk.Frame(w);row.pack(fill='x',padx=10,pady=8);ttk.Button(row,text='Observer les contrats',command=scan).pack(side='left');ttk.Button(row,text='Exporter dossier de revue',command=export).pack(side='left',padx=5)
    w.after(150,poll);scan();return w
