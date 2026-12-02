"""Private A9 synchronization controls; no network or owner execution."""
import queue, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import alignment_sync as bridge
from . import contract_sync

class SyncPanel(ttk.Frame):
    def __init__(self,parent,view):
        super().__init__(parent); self.view=view; self.scope=None; self.config={'enabled':False,'audit_root':None}; self.busy=False; self.due=0; self.events=queue.Queue(); self.text=tk.StringVar(value='Audit A9 : désactivé'); self.enabled=tk.BooleanVar(value=False)
        ttk.Checkbutton(self,text='Synchronisation privée Audit automatique',variable=self.enabled,command=self.toggle).pack(side='left')
        ttk.Button(self,text='Synchroniser maintenant',command=self.now).pack(side='left',padx=5)
        ttk.Label(self,textvariable=self.text,wraplength=730).pack(side='left',fill='x',expand=True)
        self.contract_enabled=tk.BooleanVar(value=False)
        ttk.Checkbutton(self,text='Contrats A11 (privé)',variable=self.contract_enabled,command=self.toggle_contracts).pack(side='left',padx=4)
        self.after(1000,self.tick)
    def root(self):
        v=self.view.rootvar.get().strip(); return str(Path(v).resolve()) if v else None
    def refresh(self):
        root=self.root()
        if root==self.scope:return
        self.scope=root; self.config={'enabled':False,'audit_root':None}; self.due=0
        if root: self.config=bridge.settings(root)
        self.enabled.set(self.config['enabled']); self.contract_enabled.set(bool(root and contract_sync.authorized(root))); self.text.set('Audit A9 : activé' if self.config['enabled'] else 'Audit A9 : désactivé')
    def toggle(self):
        try:
            wanted=self.enabled.get(); self.refresh()
            if not self.scope: raise ValueError('ROOT_REQUIRED')
            if wanted:
                path=filedialog.askdirectory(parent=self,title='Dépôt GitHub Audit avec A9 installé',initialdir=r'C:\mycode\kOA-Digital-Ecosystem-GitHub-Audit\kOA-D-E-GitHub-Audit')
                if not path or not messagebox.askyesno('Synchronisation privée','Autoriser le transfert local des observations archivées de cette racine (identifiants des dépôts, versions, révisions, statuts et relations agrégées) ? Aucun réseau, aucune publication.',parent=self): self.enabled.set(self.config['enabled']); return
                self.config=bridge.configure(self.scope,path)
            else: self.config=bridge.configure(self.scope)
            self.contract_enabled.set(contract_sync.authorized(self.scope)); self.enabled.set(self.config['enabled']); self.due=0; self.text.set('Audit A9 : activé' if self.config['enabled'] else 'Audit A9 : désactivé')
        except Exception as e: self.enabled.set(self.config['enabled']); self.text.set('Audit A9 : réglage refusé ('+type(e).__name__+')')
    def toggle_contracts(self):
        try:
            wanted=self.contract_enabled.get(); self.refresh()
            if not self.scope:raise ValueError('ROOT_REQUIRED')
            if wanted and not messagebox.askyesno('Contrats privés A11','Autoriser la copie locale des références de contrats C0, empreintes, chemins relatifs et statuts de copies vers Audit ? Aucun réseau, aucune publication.',parent=self):
                self.contract_enabled.set(contract_sync.authorized(self.scope));return
            contract_sync.configure(self.scope,wanted);self.contract_enabled.set(contract_sync.authorized(self.scope));self.due=0
        except Exception as e:self.contract_enabled.set(False);self.text.set('Contrats A11 : '+type(e).__name__)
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
            try:
                data=bridge.sync(root)
                try:data['contracts']=contract_sync.sync(root)
                except Exception as e:data['contracts']={'enabled':True,'error':type(e).__name__+' '+(str(e) if isinstance(e,ValueError) and str(e).isupper() else '')}
                self.events.put((root,data,None))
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
                        c=data.get('contracts',{})
                        if c.get('enabled'):msg+=' · A11 : '+(c['error'] if 'error' in c else f"{c['sent']} import(s), {c['pending']} attente, {c['errors']} erreur(s)")
                        self.text.set(msg)
            if time.monotonic()>=self.due: self.launch()
        except Exception as e: self.text.set('Audit A9 : '+type(e).__name__)
        finally:self.after(1000,self.tick)
