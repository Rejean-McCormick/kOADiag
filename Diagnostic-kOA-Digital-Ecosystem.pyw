# -*- coding: utf-8 -*-
"""Diagnostic du kOA Digital Ecosystem — GUI LevelUpDiag-style; Python 3.10+, Tkinter."""
from __future__ import annotations
import csv
import json
import os
from pathlib import Path
from datetime import datetime, timezone
import base64
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from koa_ecosystem_diag import VERSION
from koa_ecosystem_diag.tk_lifecycle import owned_after
from koa_ecosystem_diag.campaign_ui import CampaignWorkspace
from koa_ecosystem_diag.framework import load_manifest,load_config,read_json,resolve_campaign
from koa_ecosystem_diag.audit_export import export_campaign
from koa_ecosystem_diag import boundary_registry as registry
from koa_ecosystem_diag import port_diagnostics, validation_hub, ik_e2e
from koa_ecosystem_diag.hub_session import launch_validation, ValidationCancelled
from koa_ecosystem_diag.evidence_adapters import load as load_evidence

HERE=Path(__file__).resolve().parent
BRAND='#1E6864';BRAND_DARK='#154f4c';BRAND_DEEP='#0f3c3a';BRAND_SOFT='#dfeeee';BRAND_ACCENT='#7dc9c5';BG='#f3f7f6';INK='#173338';MUTED='#5e7476'
GREEN='#178755';RED='#c12f39';AMBER='#b06b0c';GREY='#6f8295';WHITE='#ffffff'


def code_color(status):
    return {'PASS':GREEN,'WARN':AMBER,'FAIL':RED,'SKIP':GREY,'BLOCKED':AMBER,
            'PARTIAL':AMBER,'ERROR':RED,'INFRA_ERROR':RED,'CONFIG_ERROR':RED}.get(status,INK)


def python_console():
    exe=Path(sys.executable)
    if exe.name.lower()=='pythonw.exe':
        c=exe.with_name('python.exe')
        if c.exists():return str(c)
    return str(exe)


def alignment_activity(app):
    view=getattr(app,'alignment_page',None)
    ops=getattr(view,'operations',None)
    return any(bool(getattr(x,'busy',False)) for x in (view,ops,getattr(ops,'sync_panel',None),getattr(app,'contracts_page',None),getattr(app,'qualification_gate_page',None)))


