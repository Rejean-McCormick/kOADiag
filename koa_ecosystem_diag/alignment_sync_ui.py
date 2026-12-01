"""Private A9 synchronization controls; no network or owner execution."""
import queue, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import alignment_sync as bridge

class SyncPanel(ttk.Frame):
    def __init__(self,parent,view):
        super().__init__(parent); self.view=view; self.scope=None; self.config={'enabled':False,'audit_root':None}; self.busy=False; self.due=0; self.events=queue.Queue(); self.text=tk.StringVar(value='Audit A9 : désactivé'); self.enabled=tk.BooleanVar(value=False)
        ttk.Checkbutton(self,text='Synchronisation privée Audit automatique',variable=self.enabled,command=self.toggle).pack(side='left')
        ttk.Button(self,text='Synchroniser maintenant',command=self.now).pack(side='left',padx=5)
        ttk.Label(self,textvariable=self.text,wraplength=730).pack(side='left',fill='x',expand=True)
        self.after(1000,self.tick)
    def root(self):
        v=self.view.rootvar.get().strip(); return str(Path(v).resolve()) if v else None
    def refresh(self):
        root=self.root()
        if root==self.scope:return
        self.scope=root; self.config={'enabled':False,'audit_root':None}; self.due=0
        if root: self.config=bridge.settings(root)
        self.enabled.set(self.config['enabled']); self.text.set('Audit A9 : activé' if self.config['enabled'] else 'Audit A9 : désactivé')
    def toggle(self):
        try:
            wanted=self.enabled.get(); self.refresh()
            if not self.scope: raise ValueError('ROOT_REQUIRED')
            if wanted:
                path=filedialog.askdirectory(parent=self,title='Dépôt GitHub Audit avec A9 installé',initialdir=r'C:\mycode\kOA-Digital-Ecosystem-GitHub-Audit\kOA-D-E-GitHub-Audit')
                if not path or not messagebox.askyesno('Synchronisation privée','Autoriser le transfert local des observations archivées de cette racine (identifiants des dépôts, versions, révisions, statuts et relations agrégées) ? Aucun réseau, aucune publication.',parent=self): self.enabled.set(self.config['enabled']); return
                self.config=bridge.configure(self.scope,path)
            else: self.config=bridge.configure(self.scope)
            self.enabled.set(self.config['enabled']); self.due=0; self.text.set('Audit A9 : activé' if self.config['enabled'] else 'Audit A9 : désactivé')
        except Exception as e: self.enabled.set(self.config['enabled']); self.text.set('Audit A9 : réglage refusé ('+type(e).__name__+')')
    def now(self):
        try:
            self.refresh()
            if not self.config['enabled']: self.text.set('Activer la synchronisation privée en premier.'); return
            self.due=0; self.launch()
        except Exception as e:self.text.set('Audit A9 : '+type(e).__name__)
    def launch(self):
        if self.busy or self.view.busy or not self.scope or not self.config['enabled']: return
        self.busy=True; root=self.scope; self.text.set('Audit A9 : synchronisation locale…')
        def worker():
            try: self.events.put((root,bridge.sync(root),None))
            except Exception as e: self.events.put((root,None,type(e).__name__+' '+(str(e) if isinstance(e,ValueError) and str(e).isupper() else '')))
        threading.Thread(target=worker,daemon=True).start()
    def tick(self):
        try:
            self.refresh()
            while True:
                try: root,data,error=self.events.get_nowait()
                except queue.Empty: break
                self.busy=False; self.due=time.monotonic()+30
                if root==self.scope and self.config['enabled']:
                    if error: self.text.set('Audit A9 : '+error)
                    else:
                        msg=f"Audit A9 : {data['sent']} import(s), {data['pending']} en attente, {data['errors']} erreur(s) — contrôle {time.strftime('%H:%M:%S')}"
                        if data.get('legacy_skipped'): msg+=f" · A1 exclus : {data['legacy_skipped']}"
                        if data.get('problems'): msg+=' · '+data['problems'][0]['reason']
                        self.text.set(msg)
            if time.monotonic()>=self.due: self.launch()
        except Exception as e: self.text.set('Audit A9 : '+type(e).__name__)
        finally:self.after(1000,self.tick)
