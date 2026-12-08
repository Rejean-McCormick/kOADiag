"""Direct contract workspace, with one context and no scan on navigation."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from .contract_catalog_ui import open_catalog
from .contract_discovery_ui import open_discovery

class ContractsWorkspace(ttk.Frame):
    def __init__(self, parent, rootvar, alignment):
        super().__init__(parent)
        self.rootvar, self.alignment = rootvar, alignment
        self.context = None; self.views = []
        self.status = tk.StringVar(self, value='Choisir la racine à examiner. Aucun scan implicite.')
        row=ttk.Frame(self);row.pack(fill='x',padx=10,pady=5)
        ttk.Label(row,text='Racine des dépôts').pack(side='left')
        ttk.Entry(row,textvariable=rootvar,width=40).pack(side='left',padx=6)
        ttk.Button(row,text='Charger cette racine',command=self.load).pack(side='left')
        ttk.Label(self,textvariable=self.status,wraplength=1100).pack(fill='x',padx=10)
        self.host=ttk.Frame(self);self.host.pack(fill='both',expand=True)
        self.rootvar.trace_add('write',self.changed)

    def root(self):
        value=self.rootvar.get().strip()
        return str(Path(value).expanduser().resolve()) if value else None

    @property
    def busy(self):
        return any(v.nav_state['busy'] for v in self.views)

    def changed(self,*_):
        if self.context and self.root()!=self.context:
            self.status.set('Contexte précédent conservé : '+self.context+' — charger la nouvelle racine avant toute action.')
        elif self.context: self.status.set('Contexte : '+self.context+' · observation volontaire, aucune qualification.')

    def allowed(self):
        if self.root()!=self.context:
            self.changed();return False
        if self.busy or self.alignment.busy or self.alignment.operations.busy or self.alignment.operations.sync_panel.busy or self.alignment.operations.other_busy():
            self.status.set('Une opération est en cours. Attendre sa fin avant une nouvelle action.');return False
        self.changed();return True

    def load(self):
        root=self.root()
        if not root or not Path(root).is_dir(): self.status.set('Racine absente ou invalide.');return
        if self.busy: self.status.set('Opération en cours : contexte non remplacé.');return
        if root==self.context: self.changed();return
        for child in self.host.winfo_children(): child.destroy()
        self.context=root; self.views=[]
        nb=ttk.Notebook(self.host);self.notebook=nb;nb.pack(fill='both',expand=True)
        self.discovery=open_discovery(nb,root,embedded=True,guard=self.allowed)
        self.catalog=open_catalog(nb,root,embedded=True,guard=self.allowed)
        self.views=[self.discovery,self.catalog]
        nb.add(self.discovery,text='Découverte, matrice et mandats');nb.add(self.catalog,text='Catalogue C0 et intégrité')
        nb.select(self.discovery);self.changed()

    def enter(self):
        if not self.context:self.load()
        else:self.changed()
