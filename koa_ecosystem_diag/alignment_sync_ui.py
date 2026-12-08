"""Private A9 synchronization controls; no network or owner execution."""
import json, queue, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .tk_lifecycle import owned_after
from . import alignment_sync as bridge
from . import contract_sync, contract_discovery_sync as discovery
from .alignment_qualification import private_base
from .alignment_operations import _plain

def auto_path(root): return _plain(private_base(root)/"audit-sync-automatic.json")

def read_automatic(root,enabled):
    if not enabled:return False
    p=auto_path(root)
    if not p.exists():return True  # preserve existing opt-in A9
    d=json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(d,dict) or set(d)!={"automatic"} or type(d["automatic"]) is not bool:raise ValueError("SYNC_AUTOMATIC_INVALID")
    return d["automatic"]

def write_automatic(root,enabled):
    if type(enabled) is not bool:raise ValueError("SYNC_AUTOMATIC_INVALID")
    bridge.atomic(auto_path(root),{"automatic":enabled})

class SyncPanel(ttk.Frame):
    def __init__(self,parent,view):
        super().__init__(parent); self.view=view; self.scope=None; self.config={'enabled':False,'audit_root':None}; self.busy=False; self.due=0; self.events=queue.Queue(); self.text=tk.StringVar(value='Audit A9 : désactivé'); self.enabled=tk.BooleanVar(value=False)
        self.automatic=tk.BooleanVar(value=False)
        row=ttk.Frame(self);row.pack(fill='x')
        ttk.Button(row,text='Synchroniser maintenant',command=self.now).pack(side='left')
        ttk.Button(row,text='Réglages Audit…',command=self.show_options).pack(side='left',padx=5)
        ttk.Label(row,textvariable=self.text,wraplength=900).pack(side='left',fill='x',expand=True)
        self.options=ttk.Frame(self)
        ttk.Checkbutton(self.options,text='Autoriser les transferts privés vers Audit',variable=self.enabled,command=self.toggle).pack(anchor='w')
        ttk.Checkbutton(self.options,text='Synchroniser automatiquement',variable=self.automatic,command=self.toggle_automatic).pack(anchor='w')
        self.contract_enabled=tk.BooleanVar(value=False)
        ttk.Checkbutton(self.options,text='Contrats C0 (privé)',variable=self.contract_enabled,command=self.toggle_contracts).pack(anchor='w')
        self.discovery_enabled=tk.BooleanVar(value=False)
        ttk.Checkbutton(self.options,text='Découverte contractuelle (privé)',variable=self.discovery_enabled,command=self.toggle_discovery).pack(anchor='w')
        owned_after(self, 1000, self.tick)
    def show_options(self):
        app=self.winfo_toplevel()
        if hasattr(app,'settings_page'):app.navigate('sync');return
        if self.options.winfo_manager():self.options.pack_forget()
        else:self.options.pack(fill='x')
    def mode_text(self):
        return 'Audit : non autorisé' if not self.config['enabled'] else 'Audit : automatique autorisé' if self.automatic.get() else 'Audit : transfert manuel autorisé'
    def toggle_automatic(self):
        try:
            wanted=self.automatic.get();self.refresh()
            if not self.scope or not self.config['enabled']:raise ValueError('AUTHORIZE_AUDIT_FIRST')
            write_automatic(self.scope,wanted);self.automatic.set(wanted);self.due=0;self.text.set(self.mode_text())
        except Exception as e:self.automatic.set(False);self.text.set('Audit : réglage refusé ('+type(e).__name__+')')
    def root(self):
        v=self.view.rootvar.get().strip(); return str(Path(v).resolve()) if v else None
    def refresh(self):
        root=self.root()
        if root==self.scope:return
        self.scope=root; self.config={'enabled':False,'audit_root':None}; self.due=0; self.automatic.set(False)
        if root: self.config=bridge.settings(root)
        self.enabled.set(self.config['enabled']); self.contract_enabled.set(bool(root and contract_sync.authorized(root))); self.discovery_enabled.set(bool(root and discovery.authorized(root))); self.automatic.set(bool(root and read_automatic(root,self.config['enabled'])));self.text.set(self.mode_text())
    def toggle(self):
        try:
            wanted=self.enabled.get(); self.refresh()
            if not self.scope: raise ValueError('ROOT_REQUIRED')
            if wanted:
                path=filedialog.askdirectory(parent=self,title='Dépôt GitHub Audit avec A9 installé',initialdir=r'C:\mycode\kOA-Digital-Ecosystem-GitHub-Audit\kOA-D-E-GitHub-Audit')
                if not path or not messagebox.askyesno('Synchronisation privée','Autoriser le transfert local des observations archivées de cette racine (identifiants des dépôts, versions, révisions, statuts et relations agrégées) ? Aucun réseau, aucune publication.',parent=self): self.enabled.set(self.config['enabled']); return
                write_automatic(self.scope,False)
                self.config=bridge.configure(self.scope,path);self.automatic.set(False)
            else: self.config=bridge.configure(self.scope);self.automatic.set(False)
            self.contract_enabled.set(contract_sync.authorized(self.scope)); self.discovery_enabled.set(discovery.authorized(self.scope)); self.enabled.set(self.config['enabled']); self.due=0; self.text.set(self.mode_text())
        except Exception as e: self.enabled.set(self.config['enabled']); self.text.set('Audit A9 : réglage refusé ('+type(e).__name__+')')
    def toggle_contracts(self):
        try:
            wanted=self.contract_enabled.get(); self.refresh()
            if not self.scope:raise ValueError('ROOT_REQUIRED')
            if wanted and not messagebox.askyesno('Contrats privés A11','Autoriser la copie locale des références de contrats C0, empreintes, chemins relatifs et statuts de copies vers Audit ? Aucun réseau, aucune publication.',parent=self):
                self.contract_enabled.set(contract_sync.authorized(self.scope));return
            contract_sync.configure(self.scope,wanted);self.contract_enabled.set(contract_sync.authorized(self.scope));self.discovery_enabled.set(discovery.authorized(self.scope));self.due=0
        except Exception as e:self.contract_enabled.set(False);self.text.set('Contrats A11 : '+type(e).__name__)
    def toggle_discovery(self):
        try:
            wanted=self.discovery_enabled.get();self.refresh()
            if not self.scope:raise ValueError('ROOT_REQUIRED')
            if wanted and not messagebox.askyesno('Découverte privée A12','Autoriser la transmission locale à Audit des noms de dépôts, chemins relatifs de fichiers candidats, empreintes, versions explicites, propositions et rôles déclarés ? Les contenus et mandats restent privés dans DIAG. Aucun réseau, aucune publication.',parent=self):
                self.discovery_enabled.set(discovery.authorized(self.scope));return
            discovery.configure(self.scope,wanted);self.discovery_enabled.set(discovery.authorized(self.scope));self.due=0
        except Exception as e:self.discovery_enabled.set(False);self.text.set('Découverte A12 : '+type(e).__name__)
    def now(self):
        try:
            self.refresh()
            if not self.config['enabled']: self.text.set('Autoriser les transferts privés dans Réglages Audit.'); self.show_options(); return
            self.due=0; self.launch()
        except Exception as e:self.text.set('Audit A9 : '+type(e).__name__)
    def launch(self):
        if self.busy or self.view.busy or self.view.operations.busy or self.view.operations.other_busy():
            if not self.busy:self.text.set('Audit : autre opération en cours, aucun transfert lancé.')
            return
        if not self.scope or not self.config['enabled']: return
        self.busy=True; root=self.scope; self.text.set('Audit A9 : synchronisation locale…')
        def worker():
            try:
                data=bridge.sync(root)
                try:data['contracts']=contract_sync.sync(root)
                except Exception as e:data['contracts']={'enabled':True,'error':type(e).__name__+' '+(str(e) if isinstance(e,ValueError) and str(e).isupper() else '')}
                try:data['discovery']=discovery.sync(root)
                except Exception as e:data['discovery']={'enabled':True,'error':type(e).__name__+' '+(str(e) if isinstance(e,ValueError) and str(e).isupper() else '')}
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
                        d=data.get('discovery',{})
                        if d.get('enabled'):msg+=' · A12 : '+(d['error'] if 'error' in d else f"{d['sent']} import(s), {d['pending']} attente, {d['errors']} erreur(s)")
                        self.text.set(msg)
            if self.automatic.get() and time.monotonic()>=self.due: self.launch()
        except Exception as e: self.text.set('Audit A9 : '+type(e).__name__)
        finally:owned_after(self, 1000, self.tick)