def _wormhole_button(parent, logo=None):
    """Open the ecosystem navigator without sending diagnostic data."""
    import webbrowser
    from tkinter import PhotoImage, TclError

    def open_wormhole():
        url = "http://127.0.0.1:47653/"
        try:
            if webbrowser.open_new_tab(url):
                return
        except (OSError, webbrowser.Error):
            pass
        messagebox.showerror("Wormhole", f"Aucun navigateur ne s’est ouvert. Ouvrez cette adresse manuellement.\n{url}", parent=parent)

    button = tk.Button(
        parent, text="Ouvrir Wormhole", command=open_wormhole, takefocus=True,
        bg=BRAND_DEEP, fg="white", activebackground=BRAND_DARK, activeforeground="white",
        relief="flat", bd=0, padx=2, pady=0, cursor="hand2", font=("Segoe UI", 10),
        highlightthickness=2, highlightcolor=BRAND_ACCENT, highlightbackground=BRAND_DEEP,
    )
    if logo is not None:
        button.configure(image=logo, compound="left")
        button.wormhole_logo = logo
    else:
        # Embedded UCKK symbol keeps the launcher independent of the working directory.
        symbol = (
            "iVBORw0KGgoAAAANSUhEUgAAAFAAAAAjCAYAAAADp43CAAADlUlEQVR42u3aTWhdRRQH8N+LsdUmad"
            "poq6BFEKv1WyjqQszGlVgFFd2IuFRxJdiiIEa0KH7iIlQLZuFCXAgu/ADxA1z4sQmKWqs1G6HSNrXY"
            "hpi+fkiOizePTi+RxOTde5+QP1zenPtmztzzv2dmzpy5jYjQQazEKF7Ht7oHN2MQH3ZacaPDBA5gP/"
            "bhOhztAvLOxc84gKs7rbynw/qm8So24pku8b6XEok7ylDeaQ+EfkxgPYbxVY3kDeMLTOJiNLvdA+Ev"
            "bE+638RZNZG3Am+ggRfLIA9ERBnXmRGxJ1p4tqQ+5rtGUv8HI6KvrH7KNODuZMDJiNhcMXkbI6KZ+t"
            "9WZl9lzIE5vsRN+B7X42QFQ7eBT3ELDqW5b7qsznpKNuYxBK7F1ormvgcSee0VeLrUt1WyB8J7uBPH"
            "sRk/ldjXEH7Buiq8rwoPhMfT0F2JMZxRYl8vJ/Iq8b4yV+HitSNO4dGS+hiOiNnUxx8RMVCFbVURuD"
            "4ippJxMxFxSYf1r4iI3dlL2lrVit9T0cR+MG3xYFUKsBsd1P8ELk/lQymZUQ0qjM36I2J/5iUPdUjv"
            "pVnMV6n3VTmE29eDmaFTEbFhifoaEfFZpnOyzF1HnUO4jTHsTuXVaa+6FNyXxXzSnnemUotq2KPeFq"
            "fj/kXqGUoe18a+iFhVtT1VeyB8hE8y+TWctwg9L6SUWRvP1ZHArWInMheuSSn/dlD9Lu79D+1vxNfZ"
            "RmBvSuIer9qQOjwQfsBbmXwP7lpg217sLDz79jrIq9MDpWE7kc5RpDOLK/HnAraGz2fyb7gMJ+owoi"
            "4PlNLsr2Ty+QV5LlyEJwv3nq6LvLo9EM7GHmzI7t2Kj/+l/gfYkskTuAJ/12VAnR4onVM8Vbi3MxvW"
            "CvPklsK9kTrJqysOLF49ETFeiA1HC3VWR8TvhTq7Uttan79uD4TZlLnO8bDWkWQe410wh/fN1v3wdc"
            "+BOd7H7Zn8q9bXDVfhm0Ii9ruU3Y5lAk9hE35McV4bu1K4s65Q9460oFgm8HSM4pF56ozjhm7wvm5Y"
            "hYv4fAF1xruFvE574CD6tL6NGcCaTO7H2oK8Jiv3p/YXan2SMR8OpMTBkRQKtctHkzyl9YlJU+tgaT"
            "r9N5P+axbaN5dCYEPr3PacZGBfgYC2PJgMzeWcsP87DuNYIvNw+j2WlZsFwifxTm8KB0YsY+0i2gz1"
            "4u200tU9H55QdTZ56buosX8ARZxhwJ2Z4icAAAAASUVORK5CYII="
        )
        try:
            button.wormhole_logo = PhotoImage(master=button, data=symbol)
        except TclError:
            button.configure(text="kOA · Ouvrir Wormhole")
        else:
            button.configure(image=button.wormhole_logo, compound="left")

    def on_return(_event):
        button.invoke()
        return "break"

    button.bind("<Return>", on_return)
    return button


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f'Diagnostic du kOA Digital Ecosystem  |  v{VERSION}')
        self.geometry('1440x900');self.minsize(1040,650)
        self.configure(bg=BG)
        self.logo_image=None;self.icon_image=None
        self.theme()
        self.load_brand_assets()
        self.q=queue.Queue();self.process=None;self.running=False;self.run_root=None
        self.summary=None;self.snapshot=None;self.results={};self.relation_rows=[]
        self.manifest=load_manifest(HERE)
        self.campaigns={name: campaign for name,campaign in self.manifest['campaigns'].items()
                        if name != validation_hub.HUB_CAMPAIGNS['intermediaire']}
        self.rootvar=tk.StringVar(value=r'C:\mycode')
        self.campaignvar=tk.StringVar(value='validation-integrale')
        self.network=tk.BooleanVar(value=False);self.remote=tk.BooleanVar(value=False)
        self.ack_remote=tk.BooleanVar(value=False)
        self.audit_enabled=tk.BooleanVar(value=True)
        self.audit_dir=tk.StringVar()
        self.filter=tk.StringVar();self.filter.trace_add('write',lambda *_:self.render_relations())
        self.historyvar=tk.StringVar();self.level_filter=tk.StringVar(value='Tous')
        self.registry_filter=tk.StringVar()
        self.registry_filter.trace_add('write',lambda *_: self.render_registry())
        self.boundary_proof_rows={}
        self.ports_running=False;self.ports_last_folder=None
        self.hub_running=False;self.hub_last=None;self.hub_last_folder=None
        self.hub_cancel=None
        self.ik_busy=False;self.ik_last_preflight=None;self.ik_world=tk.StringVar()
        self.reboot_running=False;self.reboot_scope=tk.StringVar(value='Essentiels')
        self.reboot_action=tk.StringVar(value='Redémarrer')
        self.make_ui();self.refresh_history();self.render_registry();self.render_evidence_imports();self.hub_restore_latest()
        owned_after(self, 130, self.drain)
        self.protocol('WM_DELETE_WINDOW',self.close_checked)
        owned_after(self, 160, self.refresh_ports_catalog)

    def load_brand_assets(self):
        assets=HERE/'assets'
        # White mark is legible on dark brand header; brand-colored variant is
        # reserved for the native window icon. Keep refs alive for Tkinter.
        for path,attribute in ((assets/'uckk-logo-header.png','logo_image'),
                               (assets/'uckk-logo-64.png','icon_image')):
            try:
                if path.is_file():setattr(self,attribute,tk.PhotoImage(file=str(path)))
            except (tk.TclError,OSError):pass
        if self.icon_image is not None:
            try:self.iconphoto(True,self.icon_image)
            except tk.TclError:pass

    def theme(self):
        s=ttk.Style(self)
        if 'clam' in s.theme_names():s.theme_use('clam')
        s.configure('TNotebook',background=BG,borderwidth=0)
        s.configure('TNotebook.Tab',font=('Segoe UI',9,'bold'),padding=(9,9),background='#dce8f2',foreground=INK)
        s.map('TNotebook.Tab',background=[('selected','#fff')],foreground=[('selected',BRAND)])
        s.configure('Treeview',font=('Segoe UI',9),rowheight=27,background='#fff',fieldbackground='#fff',foreground=INK,borderwidth=0)
        s.configure('Treeview.Heading',font=('Segoe UI',9,'bold'),background='#e6eef6',foreground=INK,padding=7)
        s.map('Treeview',background=[('selected','#d5efed')],foreground=[('selected',INK)])
        s.configure('TCombobox',font=('Segoe UI',10),padding=5)
        s.configure('Horizontal.TProgressbar',troughcolor='#dce8f2',background=BRAND,thickness=8)

    def label(self,parent,text,**kw):
        return tk.Label(parent,text=text,font=kw.pop('font',('Segoe UI',10)),bg=kw.pop('bg','#fff'),fg=kw.pop('fg',INK),**kw)

    def button(self,parent,text,cmd,bg=BRAND,fg='#fff'):
        active = BRAND_ACCENT if bg not in ('#dce9f4','#dce8f2',BRAND_SOFT) else '#cfe3e2'
        return tk.Button(parent,text=text,command=cmd,bg=bg,fg=fg,activebackground=active,
            activeforeground=BRAND_DEEP,relief='flat',bd=0,cursor='hand2',font=('Segoe UI',10,'bold'),padx=17,pady=9)

    def make_ui(self):
        head=tk.Frame(self,bg=BRAND_DEEP,height=68);head.pack(fill='x');head.pack_propagate(False)
        brand=tk.Frame(head,bg=BRAND_DEEP);brand.pack(side='left',fill='y',padx=(14,12),pady=8)
        self.small_logo = None
        if self.logo_image is not None:
            self.small_logo = self.logo_image.subsample(max(1, (self.logo_image.height()+43)//44))
        _wormhole_button(brand, self.small_logo).pack(side="left", padx=(0, 12))
        b=tk.Frame(brand,bg=BRAND_DEEP);b.pack(side='left',fill='y')
        tk.Label(b,text='DIAGNOSTIC DU kOA DIGITAL ECOSYSTEM',bg=BRAND_DEEP,fg='white',font=('Segoe UI',15,'bold')).pack(anchor='w')
        tk.Label(b,text='Validation des applications et des parcours métier',
                 bg=BRAND_DEEP,fg='#c4dddc',font=('Segoe UI',10)).pack(anchor='w',pady=(5,0))
        self.verdict=tk.Label(head,text='NON EXÉCUTÉ',bg=BRAND_DARK,fg='#f2d5a1',font=('Segoe UI',11,'bold'),padx=12,pady=6)
        self.verdict.pack(side='right',padx=26)

        ctrl=tk.Frame(self,bg='#fff',highlightbackground='#d2e0ee',highlightthickness=1)
        ctrl.pack(fill='x',padx=23,pady=(16,8))
        strip=tk.Frame(ctrl,bg='#fff');strip.pack(fill='x',padx=16,pady=(13,6))
        self.label(strip,'RACINE DES DÉPÔTS',fg=MUTED).grid(row=0,column=0,sticky='w')
        self.label(strip,'CAMPAGNE',fg=MUTED).grid(row=0,column=2,sticky='w',padx=(15,0))
        e=tk.Entry(strip,textvariable=self.rootvar,relief='solid',bd=1,font=('Consolas',10),fg=INK)
        e.grid(row=1,column=0,sticky='ew',ipady=8,pady=6)
        self.button(strip,'…',self.choose_root,bg=BRAND_SOFT,fg=INK).grid(row=1,column=1,padx=(7,0))
        cb=ttk.Combobox(strip,textvariable=self.campaignvar,values=list(self.campaigns),state='readonly',width=24)
        cb.grid(row=1,column=2,sticky='ew',padx=(15,0))
        strip.columnconfigure(0,weight=4);strip.columnconfigure(2,weight=1)
        actions=tk.Frame(ctrl,bg='#fff');actions.pack(fill='x',padx=16,pady=(0,13))
        self.runbtn=self.button(actions,'LANCER LA CAMPAGNE',self.start,bg=BRAND)
        self.runbtn.pack(side='left')
        self.button(actions,'OUVRIR LES RAPPORTS',self.open_reports,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=(9,0))
        self.button(actions,'RECHARGER L’HISTORIQUE',self.refresh_history,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=(9,0))
        self.button(actions,'CONFIG E2E',self.open_local_config,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=(9,0))
        self.button(actions,'EXPORT AUDIT',self.export_audit_gui,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=(9,0))
        tk.Checkbutton(actions,text='Sondes API locales',variable=self.network,command=self.update_remote,
            bg='#fff',fg=INK,selectcolor='#fff',font=('Segoe UI',10)).pack(side='left',padx=(22,0))
        tk.Checkbutton(actions,text='Sondes distantes',variable=self.remote,command=self.update_remote,
            bg='#fff',fg=INK,selectcolor='#fff',font=('Segoe UI',10)).pack(side='left',padx=(10,0))
        self.remote_box=tk.Checkbutton(actions,text='J’autorise explicitement les GET/HEAD distants',variable=self.ack_remote,
            bg='#fff',fg=INK,selectcolor='#fff',font=('Segoe UI',9))
        self.remote_box.pack(side='left',padx=(10,0))
        local=tk.Frame(ctrl,bg='#fff');local.pack(fill='x',padx=16,pady=(0,8))
        tk.Checkbutton(local,text='Read private evidence and import results into GitHub Audit',
            variable=self.audit_enabled,bg='#fff',fg=INK).grid(row=0,column=0,sticky='w')
        ttk.Entry(local,textvariable=self.audit_dir,width=45).grid(row=0,column=1,sticky='ew',padx=8)
        self.button(local,'Audit folder…',self.choose_audit,bg=BRAND_SOFT,fg=INK).grid(row=0,column=2)
        local.columnconfigure(1,weight=1)
        legacy_gap=tk.Frame(self,bg=BG,height=5);legacy_gap.pack(fill='x')

        stats=tk.Frame(self,bg=BG);stats.pack(fill='x',padx=23,pady=(0,12))
        self.stats={}
        for i,(key,title) in enumerate([('repos','DÉPÔTS ACCESSIBLES'),('relations','RELATIONS CARTOGRAPHIÉES'),
                                         ('proven','ÉCHANGES CORRÉLÉS'),('journeys','PARCOURS CORROBORÉS'),('levels','NIVEAUX TERMINÉS')]):
            box=tk.Frame(stats,bg='#fff',highlightbackground='#d2e0ee',highlightthickness=1)
            box.grid(row=0,column=i,sticky='nsew',padx=(0,8) if i<4 else 0)
            stats.columnconfigure(i,weight=1)
            self.label(box,title,bg='#fff',fg=MUTED,font=('Segoe UI',9,'bold')).pack(anchor='w',padx=17,pady=(10,0))
            num=self.label(box,'—',bg='#fff',fg=BRAND,font=('Segoe UI',22,'bold'))
            num.pack(anchor='w',padx=17,pady=(0,10))
            self.stats[key]=num
        bar=tk.Frame(self,bg=BG);bar.pack(fill='x',padx=23,pady=(0,7))
        self.progress=ttk.Progressbar(bar,mode='determinate',maximum=len(self.manifest['levels']))
        self.progress.pack(fill='x',side='left',expand=True)
        self.progress_text=self.label(bar,'Prêt à analyser',bg=BG,fg=MUTED,font=('Segoe UI',9))
        self.progress_text.pack(side='right',padx=(15,0))

        # Legacy campaign controls are preserved and shown on their original pages,
        # while the new home gets the available vertical workspace.
        self.legacy_panels=(ctrl,legacy_gap,stats,bar)
        self.legacy_pack_options=[{k:v for k,v in widget.pack_info().items()
                                  if k not in ('in','before','after')}
                                  for widget in self.legacy_panels]
        self.navigation_shell=ttk.Frame(self);self.navigation_shell.pack(fill='both',expand=True,padx=8,pady=(4,5))
        self.sidebar=tk.Frame(self.navigation_shell,bg='#e6efef',width=188);self.sidebar.pack(side='left',fill='y');self.sidebar.pack_propagate(False)
        ttk.Style(self).layout('Side.TNotebook.Tab',[])
        self.main_tabs=ttk.Notebook(self.navigation_shell,style='Side.TNotebook')
        self.main_tabs.pack(side='left',fill='both',expand=True,padx=(6,0))
        self.campaign_page=ttk.Frame(self.main_tabs)
        self.campaign_history=ttk.Frame(self.main_tabs)
        self.advanced_page=ttk.Frame(self.main_tabs)
        from koa_ecosystem_diag.alignment_ui import AlignmentView
        self.alignment_page=AlignmentView(self.main_tabs,self.rootvar)
        from koa_ecosystem_diag.navigation_shell_ui import ArchiveHome, ReportsHome, SettingsHome
        self.home_page=ArchiveHome(self.main_tabs,self);self.reports_page=ReportsHome(self.main_tabs,self);self.settings_page=SettingsHome(self.main_tabs,self)
        self.main_tabs.add(self.home_page,text='Vue d’ensemble')
        self.main_tabs.add(self.reports_page,text='Rapports privés')
        self.main_tabs.add(self.settings_page,text='Paramètres et synchronisation')
        self.main_tabs.add(self.alignment_page,text='Aligner les dépôts')
        from koa_ecosystem_diag.contracts_workspace_ui import ContractsWorkspace
        self.contracts_page=ContractsWorkspace(self.main_tabs,self.rootvar,self.alignment_page)
        self.main_tabs.add(self.contracts_page,text='Contrats et mandats')
        from koa_ecosystem_diag.owner_evidence_ui import OwnerEvidencePage
        self.owner_evidence_page=OwnerEvidencePage(self.main_tabs,self)
        self.main_tabs.add(self.owner_evidence_page,text='Preuves propriétaires')
        from koa_ecosystem_diag.qualification_gate_ui import QualificationGatePage
        self.qualification_gate_page=QualificationGatePage(self.main_tabs,self)
        self.main_tabs.add(self.qualification_gate_page,text='Qualification')
        from koa_ecosystem_diag.e2e_planning_ui import E2EPlanningPage
        self.e2e_planning_page=E2EPlanningPage(self.main_tabs,self,HERE)
        self.main_tabs.add(self.e2e_planning_page,text='Campagnes E2E')
        self.main_tabs.add(self.campaign_page,text='Validation')
        self.main_tabs.add(self.campaign_history,text='Historique des validations')
        self.main_tabs.add(self.advanced_page,text='Outils avancés')
        advanced_top=ttk.Frame(self.advanced_page);advanced_top.pack(fill='x',padx=10,pady=8)
        ttk.Label(advanced_top,text='Outil avancé').pack(side='left')
        self.advanced_choice=ttk.Combobox(advanced_top,state='readonly',width=43);self.advanced_choice.pack(side='left',padx=7)
        self.tabs=ttk.Notebook(self.advanced_page,style='Side.TNotebook')
        self.tabs.pack(fill='both',expand=True)
        self.main_tabs.bind('<<NotebookTabChanged>>',self.on_main_tab_changed)
        self.tabs.bind('<<NotebookTabChanged>>',self.on_main_tab_changed)
        self.tab_validation=tk.Frame(self.tabs,bg='#fff')
        self.tab_overview=tk.Frame(self.tabs,bg='#fff');self.tab_levels=tk.Frame(self.tabs,bg='#fff')
        self.tab_rel=tk.Frame(self.tabs,bg='#fff');self.tab_registry=tk.Frame(self.tabs,bg='#fff');self.tab_journeys=tk.Frame(self.tabs,bg='#fff')
        self.tab_boundary_evidence=tk.Frame(self.tabs,bg='#fff');self.tab_imports=tk.Frame(self.tabs,bg='#fff')
        self.tab_evidence=tk.Frame(self.tabs,bg='#fff');self.tab_history=tk.Frame(self.tabs,bg='#fff')
        self.tab_console=tk.Frame(self.tabs,bg='#fff')
        self.tab_ports=tk.Frame(self.tabs,bg='#fff')
        for frame,name in ((self.tab_validation,'Rapports et IK'),(self.tab_overview,'Synthèse'),(self.tab_ports,'Ports C0'),(self.tab_levels,'Niveaux LevelUpDiag'),
                           (self.tab_rel,'Relations inter-repos'),(self.tab_registry,'Registre des frontières'),(self.tab_journeys,'Parcours E2E'),
                           (self.tab_boundary_evidence,'Matrice de preuves'),(self.tab_imports,'Exports de traces'),
                           (self.tab_evidence,'Constats et preuves'),(self.tab_history,'Historique'),
                           (self.tab_console,'Journal d’exécution')):
            self.tabs.add(frame,text=name)
        choices={self.tabs.tab(t,'text'):t for t in self.tabs.tabs()}
        self.advanced_choice.configure(values=list(choices));self.advanced_choice.set(next(iter(choices)))
        self.advanced_choice.bind('<<ComboboxSelected>>',lambda _:self.tabs.select(choices[self.advanced_choice.get()]))
        self.tabs.bind('<<NotebookTabChanged>>',lambda _:self.advanced_choice.set(self.tabs.tab(self.tabs.select(),'text')) if self.tabs.select() else None,add='+')
        self.make_validation_center();self.make_overview();self.make_ports();self.make_levels();self.make_relations();self.make_registry();self.make_journeys()
        self.make_boundary_evidence();self.make_imports();self.make_evidence();self.make_history();self.make_console()
        self.workspace=CampaignWorkspace(self,self.campaign_page,self.campaign_history,HERE,python_console())
        for btn in (self.hub_fast_btn,self.hub_mid_btn,self.hub_deep_btn,self.hub_stop_btn):
            btn.pack_forget()
        for row in self.manifest['levels']:
            self.level_tree.insert('', 'end',iid=row['id'],values=(row['id'],row['name'],'À exécuter','OUI' if row['required'] else 'NON'))
        self.footer=self.label(self,'Validation : lecture seule par défaut • E2E métier : opt-in séparé • Redémarrage : confirmation',
                               bg=BG,fg=MUTED,font=('Segoe UI',9))
        self.footer.pack(side='bottom',anchor='w',padx=24,pady=(0,5),before=self.navigation_shell)
        self.make_sidebar()
        self.main_tabs.select(self.home_page)
        self.after_idle(self.on_main_tab_changed)

    def on_main_tab_changed(self,_=None):
        """Show the legacy campaign toolbar only where it is relevant."""
        selected=self.main_tabs.select()
        if selected==str(self.contracts_page):self.contracts_page.enter()
        if selected==str(self.home_page):self.home_page.refresh()
        if selected==str(self.owner_evidence_page):self.owner_evidence_page.enter()
        if selected==str(self.qualification_gate_page):self.qualification_gate_page.enter()
        if selected==str(self.settings_page):self.settings_page.enter()
        if hasattr(self,'nav_buttons'):self.highlight_route(selected)
        if selected in (str(self.alignment_page),str(self.contracts_page),str(self.home_page),str(self.reports_page),str(self.settings_page),str(self.owner_evidence_page),str(self.qualification_gate_page),str(self.e2e_planning_page)):
            self.verdict.pack_forget()
        elif not self.verdict.winfo_manager(): self.verdict.pack(side='right',padx=26)
        show_legacy = (selected == str(self.advanced_page)
                       and self.tabs.select() == str(self.tab_levels))
        for widget,original in zip(self.legacy_panels,self.legacy_pack_options):
            packed = bool(widget.winfo_manager())
            if not show_legacy and packed:
                widget.pack_forget()
            elif show_legacy and not packed:
                widget.pack(before=self.navigation_shell, **original)

    def make_sidebar(self):
        self.nav_buttons={}
        groups=[('PILOTAGE',[('home','Vue d’ensemble'),('alignment','Alignement'),('contracts','Contrats'),('mandates','Mandats IA'),('owner-evidence','Preuves propriétaires'),('qualification','Qualification'),('e2e','Campagnes E2E'),('validation','Validation')]),('CONSULTATION',[('matrix','Matrices contractuelles'),('history','Historique alignement'),('validation-history','Historique validation'),('reports','Rapports privés')]),('ADMINISTRATION',[('sync','Synchronisation'),('settings','Paramètres'),('advanced','Outils avancés')])]
        for group,items in groups:
            tk.Label(self.sidebar,text=group,bg='#e6efef',fg=MUTED,font=('Segoe UI',9,'bold'),anchor='w').pack(fill='x',padx=10,pady=(9,2))
            for key,label in items:
                b=tk.Button(self.sidebar,text=label,anchor='w',relief='flat',bd=0,bg='#e6efef',fg=INK,activebackground='#cfe3e2',font=('Segoe UI',9),padx=10,pady=4,command=lambda k=key:self.navigate(k));b.pack(fill='x',padx=3);self.nav_buttons[key]=b

    def highlight_route(self,selected):
        pages={'home':self.home_page,'alignment':self.alignment_page,'contracts':self.contracts_page,'owner-evidence':self.owner_evidence_page,'qualification':self.qualification_gate_page,'e2e':self.e2e_planning_page,'validation':self.campaign_page,'validation-history':self.campaign_history,'reports':self.reports_page,'advanced':self.advanced_page,'settings':self.settings_page}
        for key,b in self.nav_buttons.items():b.configure(bg='#cfe3e2' if key in pages and str(pages[key])==selected else '#e6efef')

    def navigate(self,key):
        pages={'home':self.home_page,'alignment':self.alignment_page,'contracts':self.contracts_page,'owner-evidence':self.owner_evidence_page,'qualification':self.qualification_gate_page,'e2e':self.e2e_planning_page,'validation':self.campaign_page,'validation-history':self.campaign_history,'reports':self.reports_page,'advanced':self.advanced_page}
        if key in pages:self.main_tabs.select(pages[key]);return
        if key in ('mandates','matrix','discover'):
            self.main_tabs.select(self.contracts_page);self.contracts_page.enter()
            ws=self.contracts_page
            if ws.context!=ws.root() or not ws.views:return
            ws.notebook.select(ws.discovery)
            ws.discovery.select_view({'mandates':'Mandats IA','matrix':'Matrice','discover':'Découvertes'}[key])
            if key=='discover':ws.discovery.scan_now()
            return
        view=self.alignment_page
        if key in ('sync','settings'):
            self.main_tabs.select(self.settings_page);self.settings_page.enter();self.settings_page.tabs.select(self.settings_page.audit if key=='sync' else self.settings_page.monitor);return
        self.main_tabs.select(view)
        if key=='observe':view.start()
        elif key=='history':view.open_history()
        elif key=='sync-now':view.operations.sync_panel.now()

    def open_advanced(self, tab):
        self.main_tabs.select(self.advanced_page)
        self.tabs.select(tab)

    def tree(self,parent,columns,widths,stretch=None):
        container=tk.Frame(parent,bg='#fff');container.pack(fill='both',expand=True,padx=13,pady=12)
        tree=ttk.Treeview(container,columns=columns,show='headings',selectmode='browse')
        for col,w in zip(columns,widths):
            tree.heading(col,text=col)
            tree.column(col,width=w,minwidth=70,stretch=(col in (stretch or [])))
        y=ttk.Scrollbar(container,orient='vertical',command=tree.yview)
        x=ttk.Scrollbar(container,orient='horizontal',command=tree.xview)
        tree.configure(yscrollcommand=y.set,xscrollcommand=x.set)
        tree.grid(row=0,column=0,sticky='nsew');y.grid(row=0,column=1,sticky='ns');x.grid(row=1,column=0,sticky='ew')
        container.rowconfigure(0,weight=1);container.columnconfigure(0,weight=1)
        for status in ('PASS','WARN','FAIL','SKIP','BLOCKED','PARTIAL','ERROR','INFRA_ERROR'):
            tree.tag_configure(status,foreground=code_color(status))
        return tree

    def make_validation_center(self):
        """Main intent-first workspace; all legacy tabs stay available."""
        pane=tk.Frame(self.tab_validation,bg='#fff');pane.pack(fill='both',expand=True,padx=16,pady=10)
        heading=tk.Frame(pane,bg='#fff');heading.pack(fill='x')
        self.label(heading,'VALIDATION DE L’ÉCOSYSTÈME',bg='#fff',fg=BRAND,
                   font=('Segoe UI',15,'bold')).pack(side='left')
        self.hub_status=self.label(heading,'Prêt — aucune validation exécutée dans cette session',bg='#fff',fg=MUTED,
                    font=('Segoe UI',9))
        self.hub_status.pack(side='right')
        actions=tk.Frame(pane,bg='#fff');actions.pack(fill='x',pady=(8,5))
        self.hub_fast_btn=self.button(actions,'VALIDATION RAPIDE TOTALE',
                                      lambda:self.hub_begin('rapide'),bg=BRAND)
        self.hub_fast_btn.pack(side='left',padx=(0,10))
        self.hub_mid_btn=self.button(actions,'INTERMÉDIAIRE · PREUVES',
                                     lambda:self.hub_begin('intermediaire'),bg=BRAND)
        self.hub_mid_btn.pack(side='left',padx=(0,10))
        self.hub_deep_btn=self.button(actions,'VALIDATION APPROFONDIE',
                                      lambda:self.hub_begin('approfondie'),bg=BRAND_DARK)
        self.hub_deep_btn.pack(side='left',padx=(0,10))
        self.hub_stop_btn=self.button(actions,'ARRÊTER LA VALIDATION',self.hub_stop,bg=RED)
        self.hub_stop_btn.config(state='disabled')
        self.hub_stop_btn.pack(side='left',padx=(0,10))
        self.button(actions,'RAPPORT',self.hub_open_report,bg=BRAND_SOFT,fg=INK).pack(side='right')
        self.label(pane,'Le mode intermédiaire collecte des preuves développeur. Le test métier IK et le redémarrage restent séparés.',
                   bg='#fff',fg=MUTED,font=('Segoe UI',9)).pack(anchor='w',pady=(0,6))
        self.hub_progress_bar=ttk.Progressbar(pane,mode='determinate',maximum=1)
        self.hub_progress_bar.pack(fill='x',pady=(0,3))
        self.hub_progress_info=self.label(pane,'',bg='#fff',fg=MUTED,font=('Segoe UI',9))
        self.hub_progress_info.pack(anchor='w',pady=(0,6))
        stats=tk.Frame(pane,bg='#fff');stats.pack(fill='x',pady=(0,5))
        self.hub_metrics={}
        for key,title in (('verdict','BILAN'),('ports','SERVICES C0'),('essential','ESSENTIELS'),('links','LIAISONS TCP')):
            card=tk.Frame(stats,bg='#eef6f5',highlightthickness=1,highlightbackground='#d2e0dd')
            card.pack(side='left',fill='x',expand=True,padx=(0,7))
            self.label(card,title,bg='#eef6f5',fg=MUTED,font=('Segoe UI',8,'bold')).pack(anchor='w',padx=11,pady=(5,0))
            value=self.label(card,'—',bg='#eef6f5',fg=BRAND,font=('Segoe UI',13,'bold'))
            value.pack(anchor='w',padx=11,pady=(0,5));self.hub_metrics[key]=value
        self.hub_views=ttk.Notebook(pane);self.hub_views.pack(fill='both',expand=True)
        self.hub_overview=tk.Frame(self.hub_views,bg='#fff')
        self.hub_apps=tk.Frame(self.hub_views,bg='#fff')
        self.hub_links=tk.Frame(self.hub_views,bg='#fff')
        self.hub_steps=tk.Frame(self.hub_views,bg='#fff')
        self.hub_causes=tk.Frame(self.hub_views,bg='#fff')
        self.hub_levels=tk.Frame(self.hub_views,bg='#fff')
        self.hub_remediations=tk.Frame(self.hub_views,bg='#fff')
        self.hub_ik=tk.Frame(self.hub_views,bg='#fff')
        for tab,title in ((self.hub_overview,'Vue d’ensemble'),(self.hub_apps,'Applications'),
                          (self.hub_links,'Connexions'),(self.hub_causes,'Causes et preuves'),
                          (self.hub_levels,'Niveaux LevelUpDiag'),(self.hub_remediations,'Plan de correction'),
                          (self.hub_ik,'Interaction Kernel E2E'),(self.hub_steps,'Étapes et rapports')):
            self.hub_views.add(tab,text=title)
        self.hub_overview_text=tk.Text(self.hub_overview,wrap='word',font=('Segoe UI',10),bg='#f3f9f8',fg=INK,
                                      padx=12,pady=12,relief='flat')
        self.hub_overview_text.pack(fill='both',expand=True,padx=8,pady=8)
        self.hub_set_text(self.hub_overview_text,
            'Validation rapide : disponibilité de tous les services C0 et de leurs connexions déclarées.\n\n'
            'Validation approfondie : contrôle rapide + endpoints de santé connus + campagne LevelUpDiag intégrale sans écriture métier.\n\n'
            'Les composants volontairement arrêtés sont signalés, sans être déclarés défaillants.\n'
            'Une connexion TCP ne prouve jamais une transaction Interaction Kernel E2E.')
        apps_toolbar=tk.Frame(self.hub_apps,bg='#fff');apps_toolbar.pack(fill='x',padx=8,pady=(5,0))
        self.button(apps_toolbar,'RETESTER LES APPLICATIONS',lambda:self.hub_begin('rapide'),bg=BRAND_SOFT,fg=INK).pack(side='left')
        self.button(apps_toolbar,'DÉTAIL DE LA SÉLECTION',self.hub_show_app,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=8)
        self.button(apps_toolbar,'PORTS C0',lambda:self.open_advanced(self.tab_ports),bg=BRAND_SOFT,fg=INK).pack(side='right')
        ap=tk.Frame(self.hub_apps,bg='#fff');ap.pack(fill='both',expand=True,padx=8,pady=5)
        self.hub_apps_tree=ttk.Treeview(ap,columns=('port','status','health','detail'),show='tree headings')
        self.hub_apps_tree.heading('#0',text='Application / service')
        for col,title,width in (('port','Port',80),('status','État C0',185),('health','Santé HTTP',128),('detail','Précision',380)):
            self.hub_apps_tree.heading(col,text=title);self.hub_apps_tree.column(col,width=width,stretch=(col=='detail'))
        self.hub_apps_tree.column('#0',width=250,stretch=True)
        sc=ttk.Scrollbar(ap,command=self.hub_apps_tree.yview)
        self.hub_apps_tree.configure(yscrollcommand=sc.set)
        self.hub_apps_tree.pack(side='left',fill='both',expand=True);sc.pack(side='right',fill='y')
        self.hub_apps_tree.bind('<Double-1>',lambda _:self.hub_show_app())
        linkbar=tk.Frame(self.hub_links,bg='#fff');linkbar.pack(fill='x',padx=8,pady=5)
        self.button(linkbar,'RETESTER LES CONNEXIONS',lambda:self.hub_begin('rapide'),bg=BRAND_SOFT,fg=INK).pack(side='left')
        self.button(linkbar,'DÉTAIL DE LA LIAISON',self.hub_show_link,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=8)
        self.button(linkbar,'PARCOURS E2E EXISTANTS',lambda:self.open_advanced(self.tab_journeys),bg=BRAND_SOFT,fg=INK).pack(side='right')
        frame=tk.Frame(self.hub_links,bg='#fff');frame.pack(fill='both',expand=True,padx=8,pady=5)
        self.hub_links_tree=ttk.Treeview(frame,columns=('name','source','target','status'),show='headings')
        for col,title,width in (('name','Liaison',330),('source','De',175),('target','Vers',175),('status','Résultat',210)):
            self.hub_links_tree.heading(col,text=title);self.hub_links_tree.column(col,width=width,stretch=(col=='name'))
        sc=ttk.Scrollbar(frame,command=self.hub_links_tree.yview)
        self.hub_links_tree.configure(yscrollcommand=sc.set)
        self.hub_links_tree.pack(side='left',fill='both',expand=True);sc.pack(side='right',fill='y')
        self.hub_links_tree.bind('<Double-1>',lambda _:self.hub_show_link())
        tail=tk.Frame(self.hub_links,bg='#fff');tail.pack(fill='x',padx=9,pady=(0,8))
        self.label(tail,'IK métier : aucun E2E authentifié n’est lancé automatiquement.',bg='#fff',fg=MUTED).pack(side='left')
        self.button(tail,'CONFIGURER E2E OFFICIEL',self.hub_ik_preflight,bg=BRAND_SOFT,fg=INK).pack(side='right')
        self.hub_steps_text=tk.Text(self.hub_steps,wrap='word',font=('Consolas',10),bg='#f3f9f8',fg=INK,
                                    padx=12,pady=12,relief='flat')
        self.hub_steps_text.pack(fill='both',expand=True,padx=8,pady=8)
        self.hub_set_text(self.hub_steps_text,'Aucune validation complète enregistrée pour cette session.')
        self.label(self.hub_causes,'Actions recommandées depuis les rapports LevelUpDiag réels — aucun PASS ajouté automatiquement.',
                   bg='#fff',fg=MUTED,font=('Segoe UI',9)).pack(anchor='w',padx=8,pady=(7,4))
        causesbar=tk.Frame(self.hub_causes,bg='#fff');causesbar.pack(fill='x',padx=8)
        self.button(causesbar,'DÉTAIL DU CONSTAT',self.hub_show_cause,bg=BRAND_SOFT,fg=INK).pack(side='left')
        self.hub_causes_tree=self.tree(self.hub_causes,('Priorité','Cause','Niveaux','Action'),(90,280,120,670),stretch=('Action',))
        self.hub_causes_tree.bind('<Double-1>',lambda _:self.hub_show_cause())
        levelsbar=tk.Frame(self.hub_levels,bg='#fff');levelsbar.pack(fill='x',padx=8,pady=(5,0))
        self.button(levelsbar,'DÉTAIL DU NIVEAU',self.hub_show_level,bg=BRAND_SOFT,fg=INK).pack(side='left')
        self.button(levelsbar,'ONGLET NIVEAUX EXISTANT',lambda:self.open_advanced(self.tab_levels),
                    bg=BRAND_SOFT,fg=INK).pack(side='right')
        self.hub_levels_tree=self.tree(self.hub_levels,('Niveau','Verdict','Constats à traiter','Intitulé'),
                                       (90,130,140,760),stretch=('Intitulé',))
        self.hub_levels_tree.bind('<Double-1>',lambda _:self.hub_show_level())
        remedbar=tk.Frame(self.hub_remediations,bg='#fff');remedbar.pack(fill='x',padx=8,pady=(6,0))
        self.label(remedbar,'Pistes fondées sur les rapports : fichiers inchangés, décisions humaines requises.',
                   bg='#fff',fg=MUTED).pack(side='left')
        self.button(remedbar,'DÉTAIL ET ACTION',self.hub_show_remediation,bg=BRAND_SOFT,fg=INK).pack(side='right')
        self.hub_remediations_tree=self.tree(self.hub_remediations,
            ('Priorité','Domaine','Propriétaire','Action'),(90,150,190,700),stretch=('Action',))
        self.hub_remediations_tree.bind('<Double-1>',lambda _:self.hub_show_remediation())
        self.make_ik_workspace()


    @staticmethod
    def hub_set_text(widget,text):
        widget.config(state='normal');widget.delete('1.0','end')
        widget.insert('1.0',text);widget.config(state='disabled')

    def hub_begin(self,mode):
        if alignment_activity(self):
            messagebox.showwarning('Opération en cours','Une opération d’alignement ou de contrats est déjà en cours.');return
        if self.hub_running or self.running or self.ports_running or self.reboot_running or self.ik_busy:
            messagebox.showwarning('Validation','Une autre opération est déjà en cours.');return
        root=Path(self.rootvar.get()).expanduser()
        selection=validation_hub.HUB_CAMPAIGNS.get(mode)
        label='intermédiaire' if mode=='intermediaire' else mode
        try:
            total=len(resolve_campaign(self.manifest,selection)) if selection else 0
        except (ValueError, KeyError) as exc:
            messagebox.showerror('Validation',str(exc));return
        cancel=threading.Event()
        self.hub_cancel=cancel
        self.hub_running=True
        self.hub_started=self.hub_activity=time.monotonic()
        self.hub_complete=set()
        self.hub_active={}
        self.hub_total=total
        self.hub_status.config(text='Préparation de la validation '+label+'…',fg=BRAND)
        for b in (self.hub_fast_btn,self.hub_mid_btn,self.hub_deep_btn):b.config(state='disabled')
        self.hub_stop_btn.config(state='normal')
        self.hub_progress_bar.config(mode='indeterminate',value=0)
        self.hub_progress_bar.start(75)
        self.hub_set_text(self.hub_steps_text,'Validation en cours. Les résultats affichés proviennent du dernier rapport terminé.')

        def worker():
            try:
                result=launch_validation(python_console(),HERE,root,mode,cancel,
                    lambda line:self.q.put(('hub_progress',line)))
                self.q.put(('hub_done',result))
            except ValidationCancelled:
                self.q.put(('hub_cancelled',None))
            except Exception as exc:
                self.q.put(('hub_error',type(exc).__name__+': '+str(exc)))

        try:
            threading.Thread(target=worker,daemon=True,name='koa-central-validation').start()
        except RuntimeError as exc:
            self.hub_end()
            self.hub_status.config(text='Impossible de démarrer : '+str(exc),fg=RED)

    def hub_stop(self):
        if self.hub_cancel is None or self.hub_cancel.is_set():
            return
        self.hub_cancel.set()
        self.hub_stop_btn.config(state='disabled')
        self.hub_status.config(text='Arrêt de la validation et de ses processus…',fg=AMBER)

    def hub_event(self,line):
        self.hub_activity=time.monotonic()
        marker=line.removeprefix('LevelUpDiag : ')
        if marker.startswith('LEVEL_START='):
            level, _, name=marker.removeprefix('LEVEL_START=').partition('|')
            self.hub_active[level]=name
        elif marker.startswith('LEVEL='):
            level=marker.removeprefix('LEVEL=').split('|',1)[0]
            self.hub_active.pop(level,None)
            self.hub_complete.add(level)
        if self.hub_total and marker.startswith(('LEVEL_START=','LEVEL=')):
            self.hub_progress_bar.stop()
            self.hub_progress_bar.config(mode='determinate',maximum=self.hub_total,
                                         value=len(self.hub_complete))
        display=line
        if marker.startswith('LEVEL_START='):
            display=f'{level} · {name or "Démarrage"}'
        elif marker.startswith('LEVEL='):
            display=marker.removeprefix('LEVEL=').replace('|',' · ')
        elif marker.startswith('RUN_ROOT='):
            display='Campagne LevelUpDiag démarrée…'
        elif marker.startswith('SUMMARY='):
            display='Rapport LevelUpDiag disponible · synthèse en cours…'
        if not self.hub_cancel.is_set():
            self.hub_status.config(text=display,fg=BRAND)
        self.log('VALIDATION : '+line)

    def hub_tick(self):
        if not self.hub_running:
            return
        now=time.monotonic()
        elapsed=int(now-self.hub_started)
        quiet=int(now-self.hub_activity)
        text=f'Temps écoulé : {elapsed//60:02d}:{elapsed%60:02d} · Dernière activité signalée : il y a {quiet}s'
        if self.hub_total and (self.hub_complete or self.hub_active):
            text+=f' · Niveaux traités : {len(self.hub_complete)}/{self.hub_total}'
        if self.hub_active:
            text+=' · En cours : '+', '.join(sorted(self.hub_active))
        self.hub_progress_info.config(text=text)

    def hub_end(self,completed=False):
        self.hub_running=False
        self.hub_cancel=None
        self.hub_stop_btn.config(state='disabled')
        self.hub_progress_bar.stop()
        self.hub_progress_bar.config(mode='determinate',maximum=1,value=int(completed))
        self.hub_progress_info.config(text='')
        for b in (self.hub_fast_btn,self.hub_mid_btn,self.hub_deep_btn):b.config(state='normal')

    def hub_finish(self,result,folder):
        self.hub_end(completed=self.hub_running)
        self.hub_last=result;self.hub_last_folder=Path(folder)
        s=result['summary']
        label='intermédiaire' if s['mode']=='intermediaire' else s['mode']
        self.hub_metrics['verdict'].config(text=s['verdict'])
        self.hub_metrics['ports'].config(text=f"{s['services_accessibles']}/{s['port_count']}")
        self.hub_metrics['essential'].config(text=f"{s['services_essentiels_accessibles']}/{s['services_essentiels_total']}")
        self.hub_metrics['links'].config(text=f"{s['liaisons_extremites_accessibles']}/{s['liaisons_declarees']}")
        self.hub_status.config(text=f"{label.capitalize()} · {s['verdict']} · {result['checked_at_utc'][:19]} UTC",
                               fg=RED if s['verdict']=='ECART' else BRAND)
        self.hub_apps_tree.delete(*self.hub_apps_tree.get_children())
        health={x['id']:x for x in result.get('health',[])}
        owners=sorted({x['owner'] for x in result['services']})
        for owner in owners:
            self.hub_apps_tree.insert('','end',iid='owner:'+owner,text=owner.upper(),open=True)
            for app in (x for x in result['services'] if x['owner']==owner):
                h=health.get(app['id'],{})
                self.hub_apps_tree.insert('owner:'+owner,'end',iid='app:'+app['id'],text=app['id'],
                    values=(app['port'],app['status'],h.get('status','Non testé'),app['detail'][:170]))
        self.hub_links_tree.delete(*self.hub_links_tree.get_children())
        for index,link in enumerate(result['links']):
            self.hub_links_tree.insert('','end',iid='link:'+str(index),values=(
                link['name'],link['source'],link['target'],link['status']))
        src=result['repositories']
        present=sum(rec.get('present') is True for rec in src.values())
        verified=sum(rec.get('present') is not None for rec in src.values())
        self.hub_set_text(self.hub_overview_text,
            f"BILAN : {s['verdict']}\nMode : {label}\nDate : {result['checked_at_utc']}\n\n"
            f"SERVICES : {s['services_accessibles']}/{s['port_count']} ports joignables\n"
            f"ESSENTIELS : {s['services_essentiels_accessibles']}/{s['services_essentiels_total']}\n"
            f"Arrêtés ou inaccessibles : {s['services_non_demarras']} (pas nécessairement des pannes)\n"
            f"Erreurs d’identité : {s['anomalies_identite']}\n"
            f"Liaisons : {s['liaisons_extremites_accessibles']}/{s['liaisons_declarees']} paires avec deux extrémités TCP\n"
            f"Dépôts propriétaires présents : {present}/{verified} contrôlables\n"
            f"Transactions E2E authentifiées : 0\n\n"
            f"CAMPAGNE LEVELUPDIAG : {result['campaign']['verdict'] if result.get('campaign') else 'Non exécutée (mode rapide)'}\n\n"
            f"{s['precision']}\n\n"
            f"Suite logique : ouvre Applications ou Connexions pour trouver le service, puis double-clique pour le détail.")
        campaign=result.get('campaign')
        triage=(campaign or {}).get('triage') if isinstance(campaign,dict) else None
        self.hub_causes_tree.delete(*self.hub_causes_tree.get_children())
        self.hub_levels_tree.delete(*self.hub_levels_tree.get_children())
        self.hub_remediations_tree.delete(*self.hub_remediations_tree.get_children())
        if isinstance(triage,dict):
            for i,row in enumerate(triage.get('causes', [])):
                self.hub_causes_tree.insert('','end',iid='cause:'+str(i),
                    values=(row['priorite'],row['titre'],','.join(row.get('niveaux',[])),row['action'][:180]))
            for i,row in enumerate(triage.get('niveaux', [])):
                count=sum(f['verdict'] not in ('PASS','SKIP') for f in row.get('constats',[]))
                self.hub_levels_tree.insert('','end',iid='level:'+str(i),
                    values=(row['id'],row['verdict'],count,row['nom']),tags=(row['verdict'],))
            causes=triage.get('causes',[])
            self.hub_set_text(self.hub_overview_text,
                self.hub_overview_text.get('1.0','end-1c') +
                f"\n\nPREUVES LEVELUPDIAG : {triage.get('requis_pass',0)}/{triage.get('requis_total',0)} " +
                f"contrôles obligatoires PASS\nCauses identifiées : {len(causes)}\n" +
                '\n'.join(f"- {r['priorite']} {r['titre']}" for r in causes))
        recovery=(campaign or {}).get('recovery') if isinstance(campaign,dict) else None
        if isinstance(recovery,dict):
            for i,row in enumerate(recovery.get('items',[])):
                self.hub_remediations_tree.insert('','end',iid='remedy:'+str(i),
                    values=(row.get('priority',''),row.get('category',''),row.get('owner',''),row.get('action','')[:180]))
        if s.get('domaines'):
            self.hub_set_text(self.hub_overview_text,
                self.hub_overview_text.get('1.0','end-1c')+'\n\nBILAN PAR DOMAINE :\n'+
                '\n'.join(f' - {k}: {v}' for k,v in s['domaines'].items()))
        self.hub_set_text(self.hub_steps_text,
            '1. Registre C0 et tous les ports : TERMINÉ\n'
            '2. Liaisons déclarées (présence des extrémités) : TERMINÉ\n'
            + ('3. Santé HTTP : TERMINÉ\n4. LevelUpDiag : '+str(campaign.get('verdict'))+'\n' if campaign else
               '3. Santé HTTP / LevelUpDiag : NON EXÉCUTÉ (mode rapide)\n')+
            '5. Transaction IK authentifiée : NON EXÉCUTÉE, option distincte\n\n'
            'Rapports : '+str(folder)+'\n'+
            ('Rapport LevelUpDiag : '+str(campaign.get('report_path','')) if campaign else '')+
            '\n\nLes tests applicatifs internes et les agents distants ne sont pas exécutés automatiquement.')
        if result.get('developer_evidence'):
            self.hub_set_text(self.hub_steps_text,self.hub_steps_text.get('1.0','end-1c')+
                '\n\nDossier développeur · bouton Rapport : preuves-index.json, preuves-constats.csv et preuves-journal.jsonl.')
        if result.get('application_test_suites'):
            self.hub_set_text(self.hub_steps_text,self.hub_steps_text.get('1.0','end-1c')+
                f"\n\nSuites propriétaires référencées : {len(result['application_test_suites'])} (NON exécutées ; voir détail Applications et tests_applicatifs.csv).")
        self.log('CENTRE VALIDATION : '+s['mode']+' / '+s['verdict']+' / '+str(folder))
        # Keep the summary as the first stop; detailed causes are one click away.
        self.hub_views.select(self.hub_overview)

    def hub_show_cause(self):
        selected=self.hub_causes_tree.selection()
        triage=((self.hub_last or {}).get('campaign') or {}).get('triage') or {}
        if not selected or not selected[0].startswith('cause:'):return
        i=int(selected[0].split(':',1)[1]);rows=triage.get('causes',[])
        if 0<=i<len(rows):
            self.show_detail('Cause et preuves — '+rows[i]['titre'],
                             json.dumps(rows[i],ensure_ascii=False,indent=2))

    def hub_show_level(self):
        selected=self.hub_levels_tree.selection()
        triage=((self.hub_last or {}).get('campaign') or {}).get('triage') or {}
        if not selected or not selected[0].startswith('level:'):return
        i=int(selected[0].split(':',1)[1]);rows=triage.get('niveaux',[])
        if 0<=i<len(rows):
            self.show_detail('Niveau LevelUpDiag — '+rows[i]['id'],
                             json.dumps(rows[i],ensure_ascii=False,indent=2))

    def hub_show_app(self):
        selected=self.hub_apps_tree.selection()
        if not selected or not selected[0].startswith('app:') or not self.hub_last:return
        sid=selected[0][4:]
        row=next((x for x in self.hub_last['services'] if x['id']==sid),None)
        if row:
            h=next((x for x in self.hub_last.get('health',[]) if x['id']==sid),None)
            info={'application':row,'sante_http':h,'depot':self.hub_last['repositories'].get(row['owner']),
                  'suites_proprietaires': [x for x in self.hub_last.get('application_test_suites',[])
                                         if x.get('owner')==row['owner']],
                  'avertissement':'Un endpoint accessible ne certifie pas les opérations métier de cette application.'}
            self.show_detail('Application C0 — '+sid,json.dumps(info,ensure_ascii=False,indent=2))

    def hub_show_link(self):
        selected=self.hub_links_tree.selection()
        if not selected or not self.hub_last:return
        index=int(selected[0].split(':')[1]);link=self.hub_last['links'][index]
        self.show_detail('Connexion — '+link['name'],json.dumps(link,ensure_ascii=False,indent=2))

    def make_ik_workspace(self):
        pane=tk.Frame(self.hub_ik,bg='#fff');pane.pack(fill='both',expand=True,padx=14,pady=10)
        self.label(pane,'TEST MÉTIER ORGO ↔ KONNAXION — ACTION DISTINCTE',bg='#fff',
                   fg=BRAND,font=('Segoe UI',12,'bold')).pack(anchor='w')
        self.label(pane,'Le précontrôle est en lecture seule. Le test officiel crée des données : ' 
                   'il exige des bases isolées, un World de test et une confirmation à chaque lancement.',
                   bg='#fff',fg=MUTED,wraplength=940,justify='left').pack(anchor='w',pady=(5,10))
        row=tk.Frame(pane,bg='#fff');row.pack(fill='x',pady=(0,8))
        self.label(row,'World de test (clé exacte) :',bg='#fff').pack(side='left')
        ttk.Entry(row,textvariable=self.ik_world,width=28).pack(side='left',padx=8)
        self.ik_preflight_btn=self.button(row,'PRÉCONTRÔLE IK',self.hub_ik_preflight,bg=BRAND_SOFT,fg=INK)
        self.ik_preflight_btn.pack(side='left',padx=5)
        self.button(row,'ATTESTER BASES TEST',self.hub_ik_attest,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=5)
        self.ik_run_btn=self.button(row,'EXÉCUTER LE E2E OFFICIEL',self.hub_ik_run,bg=BRAND)
        self.ik_run_btn.pack(side='left',padx=5)
        self.button(row,'DERNIER RÉSULTAT',self.hub_ik_history,bg=BRAND_SOFT,fg=INK).pack(side='right',padx=5)
        self.button(row,'IMPORTER UNE SORTIE',self.hub_ik_import,bg=BRAND_SOFT,fg=INK).pack(side='right',padx=5)
        self.ik_text=tk.Text(pane,wrap='word',font=('Consolas',10),bg='#f3f9f8',fg=INK,
                             padx=12,pady=12,relief='flat')
        self.ik_text.pack(fill='both',expand=True)
        self.hub_set_text(self.ik_text,
            'Étape 1 : fournir le World de test.\n'
            'Étape 2 : créer localement ik-e2e-test-authorization.local.json (voir GUIDE-E2E-V570.md).\n'
            'Étape 3 : PRÉCONTRÔLE IK : vérifie les ports, la configuration, Docker et le kit officiel.\n'
            'Étape 4 : seulement sur bases isolées, confirmer chaque transaction.\n\n'
            'Les résultats sont enregistrés sans stdout/stderr brut et ne sont jamais transformés en preuve globale.\n'
            'Le mode rapide et la validation approfondie ne déclenchent PAS ce test.')

    def hub_ik_preflight(self):
        if alignment_activity(self):
            messagebox.showwarning('Opération en cours','Une opération d’alignement ou de contrats est déjà en cours.');return
        self.hub_views.select(self.hub_ik)
        if self.workspace.running or self.hub_running or self.reboot_running or self.ik_busy or self.running:
            messagebox.showwarning('Interaction Kernel','Une opération est déjà en cours.');return
        world=self.ik_world.get().strip()
        root_text=self.rootvar.get().strip()
        if not root_text or not Path(root_text).expanduser().is_dir():
            messagebox.showerror('Interaction Kernel','Racine des dépôts invalide.');return
        root=Path(root_text).expanduser().resolve()
        self.ik_busy=True;self.ik_preflight_btn.config(state='disabled');self.ik_run_btn.config(state='disabled')
        self.hub_set_text(self.ik_text,'Précontrôle IK en cours (sans écriture ni démarrage de service)…')
        def worker():
            try:
                result=ik_e2e.preflight(root,HERE,world_key=world)
                self.q.put(('ik_preflight_done',result))
            except Exception as exc:
                self.q.put(('ik_error',type(exc).__name__))
        threading.Thread(target=worker,daemon=True,name='koa-ik-preflight').start()

    def hub_ik_import(self):
        path = filedialog.askopenfilename(parent=self, title='Sortie PowerShell du kit officiel',
                                         filetypes=[('Sortie texte', '*.txt *.log'), ('Tous', '*.*')])
        if not path:
            return
        try:
            result = ik_e2e.import_terminal_result(Path(path), HERE)
        except (OSError, ValueError) as exc:
            messagebox.showerror('Import IK', str(exc), parent=self)
            return
        self.hub_set_text(self.ik_text, json.dumps(result, ensure_ascii=False, indent=2))

    def hub_ik_history(self):
        folder=HERE/'reports'/'Diagnostic-kOA-Digital-Ecosystem'/'ik-e2e'
        files=sorted(folder.glob('*.json'),reverse=True) if folder.is_dir() else []
        if not files:
            self.hub_set_text(self.ik_text,'Aucun résultat E2E enregistré.');return
        file=files[0]
        try:
            if file.is_symlink() or file.stat().st_size > 50000:
                raise ValueError('Rapport invalide')
            result=json.loads(file.read_text(encoding='utf-8-sig'))
            if result.get('schema') != ik_e2e.SCHEMA or result.get('type') != 'transaction':
                raise ValueError('Schéma inconnu')
            self.hub_set_text(self.ik_text,'Dernier E2E enregistré (historique, pas un nouveau test) :\n\n'+
                              json.dumps(result,ensure_ascii=False,indent=2))
        except (OSError,TypeError,ValueError):
            self.hub_set_text(self.ik_text,'Historique E2E non lisible.')

    def hub_ik_attest(self):
        world=self.ik_world.get().strip()
        if not ik_e2e.WORLD_RE.fullmatch(world):
            messagebox.showerror('Attestation','Indique d’abord un World de test exact.');return
        if not messagebox.askyesno('Déclaration d’isolement',
            'Les DEUX bases de données Orgo et Konnaxion sont-elles réellement isolées de toute donnée de travail ou de production ?\n\n'
            'Cette action ne vérifie PAS l’isolement : tu assumes la responsabilité de la déclaration. '
            'Elle expirera dans une heure. Aucun test ne sera lancé maintenant.'):
            return
        typed=simpledialog.askstring('Double confirmation',
            'Pour attester l’isolement, saisis exactement BASES DE TEST ISOLEES :',parent=self)
        if typed != ik_e2e.ISOLATION_PHRASE:return
        try:
            path=ik_e2e.attest_isolated_test_environment(HERE,world,typed)
            self.hub_set_text(self.ik_text,'Attestation temporaire créée : '+str(path)+
                '\nAucune validation indépendante des bases. Précontrôle IK obligatoire avant tout E2E.')
        except (OSError,ValueError,PermissionError) as exc:
            messagebox.showerror('Attestation',str(exc))

    def hub_ik_run(self):
        if alignment_activity(self):
            messagebox.showwarning('Opération en cours','Une opération d’alignement ou de contrats est déjà en cours.');return
        if self.workspace.running or self.hub_running or self.ports_running or self.reboot_running or self.ik_busy or self.running:
            messagebox.showwarning('Interaction Kernel','Une autre opération est en cours.');return
        world=self.ik_world.get().strip()
        if not ik_e2e.WORLD_RE.fullmatch(world):
            messagebox.showerror('World de test','Indique une clé World valide et explicite.');return
        if not messagebox.askyesno('ATTENTION — test transactionnel',
            'Ce test officiel crée des données dans Orgo et Konnaxion.\n\n'
            'As-tu vérifié que les DEUX bases sont isolées et réservées aux tests, et que la déclaration locale est valide ?\n\n'
            'Aucun environnement de production ne doit être utilisé.'):
            return
        typed=simpledialog.askstring('Autorisation E2E',
                'Pour autoriser cette exécution unique, saisis exactement TEST E2E :',parent=self)
        if typed != ik_e2e.CONFIRM_PHRASE:return
        root_text=self.rootvar.get().strip()
        if not root_text or not Path(root_text).expanduser().is_dir():
            messagebox.showerror('Interaction Kernel','Racine des dépôts invalide.');return
        root=Path(root_text).expanduser().resolve()
        self.ik_busy=True;self.ik_preflight_btn.config(state='disabled');self.ik_run_btn.config(state='disabled')
        self.hub_set_text(self.ik_text,'Nouveau précontrôle complet, puis appel du script officiel si autorisé…')
        def worker():
            try:
                result=ik_e2e.run_e2e(root,HERE,
                    world_key=world,confirmation=typed,
                    progress=lambda line:self.q.put(('ik_progress',line)))
                self.q.put(('ik_run_done',result))
            except (OSError,ValueError,PermissionError) as exc:
                self.q.put(('ik_error',type(exc).__name__+': '+str(exc)))
        threading.Thread(target=worker,daemon=True,name='koa-ik-e2e').start()

    def hub_show_remediation(self):
        chosen=self.hub_remediations_tree.selection()
        recovery=((self.hub_last or {}).get('campaign') or {}).get('recovery') or {}
        if not chosen or not chosen[0].startswith('remedy:'):return
        i=int(chosen[0].split(':',1)[1]);items=recovery.get('items',[])
        if 0<=i<len(items):
            self.show_detail('Plan de correction — '+items[i]['id'],
                             json.dumps(items[i],ensure_ascii=False,indent=2))

    def hub_open_report(self):
        if not self.hub_last_folder or not self.hub_last_folder.exists():
            messagebox.showinfo('Rapport','Aucune validation du centre enregistrée.');return
        path=self.hub_last_folder
        try:
            if os.name=='nt':os.startfile(str(path))
            elif sys.platform=='darwin':subprocess.Popen(['open',str(path)])
            else:subprocess.Popen(['xdg-open',str(path)])
        except (OSError,ValueError) as exc:messagebox.showerror('Rapport',str(exc))

    def hub_restore_latest(self):
        base=HERE/'reports'/'Diagnostic-kOA-Digital-Ecosystem'/'validations'
        if not base.is_dir():return
        for file in sorted(base.glob('*/validation.json'),reverse=True):
            try:
                data=json.loads(file.read_text(encoding='utf-8'))
                if data.get('schema')=='koa.diag.validation.hub.v1':
                    self.hub_finish(data,str(file.parent))
                    self.hub_status.config(text='Dernier résultat conservé (pas un scan en direct)',fg=MUTED)
                    return
            except (OSError,ValueError,KeyError,TypeError):pass

    def make_overview(self):
        panel=tk.Frame(self.tab_overview,bg='#fff');panel.pack(fill='both',expand=True,padx=25,pady=19)
        tk.Label(panel,text='ÉTAT DE LA CONTINUITÉ INTER-REPOS',font=('Segoe UI',16,'bold'),
                 bg='#fff',fg=BRAND).pack(anchor='w')
        self.overview_status=self.label(panel,'Aucune campagne chargée',bg='#fff',fg=MUTED,font=('Segoe UI',12,'bold'))
        self.overview_status.pack(anchor='w',pady=(12,4))
        self.overview_e2e=self.label(panel,'E2E GLOBAL : NON CERTIFIÉ',bg='#fff',fg=AMBER,font=('Segoe UI',12,'bold'))
        self.overview_e2e.pack(anchor='w',pady=(1,12))
        self.overview_text=tk.Text(panel,wrap='word',font=('Segoe UI',11),bg='#f3f9f8',fg=INK,
                                   padx=20,pady=18,borderwidth=0,highlightthickness=0)
        self.overview_text.pack(fill='both',expand=True)
        self.overview_text.insert('1.0','Lance une campagne pour obtenir le bilan de couverture, les priorités et la progression des preuves.\n\nUne réponse HTTP 200 ne prouve pas une transaction E2E. Les diagnostics internes restent hors périmètre.')
        self.overview_text.config(state='disabled')

    def make_journeys(self):
        row=tk.Frame(self.tab_journeys,bg='#fff');row.pack(fill='x',padx=16,pady=(12,0))
        self.label(row,'PARCOURS DÉCLARÉS — PREUVE DE CHAQUE FRONTIÈRE',fg=MUTED).pack(side='left')
        self.button(row,'DÉCLARER UN PARCOURS',self.create_journey,bg=BRAND_SOFT,fg=INK).pack(side='right')
        self.journey_tree=self.tree(self.tab_journeys,('Parcours','Chaîne','Sauts corroborés','État'),
                                     (160,560,155,220),['Chaîne'])
        self.journey_tree.bind('<<TreeviewSelect>>',self.on_journey)
        self.journey_rows=[]

    def create_journey(self):
        if self.running:messagebox.showwarning('Campagne','Attends la fin du diagnostic.');return
        name=simpledialog.askstring('Nouveau parcours','Identifiant unique (ex. konnaxion-orgo-retour) :',parent=self)
        if name is None:return
        import re
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{1,79}',name):
            messagebox.showerror('Identifiant','Utilise 2 à 80 caractères alphanumériques, points, tirets ou underscores.');return
        nodes=simpledialog.askstring('Chaîne E2E','Noms EXACTS des dépôts, séparés par des virgules.\nExemple : Konnaxion, Orgo, Konnaxion',parent=self)
        if nodes is None:return
        names=[x.strip() for x in nodes.split(',')]
        if not 2<=len(names)<=30 or any(not x for x in names):
            messagebox.showerror('Chaîne','Indique au moins 2 dépôts (maximum 30).');return
        try:
            path,local,_=self._local_evidence()
            journeys=local['interrepo'].setdefault('journeys',[])
            if not isinstance(journeys,list):raise ValueError('interrepo.journeys doit être une liste')
            if any(isinstance(x,dict) and x.get('id')==name for x in journeys):
                raise ValueError('Cet identifiant de parcours existe déjà')
            request_response=messagebox.askyesno('Type de parcours',
                'Exiger une réponse positive à chaque frontière ?\n\nOUI pour API request/response, NON pour événements pub/sub.',parent=self)
            mode=simpledialog.askstring('Mode E2E','autonome ou integre',initialvalue='autonome',parent=self)
            if mode is None:return
            if mode not in ('autonome','integre'):raise ValueError('Choisir autonome ou integre')
            refs=simpledialog.askstring('Contrats E2E',
                'Contrat exact de chaque saut, séparé par des virgules. Vide si aucun contrat nommé.',parent=self)
            if refs is None:return
            contracts=[part.strip() for part in refs.split(',')] if refs.strip() else ['']*(len(names)-1)
            if len(contracts)!=len(names)-1:raise ValueError('Un emplacement de contrat par saut est requis')
            journeys.append({'id':name,'enabled':True,'required':True,'nodes':names,'require_response':request_response,
                             'mode':mode,'contract_refs':contracts})
            self._save_local_evidence(path,local)
            self.log('Parcours déclaré (NON PROUVÉ) : '+name+' · '+' → '.join(names))
            messagebox.showinfo('Parcours enregistré','La chaîne est déclarée. Elle sera évaluée à la prochaine campagne E2E.\nAucune validation automatique.')
        except (ValueError,OSError,TypeError) as exc:messagebox.showerror('Parcours',str(exc))

    def on_journey(self,_=None):
        selected=self.journey_tree.selection()
        if not selected:return
        row=self.journey_rows[int(selected[0])]
        self.show_detail('Parcours '+row.get('id',''),json.dumps(row,ensure_ascii=False,indent=2))

    def render_journeys(self):
        self.journey_tree.delete(*self.journey_tree.get_children());self.journey_rows=[]
        if not self.snapshot:return
        for item in self.snapshot.get('journeys',[]):
            n=len(self.journey_rows);self.journey_rows.append(item)
            self.journey_tree.insert('','end',iid=str(n),values=(item['id'],
                ' → '.join(item.get('nodes',[])),str(item.get('verified_hops',0))+'/'+str(len(item.get('hops',[]))),(item.get('status','') + ' · ' + item.get('mode','non_renseigne'))))

    def render_overview(self):
        if not self.summary:return
        cover=self.summary.get('coverage') or {}
        inv=cover.get('inventory',{});api=cover.get('api',{});traces=cover.get('traces',{});journeys=cover.get('journeys',{})
        self.overview_status.config(text=f"Campagne {self.summary.get('run_id','?')} · Verdict {self.summary.get('verdict','?')}",fg=code_color(self.summary.get('verdict','WARN')))
        self.overview_e2e.config(text='E2E GLOBAL : NON CERTIFIÉ (preuves passives uniquement)',fg=AMBER)
        review=cover.get('boundary_registry',{})
        align=cover.get('inventory_alignment',{})
        matrix={}
        if self.run_root and (self.run_root/'boundary-qualification.json').is_file():
            try:matrix=read_json(self.run_root/'boundary-qualification.json').get('summary',{})
            except (ValueError,OSError,TypeError):pass
        closure = self.summary.get('cloture')
        full = self.summary.get('validation_integrale')
        lines = []
        if closure:
            modes = closure['mandatory_boundaries_by_mode']
            lines.append('Clôture · ' + closure['status'] + ' · ' + ' · '.join(
                f"{mode} {value['pass']}/{value['total']}" for mode, value in modes.items()))
        if full:
            lines.extend([f"Validation intégrale · {full['required_pass']}/{full['required_total']} contrôles obligatoires PASS",
                          'Détail des deux modes dans exports/validation-integrale.csv', ''])
        lines += [
            'COUVERTURE DE LA COLLECTE',
            f"  Dépôts : {inv.get('present','—')} / {inv.get('declared','—')} · scanners tronqués : {inv.get('truncated','—')}",
            f"  Relations documentées ou observées : {cover.get('relations','—')}",
            f"  Fichiers éligibles : {inv.get('eligible_files','—')} · analysés : {inv.get('scanned_files','—')} · non sélectionnés : {inv.get('unselected_files','—')} · trop volumineux : {inv.get('oversized_files','—')}",
            '', 'REGISTRE DES FRONTIÈRES',
            f"  Présentes au scan : {review.get('observed','—')} · non revues : {review.get('new_or_unreviewed','—')} · reportées : {review.get('deferred','—')}",
            f"  Approuvées : {review.get('approved','—')} · obligatoires : {review.get('required','—')} · optionnelles : {review.get('optional','—')}",
            f"  Non retrouvées cette campagne : {review.get('not_seen','—')} (décisions préservées)",
            '', 'ALIGNEMENT AVEC LA RÉFÉRENCE AUDIT',
            f"  Référence : {align.get('source','—')} · Diag : {align.get('diag_count','—')} · Audit : {align.get('audit_count','—')}",
            f"  Écarts : {align.get('diag_only','—')} côté Diag seulement, {align.get('audit_only','—')} côté Audit seulement",
            '', 'PREUVES DE COMMUNICATION',
            f"  Appels API statiques : {api.get('static_calls','—')} · routes relevées : {api.get('routes_inbound','—')} · frontières déclarées appariées : {api.get('declared_matched','—')} / {api.get('declared','—')}",
            f"  Paires d'exports corrélées : {traces.get('correlated_pairs','—')} · reçus IK : {traces.get('ik_receipts','—')}",
            f"  Obligatoires incluses dans un parcours : {matrix.get('required_in_journey','—')} / {matrix.get('required','—')} · corroborées : {matrix.get('required_proven','—')}",
            f"  Obligatoires non prouvées : {matrix.get('required_unproven','—')} · revues en attente : {matrix.get('review_pending','—')}",
            f"  Parcours explicitement déclarés : {journeys.get('declared','—')} · corroborés : {journeys.get('evidence_complete','—')}",
            f"  Obligatoires corroborées en autonome : {matrix.get('required_autonomous_proven','—')} · en intégré : {matrix.get('required_integrated_proven','—')}",
            f"  Exports Koali lus : {(self.snapshot or {}).get('koali',{}).get('koali_summaries','—')} · indices de dépendance au shell : {len((self.snapshot or {}).get('koali',{}).get('dependency_indicators',[]))}",
            '', 'PROCHAINES ACTIONS',
        ]
        priority=self.run_root/'priorites.txt' if self.run_root else None
        if priority and priority.is_file():
            lines.extend('  • '+s for s in priority.read_text(encoding='utf-8').splitlines() if s.strip())
        else:lines.append('  • Exécuter une campagne complète et charger les preuves disponibles.')
        comparison=self.summary.get('comparison',{})
        if comparison.get('available'):lines+=['',f"COMPARAISON : campagne précédente {comparison.get('previous_run_id','?')} · voir delta.json"]
        lines+=['','IMPORTANT : aucune relation documentaire, statique ou simple réponse de sonde ne certifie un échange métier de bout en bout.']
        self.overview_text.config(state='normal');self.overview_text.delete('1.0','end');self.overview_text.insert('1.0','\n'.join(lines));self.overview_text.config(state='disabled')

    def make_levels(self):
        self.level_tree=self.tree(self.tab_levels,('Niveau','Domaine','Verdict','Obligatoire'),(85,600,130,120),['Domaine'])
        self.level_tree.bind('<<TreeviewSelect>>',self.on_level)

    def make_relations(self):
        area=tk.Frame(self.tab_rel,bg='#fff');area.pack(fill='x',padx=16,pady=(12,0))
        self.label(area,'FILTRER PAR REPO, CONTRAT OU STATUT',fg=MUTED).pack(side='left')
        tk.Entry(area,textvariable=self.filter,font=('Segoe UI',10),width=45).pack(side='left',padx=12)
        self.rel_tree=self.tree(self.tab_rel,('ID','Producteur','Consommateur','Contrat','Qualification'),
                                (60,230,230,360,220),['Contrat'])
        self.rel_tree.bind('<<TreeviewSelect>>',self.on_relation)

    def make_registry(self):
        top=tk.Frame(self.tab_registry,bg='#fff');top.pack(fill='x',padx=13,pady=(11,1))
        self.label(top,'FRONTIÈRES À QUALIFIER  ·  AUCUNE APPROBATION AUTOMATIQUE',
                   fg=BRAND,font=('Segoe UI',10,'bold')).pack(side='left')
        self.registry_label=self.label(self.tab_registry,'Aucun registre local · lance une campagne complète pour découvrir les frontières.',fg=MUTED)
        self.registry_label.pack(anchor='w',padx=15,pady=(3,8))
        actions=tk.Frame(self.tab_registry,bg='#fff');actions.pack(fill='x',padx=13,pady=(0,2))
        self.label(actions,'Recherche',fg=MUTED).pack(side='left')
        tk.Entry(actions,textvariable=self.registry_filter,width=25,font=('Segoe UI',10)).pack(side='left',padx=(9,12))
        self.button(actions,'QUALIFIER LA SÉLECTION',self.edit_registry,bg=BRAND).pack(side='left',padx=(0,8))
        self.button(actions,'RECHARGER',self.render_registry,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=(0,8))
        self.button(actions,'RAPPROCHER LE DERNIER SCAN',self.sync_registry_gui,bg=BRAND_SOFT,fg=INK).pack(side='left')
        self.registry_tree=self.tree(self.tab_registry,
            ('ID','Émetteur','Récepteur','Contrat','Décision','Obligation','Observé'),
            (150,175,175,300,125,115,95),['Contrat'])
        self.registry_tree.bind('<Double-1>',lambda *_:self.edit_registry())
        self.registry_rows={}

    def render_registry(self):
        if not hasattr(self,'registry_tree'):return
        self.registry_tree.delete(*self.registry_tree.get_children());self.registry_rows={}
        try:
            data=registry.read(HERE)
        except (ValueError,OSError,TypeError) as exc:
            self.registry_label.config(text='Registre invalide : '+str(exc),fg=RED)
            return
        summary=registry.metrics(data)
        self.registry_label.config(text=(
            f"{summary['registered']} lignes · {summary['new_or_unreviewed']} non revues · "
            f"{summary['approved']} approuvées ({summary['required']} obligatoires) · "
            f"{summary['deferred']} reportées · {summary['not_seen']} non observées"),fg=MUTED)
        needle=self.registry_filter.get().strip().casefold()
        for row in data['relations']:
            full=' '.join(str(row.get(k,'')) for k in ('source_repo','target_repo','contract','review_status','boundary_key'))
            if needle and needle not in full.casefold():continue
            key=row['boundary_key'];self.registry_rows[key]=row
            obligation=('Obligatoire' if row['required'] is True else
                        'Optionnelle' if row['required'] is False else '—')
            self.registry_tree.insert('','end',iid=key,values=(key,row['source_repo'],row['target_repo'],
                row['contract'],row['review_status'],obligation,'Oui' if row.get('observed') else 'Non'))

    def sync_registry_gui(self):
        if self.running:
            messagebox.showwarning('Registre','Attends la fin de la campagne.');return
        if not self.snapshot:
            messagebox.showwarning('Registre','Charge un rapport de campagne avant de rapprocher les relations.');return
        try:
            data,added=registry.synchronize(HERE,self.snapshot.get('relations',[]))
            self.render_registry()
            self.log(f'Registre rapproché du dernier scan : {len(data["relations"])} relations, {added} nouvelles.')
            messagebox.showinfo('Registre',f'{added} nouvelles frontières ajoutées à qualifier. Aucune décision existante modifiée.')
        except (ValueError,OSError,TypeError) as exc:
            messagebox.showerror('Registre',str(exc))

    def edit_registry(self):
        if self.running:
            messagebox.showwarning('Registre','Les décisions sont verrouillées durant la campagne.');return
        chosen=self.registry_tree.selection()
        if not chosen:return
        item=self.registry_rows.get(chosen[0])
        if not item:return
        win=tk.Toplevel(self);win.title('Qualifier une frontière inter-repos');win.geometry('800x640')
        win.configure(bg='#fff');win.transient(self);win.grab_set()
        body=tk.Frame(win,bg='#fff');body.pack(fill='both',expand=True,padx=22,pady=16)
        self.label(body,'FRONTIÈRE : '+item['source_repo']+' → '+item['target_repo'],font=('Segoe UI',13,'bold'),fg=BRAND).grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,4))
        self.label(body,'Contrat : '+item.get('contract',''),fg=MUTED).grid(row=1,column=0,columnspan=2,sticky='w',pady=(0,16))
        status=tk.StringVar(value=item['review_status']);needed=tk.StringVar(value=('Obligatoire' if item['required'] is True else 'Optionnelle' if item['required'] is False else 'À définir'))
        protocol=tk.StringVar(value=item.get('protocol',''));method=tk.StringVar(value=item.get('method',''))
        route=tk.StringVar(value=item.get('route',''));channel=tk.StringVar(value=item.get('event_channel',''))
        audit=tk.StringVar(value=item.get('audit_repo_identity',''))
        comment=tk.StringVar(value=item.get('comment',''))
        row=2
        for label,var,values in (
            ('Décision humaine',status,sorted(registry.STATES)),
            ('Obligation (si approuvée)',needed,['À définir','Obligatoire','Optionnelle']),
            ('Protocole',protocol,sorted(registry.PROTOCOLS)),
            ('Méthode HTTP',method,sorted(registry.METHODS))):
            self.label(body,label,fg=MUTED).grid(row=row,column=0,sticky='w',pady=7)
            ttk.Combobox(body,textvariable=var,values=values,state='readonly',width=32).grid(row=row,column=1,sticky='ew',pady=7)
            row+=1
        for label,var in (('Route HTTP sans query',route),('Canal EVENT (si applicable)',channel),('Identité canonique Audit',audit),('Note de revue',comment)):
            self.label(body,label,fg=MUTED).grid(row=row,column=0,sticky='w',pady=7)
            tk.Entry(body,textvariable=var,font=('Segoe UI',10),width=40).grid(row=row,column=1,sticky='ew',pady=7)
            row+=1
        body.columnconfigure(1,weight=1)
        self.label(body,'Une approbation confirme le périmètre, PAS la communication runtime ni E2E.',fg=AMBER).grid(row=row,column=0,columnspan=2,sticky='w',pady=(12,5))
        row+=1
        buttons=tk.Frame(body,bg='#fff');buttons.grid(row=row,column=0,columnspan=2,sticky='e',pady=(16,0))
        def save():
            try:
                obligation={'Obligatoire':True,'Optionnelle':False,'À définir':None}[needed.get()]
                registry.decide(HERE,item['boundary_key'],status=status.get(),required=obligation,
                    protocol=protocol.get(),method=method.get(),route=route.get(),
                    event_channel=channel.get(),audit_repo_identity=audit.get(),comment=comment.get())
                self.render_registry();self.log('Frontière qualifiée : '+item['boundary_key']+' · '+status.get())
                win.destroy()
            except (ValueError,OSError,TypeError) as exc:
                messagebox.showerror('Revue invalide',str(exc),parent=win)
        self.button(buttons,'ENREGISTRER LA DÉCISION',save).pack(side='right')
        self.button(buttons,'ANNULER',win.destroy,bg=BRAND_SOFT,fg=INK).pack(side='right',padx=8)

    def make_boundary_evidence(self):
        row=tk.Frame(self.tab_boundary_evidence,bg='#fff');row.pack(fill='x',padx=16,pady=(12,0))
        self.matrix_status=self.label(row,'Lancer une campagne pour qualifier les preuves par frontière.',fg=MUTED)
        self.matrix_status.pack(anchor='w')
        self.boundary_tree=self.tree(self.tab_boundary_evidence,
            ('Émetteur','Récepteur','Décision','Obligation','Contrat','Paires','E2E','Verdict','État'),
            (130,130,95,80,145,55,55,70,240),['État'])
        self.boundary_tree.bind('<<TreeviewSelect>>',self.on_boundary_evidence)

    def render_boundary_evidence(self):
        self.boundary_tree.delete(*self.boundary_tree.get_children());self.boundary_proof_rows={}
        if not self.run_root:return
        source=self.run_root/'boundary-qualification.json'
        if not source.is_file():
            self.matrix_status.config(text='Aucune matrice de preuves dans cette campagne.');return
        try:
            data=read_json(source)
            summary=data['summary'];rows=data['rows']
        except (OSError,KeyError,TypeError,ValueError) as exc:
            self.matrix_status.config(text='Matrice invalide : '+str(exc)[:130]);return
        self.matrix_status.config(text=(f"{summary['registered']} frontières · {summary['required']} obligatoires · "
            f"{summary.get('required_in_journey',0)} dans un parcours déclaré · "
            f"{summary['required_unproven']} obligatoires sans preuve · "
            f"{summary['review_pending']} à revoir"))
        for item in rows:
            ident=item['boundary_key'];self.boundary_proof_rows[ident]=item
            self.boundary_tree.insert('', 'end',iid=ident,values=(
                item['source_repo'],item['target_repo'],item['review_status'],
                'Oui' if item['required'] is True else ('Non' if item['required'] is False else '—'),
                item.get('contract_status','—'),item['passive_pairs'],item['matching_journeys'],
                item.get('verdict','—'),item['status']))

    def on_boundary_evidence(self,_=None):
        selected=self.boundary_tree.selection()
        if selected and selected[0] in self.boundary_proof_rows:
            row=self.boundary_proof_rows[selected[0]]
            self.show_detail('Preuves : '+row['source_repo']+' → '+row['target_repo'],
                json.dumps(row,ensure_ascii=False,indent=2))

    def make_imports(self):
        top=tk.Frame(self.tab_imports,bg='#fff');top.pack(fill='x',padx=15,pady=(11,3))
        self.import_status=self.label(top,'Exports passifs : métadonnées uniquement, aucun test applicatif lancé.',fg=MUTED)
        self.import_status.pack(anchor='w')
        row=tk.Frame(self.tab_imports,bg='#fff');row.pack(fill='x',padx=15,pady=(0,3))
        self.button(row,'AJOUTER EXPORT JSON / JSONL',self.add_evidence_file).pack(side='left',padx=(0,8))
        self.button(row,'RETIRER LA SÉLECTION',self.remove_evidence_file,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=(0,8))
        self.button(row,'VÉRIFIER LES EXPORTS',self.verify_evidence_files,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=(0,8))
        self.button(row,'RECHARGER',self.render_evidence_imports,bg=BRAND_SOFT,fg=INK).pack(side='left')
        self.import_tree=self.tree(self.tab_imports,('Chemin relatif C:\\mycode','Propriétaire déclaré','Format','Mode'),
            (490,200,160,150),['Chemin relatif C:\\mycode'])

    def _local_evidence(self):
        path=HERE/'koa-ecosystem-diag.config.local.json'
        if path.exists():
            local=read_json(path)
            if not isinstance(local,dict):raise ValueError('Configuration locale doit être un objet JSON')
        else:local={}
        interrepo=local.setdefault('interrepo',{})
        if not isinstance(interrepo,dict):raise ValueError('interrepo doit être un objet JSON')
        sources=interrepo.setdefault('exchange_trace_files',[])
        if not isinstance(sources,list):raise ValueError('exchange_trace_files doit être une liste')
        return path,local,sources

    def _save_local_evidence(self,path,local):
        # Update only the selected local setting; do not replace any other options.
        temp=path.with_name(path.name+'.tmp')
        temp.write_text(json.dumps(local,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        temp.replace(path)

    def render_evidence_imports(self):
        if not hasattr(self,'import_tree'):return
        self.import_tree.delete(*self.import_tree.get_children())
        try:
            _,_,sources=self._local_evidence()
        except (ValueError,OSError,TypeError) as exc:
            self.import_status.config(text='Configuration locale invalide : '+str(exc)[:110]);return
        for i,source in enumerate(sources):
            descriptor=source if isinstance(source,dict) else {'path':source}
            self.import_tree.insert('','end',iid=str(i),values=(
                descriptor.get('path',''),descriptor.get('owner_repo','Non attribué'),
                descriptor.get('format','exchange'),descriptor.get('mode','non_renseigne')))
        self.import_status.config(text=f'{len(sources)} export(s) configuré(s) · les fichiers originaux ne sont jamais modifiés')

    def add_evidence_file(self):
        if self.running:messagebox.showwarning('Diagnostic','Attends la fin de la campagne.');return
        root=Path(self.rootvar.get()).expanduser()
        if not root.is_dir():messagebox.showerror('Dossier','Sélectionne une racine de dépôts accessible.');return
        selected=filedialog.askopenfilename(title='Export passif depuis un diagnostic dédié',
            initialdir=str(root),filetypes=[('Preuves JSON','*.json *.jsonl *.ndjson'),('Tous fichiers','*.*')])
        if not selected:return
        try:
            rel=Path(selected).resolve().relative_to(root.resolve()).as_posix()
            if not rel.endswith(('.json','.jsonl','.ndjson')):raise ValueError('Fichier JSON/JSONL attendu')
        except ValueError:
            messagebox.showerror('Chemin','L’export doit être situé sous la racine des dépôts, sans lien hors racine.');return
        owner=simpledialog.askstring('Provenance des preuves',
            'Nom exact du dépôt qui a produit CE fichier (ex. Konnaxion).\n'
            'Si vide : les preuves seront non attestées.',parent=self)
        if owner is None:return
        mode=simpledialog.askstring('Mode de collecte','autonome, integre ou non_renseigne',
                                    initialvalue='non_renseigne',parent=self)
        if mode is None:return
        spec={'path':rel,'owner_repo':owner.strip(),'mode':mode}
        observed,diagnostics=load_evidence(root,[spec])
        if diagnostics and diagnostics[0].get('status')=='ECART':
            messagebox.showerror('Export invalide',diagnostics[0].get('detail','Erreur inconnue'));return
        if observed and messagebox.askyesno('Empreinte de référence',
                'As-tu vérifié l’origine et l’intégrité du fichier auprès du producteur ?\n'
                'Oui : conserver le SHA-256 de ces octets pour les campagnes suivantes.',parent=self):
            spec['sha256']=diagnostics[0]['sha256']
        if not observed:
            if not messagebox.askyesno('Aucun enregistrement reconnu',
                'Aucun enregistrement canonique identifié. Ajouter pour configurer plus tard un field_map ?'):return
        try:
            path,local,sources=self._local_evidence()
            if any((row.get('path') if isinstance(row,dict) else row)==rel for row in sources):
                messagebox.showinfo('Déjà configuré',rel);return
            sources.append(spec);self._save_local_evidence(path,local)
            self.render_evidence_imports()
            self.log(f'Export configuré (non exécuté) : {rel} · {len(observed)} enregistrements reconnus')
        except (ValueError,OSError,TypeError) as exc:messagebox.showerror('Export',str(exc))

    def remove_evidence_file(self):
        if self.running:return
        chosen=self.import_tree.selection()
        if not chosen:return
        idx=int(chosen[0])
        try:
            path,local,sources=self._local_evidence()
            if idx>=len(sources):return
            removed=sources.pop(idx)
            self._save_local_evidence(path,local);self.render_evidence_imports()
            self.log('Source désinscrite, fichier original conservé : '+str(removed)[:110])
        except (ValueError,OSError,TypeError) as exc:messagebox.showerror('Export',str(exc))

    def verify_evidence_files(self):
        if self.running:return
        try:
            root=Path(self.rootvar.get()).resolve()
            _,_,sources=self._local_evidence()
            records,findings=load_evidence(root,sources)
            failures=[r for r in findings if r.get('status')=='ECART']
            self.import_status.config(text=f'{len(records)} enregistrements reconnus · {len(failures)} erreur(s) · aucune opération métier')
            for i,row in enumerate(findings):
                if self.import_tree.exists(str(i)):
                    vals=list(self.import_tree.item(str(i),'values'))
                    vals[2]='ERREUR : '+str(row.get('detail',''))[:70] if row.get('status')=='ECART' else str(row.get('records',0))+' enregistrements lus'
                    self.import_tree.item(str(i),values=vals)
        except (ValueError,OSError,TypeError) as exc:messagebox.showerror('Preuves',str(exc))

    def make_evidence(self):
        top=tk.Frame(self.tab_evidence,bg='#fff');top.pack(fill='x',padx=15,pady=(11,0))
        self.label(top,'NIVEAU',fg=MUTED).pack(side='left')
        self.evidence_level=tk.StringVar(value='Tous')
        chooser=ttk.Combobox(top,textvariable=self.evidence_level,state='readonly',width=22,
             values=['Tous']+[x['id'] for x in self.manifest['levels']])
        chooser.pack(side='left',padx=(8,0));chooser.bind('<<ComboboxSelected>>',lambda *_:self.render_findings())
        self.findings_tree=self.tree(self.tab_evidence,('Niveau','Verdict','Identifiant','Description'),
                                     (85,105,330,710),['Description'])
        self.findings_tree.bind('<<TreeviewSelect>>',self.on_finding)

    def make_history(self):
        top=tk.Frame(self.tab_history,bg='#fff');top.pack(fill='x',padx=17,pady=15)
        self.label(top,'CAMPAGNES CONSERVÉES',fg=MUTED).pack(side='left')
        self.history_combo=ttk.Combobox(top,textvariable=self.historyvar,state='readonly',width=53,values=[])
        self.history_combo.pack(side='left',padx=12)
        self.button(top,'CHARGER',self.load_selected,bg=BRAND).pack(side='left')
        self.history_tree=self.tree(self.tab_history,('Date UTC','Run ID','Campagne','Verdict'),
                                    (170,250,210,150),['Run ID'])
        self.history_tree.bind('<Double-1>',lambda *_:self.load_history_row())

    def make_ports(self):
        bar=tk.Frame(self.tab_ports,bg='#fff')
        bar.pack(fill='x',padx=16,pady=(14,3))
        self.ports_button=self.button(bar,'TESTER TOUS LES PORTS C0',self.start_ports,bg=BRAND)
        self.ports_button.pack(side='left')
        self.button(bar,'RECHARGER LE REGISTRE',self.refresh_ports_catalog,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=(9,0))
        self.button(bar,'OUVRIR LE DERNIER RAPPORT',self.open_ports_report,bg=BRAND_SOFT,fg=INK).pack(side='left',padx=(9,0))
        reboot_bar=tk.Frame(self.tab_ports,bg='#fff')
        reboot_bar.pack(fill='x',padx=16,pady=(5,5))
        self.label(reboot_bar,'Redémarrage C0 :',bg='#fff',fg=MUTED).pack(side='left',padx=(0,6))
        self.reboot_scope_combo=ttk.Combobox(reboot_bar,textvariable=self.reboot_scope,
            values=('Essentiels','Tous les groupes'),state='readonly',width=19)
        self.reboot_scope_combo.pack(side='left')
        self.reboot_action_combo=ttk.Combobox(reboot_bar,textvariable=self.reboot_action,
            values=('Démarrer','Redémarrer','Arrêter supervisés'),state='readonly',width=18)
        self.reboot_action_combo.pack(side='left',padx=(9,0))
        self.reboot_plan_button=self.button(reboot_bar,'VOIR LE PLAN',self.show_reboot_plan,bg=BRAND_SOFT,fg=INK)
        self.reboot_plan_button.pack(side='left',padx=(10,0))
        self.reboot_button=self.button(reboot_bar,'EXÉCUTER (CONFIRMATION)',self.show_reboot_plan,bg='#9a6a23')
        self.reboot_button.pack(side='left',padx=(9,0))
        self.ports_status=self.label(self.tab_ports,'Le registre C0 sera lu depuis C:\\mycode.',bg='#fff',fg=MUTED)
        self.ports_status.pack(anchor='w',padx=18,pady=5)
        self.ports_tree=self.tree(self.tab_ports,
            ('Port','Service','Propriétaire','TCP','HTTP','Verdict','Précision'),
            (90,260,130,75,80,205,475),['Précision'])
        self.ports_tree.tag_configure('C0_GOOD',foreground=GREEN)
        self.ports_tree.tag_configure('C0_BAD',foreground=RED)
        self.ports_tree.tag_configure('C0_WARN',foreground=AMBER)
        self.ports_tree.tag_configure('C0_IDLE',foreground=MUTED)
        self.ports_tree.bind('<Double-1>',self.show_port_detail)
        note=self.label(self.tab_ports,
            'TESTER : lecture seule. REDÉMARRER : action locale explicite avec aperçu et confirmation.\n'
            'Aucun port de secours; aucun PID inconnu arrêté; les lanceurs propriétaires restent obligatoires pour certains groupes.',
            bg='#fff',fg=MUTED,justify='left')
        note.pack(anchor='w',padx=18,pady=(0,10))
        self.ports_rows={}

    def refresh_ports_catalog(self):
        try:
            path, registry_doc=port_diagnostics.read_registry(Path(self.rootvar.get()))
        except (OSError,ValueError,TypeError,json.JSONDecodeError) as exc:
            if hasattr(self,'ports_status'):
                self.ports_status.config(text='Registre C0 indisponible : '+str(exc),fg=RED)
                self.ports_tree.delete(*self.ports_tree.get_children())
            return
        self.ports_tree.delete(*self.ports_tree.get_children())
        self.ports_rows={}
        for entry in sorted(registry_doc['services'],key=lambda r:r['port']):
            self.ports_tree.insert('','end',iid=entry['id'],
                values=(entry['port'],entry['id'],entry['owner'],'—','—','NON TESTÉ',entry.get('purpose','')),
                tags=('C0_IDLE',))
        self.ports_status.config(text=f"{len(registry_doc['services'])} ports attribués · Source : {path} · Tests non exécutés",
                                 fg=INK)

    def start_ports(self):
        if alignment_activity(self):
            messagebox.showwarning('Opération en cours','Une opération d’alignement ou de contrats est déjà en cours.');return
        if self.workspace.running:
            messagebox.showwarning('Validation','Une campagne est en cours.')
            return
        if self.ports_running:return
        if self.hub_running:
            messagebox.showwarning('Ports C0','Validation totale en cours.');return
        if self.reboot_running:
            messagebox.showwarning('Ports C0','Le redémarrage C0 est en cours.');return
        if self.running:
            messagebox.showwarning('Ports C0','La campagne principale est en cours.');return
        self.ports_running=True
        self.ports_button.config(state='disabled',text='SONDES EN COURS…')
        self.ports_status.config(text='Sondes locales en cours (aucun service n’est démarré ni arrêté)…',fg=BRAND)
        root=Path(self.rootvar.get())
        def worker():
            try:
                result=port_diagnostics.check_all(root)
                output=HERE/'reports'/'Diagnostic-kOA-Digital-Ecosystem'/'ports-c0'
                folder=port_diagnostics.write_reports(result,output)
                self.q.put(('ports_done',(result,str(folder))))
            except Exception as exc:
                self.q.put(('ports_error',type(exc).__name__+': '+str(exc)))
        threading.Thread(target=worker,daemon=True,name='koa-diag-ports-c0').start()

    def reboot_args(self,action):
        root=Path(self.rootvar.get()).expanduser()
        # The registry is required even for a preview. Never infer or scan a free port.
        port_diagnostics.read_registry(root)
        cmd=[python_console(),'-m','koa_ecosystem_diag.c0_reboot',action,
             '--root',str(root)]
        if self.reboot_scope.get()=='Tous les groupes':cmd.append('--all')
        return cmd

    def show_reboot_plan(self):
        if self.running or self.ports_running or self.reboot_running or self.hub_running:
            messagebox.showwarning('Redémarrage C0','Une autre opération est en cours.');return
        try:
            cmd=self.reboot_args('plan')
            completed=subprocess.run(cmd,cwd=str(HERE),capture_output=True,
                text=True,encoding='utf-8',errors='replace',timeout=15,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if completed.returncode:
                raise RuntimeError((completed.stderr or completed.stdout).strip() or 'Plan indisponible')
        except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as exc:
            messagebox.showerror('Plan C0 impossible',str(exc));return
        dialog=tk.Toplevel(self)
        dialog.title('Plan de redémarrage C0 — vérification avant action')
        dialog.geometry('940x620');dialog.minsize(700,420);dialog.transient(self)
        body=tk.Frame(dialog,bg='#fff');body.pack(fill='both',expand=True,padx=18,pady=14)
        self.label(body,'Opération locale avec effets réels',bg='#fff',fg=AMBER,
            font=('Segoe UI',13,'bold')).pack(anchor='w')
        action=self.reboot_action.get()
        self.label(body,'Action choisie : '+action+' · Périmètre : '+self.reboot_scope.get()+'. '
            'Seuls les services admissibles sont concernés. Les PID inconnus ne sont jamais arrêtés. '
            'Pour Orgo, Docker Compose peut démarrer ou redémarrer des conteneurs, mais ne supprime aucun volume.',
            bg='#fff',fg=INK,wraplength=860,justify='left').pack(anchor='w',pady=(7,10))
        text=tk.Text(body,wrap='word',font=('Consolas',10),bg='#eef5f4',fg=INK,
                     height=17,relief='flat')
        text.pack(fill='both',expand=True)
        text.insert('1.0',completed.stdout)
        text.configure(state='disabled')
        ack=tk.BooleanVar(value=False)
        box=tk.Checkbutton(body,text='Je confirme le redémarrage de ces services locaux et leurs effets possibles.',
            variable=ack,bg='#fff',fg=INK,selectcolor='#fff')
        box.pack(anchor='w',pady=(12,4))
        buttons=tk.Frame(body,bg='#fff');buttons.pack(fill='x',pady=(6,0))
        self.button(buttons,'ANNULER',dialog.destroy,bg=BRAND_SOFT,fg=INK).pack(side='right')
        def confirm():
            if not ack.get():
                messagebox.showwarning('Confirmation requise','Cocher la confirmation explicite avant exécution.',parent=dialog)
                return
            dialog.destroy()
            self.start_reboot()
        self.button(buttons,'CONFIRMER : '+action.upper(),confirm,bg='#9a6a23').pack(side='right',padx=(0,9))
        dialog.grab_set();dialog.focus_set()

    def start_reboot(self):
        if alignment_activity(self):
            messagebox.showwarning('Opération en cours','Une opération d’alignement ou de contrats est déjà en cours.');return
        if self.workspace.running:
            messagebox.showwarning('Validation','Une campagne est en cours.')
            return
        if self.running or self.ports_running or self.reboot_running:return
        if os.name!='nt':
            messagebox.showerror('Redémarrage C0','Le redémarrage est réservé à Windows.');return
        actions={'Démarrer':'start','Redémarrer':'restart','Arrêter supervisés':'stop'}
        try:cmd=self.reboot_args(actions[self.reboot_action.get()])
        except (OSError,ValueError,RuntimeError) as exc:
            messagebox.showerror('Redémarrage C0',str(exc));return
        self.reboot_running=True
        for b in (self.reboot_plan_button,self.reboot_button,self.ports_button):b.config(state='disabled')
        self.reboot_scope_combo.config(state='disabled')
        self.reboot_action_combo.config(state='disabled')
        self.ports_status.config(text='Redémarrage et attente de disponibilité TCP en cours : voir Journal…',fg=AMBER)
        self.log('C0 : opération '+self.reboot_action.get()+' déclenchée après confirmation explicite.')
        self.open_advanced(self.tab_ports)
        def worker():
            output=HERE/'reports'/'Diagnostic-kOA-Digital-Ecosystem'/'reboot-c0'
            folder=output/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
            folder.mkdir(parents=True,exist_ok=True)
            logfile=folder/'reboot-c0.txt'
            code=99
            try:
                with logfile.open('w',encoding='utf-8') as report:
                    proc=subprocess.Popen(cmd,cwd=str(HERE),stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',
                        bufsize=1,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    with proc.stdout as stream:
                        for line in stream:
                            report.write(line);report.flush()
                            self.q.put(('reboot_line',line.rstrip()))
                    code=proc.wait()
            except Exception as exc:
                self.q.put(('reboot_line','ERREUR : '+type(exc).__name__+': '+str(exc)))
            self.q.put(('reboot_done',(code,str(folder))))
        threading.Thread(target=worker,daemon=True,name='koa-diag-reboot-c0').start()

    def finish_reboot(self,code,folder):
        self.reboot_running=False
        for b in (self.reboot_plan_button,self.reboot_button,self.ports_button):b.config(state='normal')
        self.reboot_scope_combo.config(state='readonly')
        self.reboot_action_combo.config(state='readonly')
        self.log('C0 : opération terminée code='+str(code)+' ; journal='+folder)
        self.ports_status.config(text=('Opération terminée' if code==0 else
            'Opération partielle/en erreur')+' · audit des ports après attente de disponibilité…',
            fg=INK if code==0 else AMBER)
        self.start_ports()

    def close_checked(self):
        if self.contracts_page.busy or self.alignment_page.operations.busy or self.alignment_page.operations.sync_panel.busy:
            messagebox.showwarning('Opération en cours','Attends la fin de la lecture, du transfert ou des tests ciblés avant de fermer.');return
        if self.alignment_page.busy:
            self.alignment_page.cancel.set()
            messagebox.showwarning('Observation en cours','Annulation demandée. Ferme kOADiag après la fin de l’observation.');return
        if self.workspace.running or self.hub_running:
            messagebox.showwarning('Validation en cours','Utilise Arrêter la validation, puis ferme kOADiag.');return
        if self.reboot_running:
            messagebox.showwarning('Redémarrage en cours',
                'L’opération est toujours en cours. Ne ferme pas kOADiag avant le bilan.');return
        self.destroy()

    def finish_ports(self,result,folder):
        self.ports_running=False
        self.ports_button.config(state='normal',text='TESTER TOUS LES PORTS C0')
        self.ports_last_folder=Path(folder)
        self.ports_tree.delete(*self.ports_tree.get_children())
        self.ports_rows={r['id']:r for r in result['services']}
        for row in result['services']:
            status=row['status']
            tag=('C0_BAD' if status in ('WRONG_SERVICE','SCAN_ERROR')
                 else 'C0_GOOD' if status == 'IDENTITY_CONFIRMED' else 'C0_WARN')
            self.ports_tree.insert('','end',iid=row['id'],
                values=(row['port'],row['id'],row['owner'],
                        'OUI' if row['tcp'] else 'NON',
                        row['http_code'] if row['http_code'] is not None else '—',
                        status,row['detail']),tags=(tag,))
        stats=result['summary']
        self.ports_status.config(text=(f"{result['expected']} ports vérifiés · "
            f"{stats.get('STOPPED',0)} arrêtés · {stats.get('WRONG_SERVICE',0)} mauvais services · "
            f"{stats.get('FAMILY_MATCH',0)} familles reconnues · "
            f"{stats.get('IDENTITY_CONFIRMED',0)} identités confirmées · "
            f"{sum(stats.get(k,0) for k in ('HTTP_UNVERIFIED','TCP_OPEN_UNVERIFIED'))} non identifiés"),
            fg=RED if stats.get('WRONG_SERVICE',0) else INK)
        self.log('Ports C0 : '+str(self.ports_last_folder))
        self.open_advanced(self.tab_ports)

    def show_port_detail(self,event=None):
        picked=self.ports_tree.selection()
        if picked and picked[0] in self.ports_rows:
            self.show_detail('Port C0 '+picked[0],
                json.dumps(self.ports_rows[picked[0]],ensure_ascii=False,indent=2))

    def open_ports_report(self):
        if not self.ports_last_folder or not self.ports_last_folder.is_dir():
            messagebox.showinfo('Ports C0','Exécuter d’abord TESTER TOUS LES PORTS C0.');return
        folder=str(self.ports_last_folder)
        try:
            if os.name=='nt':os.startfile(folder)
            elif sys.platform=='darwin':subprocess.Popen(['open',folder])
            else:subprocess.Popen(['xdg-open',folder])
        except OSError as exc:messagebox.showerror('Rapport ports C0',str(exc))

    def make_console(self):
        container=tk.Frame(self.tab_console,bg='#fff');container.pack(fill='both',expand=True,padx=13,pady=13)
        self.console=tk.Text(container,wrap='word',font=('Consolas',10),fg=INK,bg='#f7fbff',relief='flat')
        s=ttk.Scrollbar(container,command=self.console.yview)
        self.console.config(yscrollcommand=s.set)
        self.console.pack(side='left',fill='both',expand=True);s.pack(side='right',fill='y')
        self.log(f'Diagnostic du kOA Digital Ecosystem v{VERSION} prêt.\n')

    def log(self,text):
        self.console.insert('end',text if text.endswith('\n') else text+'\n')
        self.console.see('end')

    def choose_root(self):
        value=filedialog.askdirectory(title='Choisir la racine des dépôts kOA',initialdir=self.rootvar.get() if Path(self.rootvar.get()).exists() else str(Path.home()))
        if value:self.rootvar.set(value)

    def update_remote(self):
        if self.remote.get() and not self.network.get():self.network.set(True)
        if not self.remote.get():self.ack_remote.set(False)

    def choose_audit(self):
        folder=filedialog.askdirectory(title='GitHub Audit repository')
        if folder:self.audit_dir.set(folder)

    def start(self):
        if alignment_activity(self):
            messagebox.showwarning('Opération en cours','Une opération d’alignement ou de contrats est déjà en cours.');return
        if self.workspace.running:
            messagebox.showwarning('Validation','Une campagne est en cours.')
            return
        if self.running:return
        if self.hub_running:
            messagebox.showwarning('Campagne','Validation totale en cours.');return
        if self.reboot_running:
            messagebox.showwarning('Campagne','Le redémarrage C0 est en cours.');return
        root=Path(self.rootvar.get()).expanduser()
        if not root.is_dir():messagebox.showerror('Racine introuvable','Sélectionne un dossier C:\\mycode existant.');return
        if self.remote.get() and not self.ack_remote.get():
            messagebox.showwarning('Confirmation requise',
                'Les GET/HEAD distants nécessitent une autorisation explicite.');return
        try:
            cfg=load_config(HERE,str(root))
        except Exception as exc:messagebox.showerror('Configuration invalide',str(exc));return
        self.running=True;self.summary=None;self.snapshot=None;self.results={};self.run_root=None
        self.runbtn.config(state='disabled',text='DIAGNOSTIC EN COURS…')
        self.progress['maximum']=len({*self.selected_ids()});self.progress['value']=0
        self.progress_text.config(text='Démarrage…')
        self.verdict.config(text='ANALYSE EN COURS',fg=BRAND_ACCENT)
        for iid in self.level_tree.get_children():
            v=list(self.level_tree.item(iid,'values'));v[2]='À exécuter';self.level_tree.item(iid,values=v,tags=())
        self.log('\n--- Nouvelle campagne : '+self.campaignvar.get()+' ---')
        cmd=[python_console(),str(HERE/'Diagnostic-kOA-Digital-Ecosystem-CLI.py'),'run',
             self.campaignvar.get(),'--root',str(root)]
        if self.audit_enabled.get():
            cmd.append('--audit')
            if self.audit_dir.get().strip():cmd+=['--audit-root',self.audit_dir.get().strip()]
        if self.network.get():cmd.append('--network')
        if self.remote.get():cmd+=['--remote','--ack-remote']
        def task():
            try:
                self.process=subprocess.Popen(cmd,cwd=str(HERE),shell=False,
                    stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                    text=True,encoding='utf-8',errors='replace',bufsize=1,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0) if os.name=='nt' else 0)
                with self.process.stdout as stream:
                    for line in stream:self.q.put(('line',line.rstrip()))
                self.q.put(('done',self.process.wait()))
            except Exception as exc:self.q.put(('error',str(exc)))
            finally:self.process=None
        threading.Thread(target=task,daemon=True,name='koa-ecosystem-diagnostic-ui').start()

    def selected_ids(self):
        choices=self.campaigns[self.campaignvar.get()]['levels']
        metas={x['id']:x for x in self.manifest['levels']};chosen=set(choices)
        while True:
            nxt=chosen | {d for x in chosen for d in metas[x]['depends_on']}
            if nxt==chosen:return chosen
            chosen=nxt

    def drain(self):
        try:
            while True:
                kind,value=self.q.get_nowait()
                if kind=='campaign_event':
                    self.workspace.event(*value)
                elif kind=='campaign_done':
                    self.workspace.finished(*value)
                elif kind=='campaign_error':
                    self.workspace.finished(error=value)
                elif kind=='ik_preflight_done':
                    self.ik_busy=False
                    self.ik_preflight_btn.config(state='normal');self.ik_run_btn.config(state='normal')
                    self.ik_last_preflight=value
                    lines=[f"PRÉCONTRÔLE : {value['result']}",f"World : {value['world_key']}", '']
                    lines.extend(f"{x['status']}: {x['id']} — {x['detail']}" for x in value['checks'])
                    lines += ['', value['explanation']]
                    self.hub_set_text(self.ik_text,'\n'.join(lines))
                elif kind=='ik_run_done':
                    self.ik_busy=False
                    self.ik_preflight_btn.config(state='normal');self.ik_run_btn.config(state='normal')
                    self.hub_set_text(self.ik_text,json.dumps(value,ensure_ascii=False,indent=2))
                    self.log('IK E2E : '+value['verdict']+' (rapport sans secrets)')
                elif kind=='ik_progress':
                    self.log('IK E2E : '+value)
                elif kind=='ik_error':
                    self.ik_busy=False
                    self.ik_preflight_btn.config(state='normal');self.ik_run_btn.config(state='normal')
                    self.hub_set_text(self.ik_text,'E2E bloqué : '+value)
                    self.log('IK E2E bloqué : '+value)
                elif kind=='hub_progress':
                    self.hub_event(value)
                elif kind=='hub_done':
                    self.hub_finish(*value)
                elif kind=='hub_cancelled':
                    self.hub_end()
                    self.hub_status.config(text='Validation arrêtée · dernier rapport conservé',fg=AMBER)
                    self.log('VALIDATION : arrêt demandé par l’utilisateur')
                elif kind=='hub_error':
                    self.hub_end()
                    self.hub_status.config(text='Erreur de validation : '+value,fg=RED)
                    self.log('VALIDATION ERREUR : '+value)
                elif kind=='line':
                    if value.startswith('RUN_ROOT='):self.run_root=Path(value[9:]);self.log('Sortie : '+str(self.run_root))
                    elif value.startswith('LEVEL='):
                        parts=value[6:].split('|',2)
                        if len(parts)==3:
                            lid,status,name=parts
                            if self.level_tree.exists(lid):
                                v=list(self.level_tree.item(lid,'values'));v[2]=status
                                self.level_tree.item(lid,values=v,tags=(status,))
                            self.progress['value']=min(float(self.progress['maximum']),self.progress['value']+1)
                            self.progress_text.config(text=f'{int(self.progress["value"])} / {int(self.progress["maximum"])} niveaux')
                            self.stats['levels'].config(text=f'{int(self.progress["value"])} / {int(self.progress["maximum"])}')
                            self.log(f'{lid} {status:<12} {name}')
                    elif value.startswith('VERDICT='):
                        status=value[8:];self.verdict.config(text=status,fg=code_color(status))
                    elif value.startswith('SUMMARY='):pass
                    else:self.log(value)
                elif kind=='reboot_line':
                    self.log('C0 REBOOT : '+value)
                elif kind=='reboot_done':
                    code,folder=value
                    self.finish_reboot(code,folder)
                elif kind=='ports_done':
                    result,folder=value
                    self.finish_ports(result,folder)
                elif kind=='ports_error':
                    self.ports_running=False
                    self.ports_button.config(state='normal',text='TESTER TOUS LES PORTS C0')
                    self.ports_status.config(text='Sondes indisponibles : '+value,fg=RED)
                    self.log('ERREUR PORTS C0 : '+value)
                elif kind=='done':
                    self.running=False;self.runbtn.config(state='normal',text='LANCER LA CAMPAGNE')
                    if self.run_root and (self.run_root/'summary.json').is_file():
                        self.load_run(self.run_root)
                    else:
                        self.verdict.config(text='ERREUR EXÉCUTION',fg=RED)
                        messagebox.showerror('Diagnostic non terminé','Aucun rapport de campagne généré. Voir le journal.')
                    self.refresh_history()
                elif kind=='error':
                    self.running=False;self.runbtn.config(state='normal',text='LANCER LA CAMPAGNE')
                    self.verdict.config(text='ERREUR',fg=RED);self.log('ERREUR : '+value)
                    messagebox.showerror('Diagnostic',value)
        except queue.Empty:pass
        self.hub_tick()
        owned_after(self, 130, self.drain)

    def load_run(self,path):
        path=Path(path);self.run_root=path
        try:self.summary=read_json(path/'summary.json')
        except Exception as exc:messagebox.showerror('Rapport invalide',str(exc));return
        self.results={}
        for level in self.summary.get('levels',[]):
            p=path/level['result']
            if p.is_file():self.results[level['id']]=read_json(p)
        scan=path/'levels'/'N01'/'snapshot.json'
        self.snapshot=read_json(scan) if scan.is_file() else None
        s=self.summary;self.verdict.config(text=s['verdict'],fg=code_color(s['verdict']))
        self.stats['levels'].config(text=str(len(s['levels']))+' / '+str(len(s['levels'])))
        if self.snapshot:
            data=self.snapshot['summary'];self.stats['repos'].config(text=f"{data['present_repos']} / {data['inventory_repos']}")
            self.stats['relations'].config(text=str(data['relations']))
            self.stats['proven'].config(text=str(data['exchanges_correlated']+data['ik_receipts_success']))
            self.stats['journeys'].config(text=f"{data.get('journeys_evidence_complete',0)} / {data.get('journeys_configured',0)}")
        else:
            for key in ('repos','relations','proven','journeys'):self.stats[key].config(text='—')
        for iid in self.level_tree.get_children():
            v=list(self.level_tree.item(iid,'values'))
            item=self.results.get(iid);status=item['verdict'] if item else 'Non exécuté'
            v[2]=status;self.level_tree.item(iid,values=v,tags=(status,))
        self.progress['maximum']=len(s['levels']);self.progress['value']=len(s['levels'])
        self.progress_text.config(text='Rapport '+s['run_id'])
        self.render_relations();self.render_registry();self.render_findings();self.render_journeys();self.render_overview();self.render_boundary_evidence();self.render_evidence_imports()
        self.log('Campagne '+s['run_id']+' : '+s['verdict'])

    def render_relations(self):
        if not hasattr(self,'rel_tree'):return
        self.rel_tree.delete(*self.rel_tree.get_children())
        self.relation_rows=[]
        if not self.snapshot:return
        needle=self.filter.get().casefold().strip()
        for r in self.snapshot['relations']:
            text=' '.join(str(r.get(k,'')) for k in ('source','target','contract','qualification','maturity'))
            if needle and needle not in text.casefold():continue
            idx=len(self.relation_rows);self.relation_rows.append(r)
            self.rel_tree.insert('','end',iid=str(idx),values=(r['id'],r['source'],r['target'],r['contract'],r['qualification']))

    def render_findings(self):
        if not hasattr(self,'findings_tree'):return
        self.findings_tree.delete(*self.findings_tree.get_children())
        self.finding_rows=[];selected=self.evidence_level.get()
        for lid,result in sorted(self.results.items()):
            if selected!='Tous' and selected!=lid:continue
            for f in result.get('findings',[]):
                i=len(self.finding_rows);self.finding_rows.append((lid,f))
                self.findings_tree.insert('','end',iid=str(i),values=(lid,f['verdict'],f['id'],f['message']),tags=(f['verdict'],))

    def on_level(self,_=None):
        selected=self.level_tree.selection()
        if not selected:return
        lid=selected[0];self.evidence_level.set(lid);self.render_findings()
        self.open_advanced(self.tab_evidence)

    def on_relation(self,_=None):
        selected=self.rel_tree.selection()
        if not selected:return
        r=self.relation_rows[int(selected[0])]
        detail=json.dumps({'id':r['id'],'source':r['source'],'target':r['target'],
             'qualification':r['qualification'],'contract':r['contract'],
             'maturity':r['maturity'],'dimensions':r.get('dimensions'),
             'preuves':r.get('preuves'),'documentation':r.get('provenance')},ensure_ascii=False,indent=2)
        self.show_detail('Relation '+r['id']+' — '+r['source']+' → '+r['target'],detail)

    def on_finding(self,_=None):
        selected=self.findings_tree.selection()
        if not selected:return
        lid,f=self.finding_rows[int(selected[0])]
        self.show_detail(lid+' · '+f['id'],json.dumps(f,ensure_ascii=False,indent=2))

    def show_detail(self,title,value):
        popup=tk.Toplevel(self);popup.title(title);popup.geometry('850x530');popup.configure(bg='#fff')
        text=tk.Text(popup,wrap='word',font=('Consolas',10),bg='#f6faff',fg=INK,padx=18,pady=14)
        scroll=ttk.Scrollbar(popup,command=text.yview);text.configure(yscrollcommand=scroll.set)
        text.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
        text.insert('1.0',value);text.configure(state='disabled')

    def export_audit_gui(self):
        if self.running:
            messagebox.showwarning('Campagne en cours', 'Termine la campagne avant l’export Audit.')
            return
        if self.run_root and (self.run_root/'summary.json').is_file():
            source=self.run_root
        else:
            try:
                control=Path(load_config(HERE,self.rootvar.get())['_control'])
                source=control/'latest'
            except (OSError, ValueError, KeyError) as exc:
                messagebox.showerror('Export Audit',str(exc))
                return
        if not (source/'summary.json').is_file():
            messagebox.showwarning('Export Audit','Aucune campagne chargée. Lance d’abord une campagne.')
            return
        out=filedialog.asksaveasfilename(title='Exporter les métadonnées vers GitHub Audit',
            defaultextension='.zip',filetypes=[('Archives ZIP','*.zip')],
            initialfile='kOA-Diagnostic-pour-Audit.zip')
        if not out:return
        try:
            path,digest=export_campaign(source,Path(out))
            self.log('Export privé compatible GitHub Audit : '+str(path))
            messagebox.showinfo('Export Audit',
                'Archive compatible Audit créée.\n\n'+str(path)+
                '\n\nSHA-256 : '+digest+'\n\nMétadonnées uniquement, aucune trace brute.\n' +
                'À importer depuis GitHub Audit → Diagnostic écosystème.')
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror('Export Audit',str(exc))

    def open_reports(self):
        try:control=Path(load_config(HERE,self.rootvar.get())['_control'])
        except Exception:control=HERE/'reports'/'Diagnostic-kOA-Digital-Ecosystem'
        control.mkdir(parents=True,exist_ok=True)
        if os.name=='nt':os.startfile(str(control))
        elif sys.platform=='darwin':subprocess.Popen(['open',str(control)])
        else:subprocess.Popen(['xdg-open',str(control)])

    def open_local_config(self):
        local=HERE/'koa-ecosystem-diag.config.local.json'
        if not local.exists():
            sample=HERE/'koa-ecosystem-diag.config.local.example.json'
            if not sample.is_file():
                messagebox.showerror('Configuration locale','Exemple de configuration introuvable.');return
            try:local.write_text(sample.read_text(encoding='utf-8'),encoding='utf-8')
            except OSError as exc:messagebox.showerror('Configuration locale',str(exc));return
        try:
            if os.name=='nt':os.startfile(str(local))
            elif sys.platform=='darwin':subprocess.Popen(['open',str(local)])
            else:subprocess.Popen(['xdg-open',str(local)])
        except (OSError,ValueError) as exc:
            messagebox.showerror('Configuration locale',str(exc))

    def refresh_history(self):
        if not hasattr(self,'history_tree'):return
        try:control=Path(load_config(HERE,self.rootvar.get())['_control'])
        except Exception:control=HERE/'reports'/'Diagnostic-kOA-Digital-Ecosystem'
        histories=[]
        if (control/'runs').exists():
            for p in sorted((control/'runs').glob('*/summary.json'),reverse=True)[:50]:
                try:
                    s=read_json(p);histories.append((p.parent,s))
                except (OSError,ValueError,KeyError,TypeError):pass
        self.histories=histories
        self.history_tree.delete(*self.history_tree.get_children())
        values=[]
        for i,(p,s) in enumerate(histories):
            self.history_tree.insert('','end',iid=str(i),values=(s.get('started_at','')[:19],s['run_id'],s['selection'],s['verdict']),tags=(s['verdict'],))
            values.append(s['run_id']+' · '+s['verdict'])
        self.history_combo['values']=values
        if values:self.history_combo.current(0)

    def load_selected(self):
        index=self.history_combo.current()
        if index>=0 and hasattr(self,'histories') and index<len(self.histories):
            self.load_run(self.histories[index][0]);self.open_advanced(self.tab_levels)

    def load_history_row(self):
        selection=self.history_tree.selection()
        if selection and hasattr(self,'histories'):
            self.load_run(self.histories[int(selection[0])][0]);self.open_advanced(self.tab_levels)


if __name__=='__main__':
    try:App().mainloop()
    except Exception as exc:
        import traceback
        try:messagebox.showerror('Erreur Diagnostic kOA',str(exc)+'\n'+traceback.format_exc()[-1300:])
        except Exception:pass
        raise
