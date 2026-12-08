"""Tk operational controls. All Tk access stays on the UI thread."""
from __future__ import annotations
import json, queue, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .tk_lifecycle import owned_after
from .alignment_operations import (DEFAULT, INTERVALS, load_settings, save_settings,
                                    dashboard, assess_watch, audit_import, native_selection, execute_native_selection)
from .alignment_qualification import read_json_file, private_base
from .alignment_analysis import digest


class OperationsPanel(ttk.Frame):
    def __init__(self, parent, view):
        super().__init__(parent); self.view=view; self.settings=dict(DEFAULT); self.scope=None; self.next_due=None; self.startup_pending=False; self.busy=False; self.events=queue.Queue(); self.native_cancel=threading.Event(); self.assessment=None; self.assessment_run=None
        self.startup=tk.BooleanVar(value=False); self.interval=tk.StringVar(value='0'); self.info=tk.StringVar(value='Surveillance désactivée'); self.proof=tk.StringVar(value='Preuves : veille désactivée'); self.counts=tk.StringVar(value='Aucune observation actuelle'); self.schedule=tk.StringVar(value='Surveillance désactivée')
        self.settings_row=ttk.Frame(self);row=ttk.Frame(self.settings_row);row.pack(fill='x')
        ttk.Checkbutton(row,text='Observer au démarrage',variable=self.startup,command=self.update_settings).pack(side='left')
        ttk.Label(row,text='Intervalle (min, 0 = arrêt)').pack(side='left',padx=(12,3))
        combo=ttk.Combobox(row,textvariable=self.interval,values=tuple(str(i) for i in INTERVALS),width=5,state='readonly'); combo.pack(side='left'); combo.bind('<<ComboboxSelected>>',lambda _:self.update_settings())
        row2=ttk.Frame(self.settings_row);row2.pack(fill='x',pady=(3,0))
        ttk.Button(row2,text='Veille des preuves…',command=self.configure_proof).pack(side='left',padx=5)
        ttk.Button(row2,text='Désactiver veille',command=self.clear_proof).pack(side='left',padx=3)
        ttk.Button(row2,text='Transfert historique A6…',command=self.transfer).pack(side='left',padx=5)
        ttk.Button(row2,text='Priorités…',command=self.priorities).pack(side='left',padx=3)
        actions=ttk.Frame(self); actions.pack(fill='x')
        ttk.Button(actions,text='Tests natifs ciblés…',command=self.native).pack(side='left')
        self.settings_button=ttk.Button(actions,text='Réglages de surveillance…',command=self.toggle_settings);self.settings_button.pack(side='left',padx=5)
        ttk.Button(actions,text='Priorités…',command=self.priorities).pack(side='left',padx=3)
        ttk.Button(actions,text='Annuler tests',command=self.native_cancel.set).pack(side='left',padx=3)
        self.native_progress=ttk.Progressbar(actions,mode='determinate',maximum=100,length=105); self.native_progress.pack(side='left',padx=5)
        self.settings_anchor=ttk.Label(self,textvariable=self.schedule,wraplength=1100);self.settings_anchor.pack(anchor='w'); ttk.Label(self,textvariable=self.info,wraplength=850).pack(anchor='w'); ttk.Label(self,textvariable=self.proof,wraplength=850).pack(anchor='w'); ttk.Label(self,textvariable=self.counts,wraplength=850).pack(anchor='w')
        from .alignment_sync_ui import SyncPanel
        self.sync_panel=SyncPanel(self,view); self.sync_panel.pack(fill="x")
        self.bind("<Destroy>", lambda e: self.native_cancel.set() if e.widget is self else None, add="+")
        owned_after(self, 500, self.tick)

    def toggle_settings(self):
        app=self.winfo_toplevel()
        if hasattr(app,'settings_page'):app.navigate('settings');return
        if self.settings_row.winfo_manager(): self.settings_row.pack_forget();self.settings_button.configure(text='Réglages de surveillance…')
        else:self.settings_row.pack(fill='x',before=self.settings_anchor);self.settings_button.configure(text='Masquer les réglages')

    def root(self):
        value=self.view.rootvar.get().strip()
        return str(Path(value).expanduser().resolve()) if value else None

    def refresh_scope(self):
        root=self.root()
        if root==self.scope: return
        self.scope=root; self.assessment=None; self.assessment_run=None; self.next_due=None; self.startup_pending=False; self.settings=dict(DEFAULT); self.counts.set('Aucune observation actuelle pour cette racine'); self.proof.set('Preuves : veille désactivée')
        if root:
            try: self.settings=load_settings(root)
            except Exception as exc: self.info.set('Réglages refusés : '+type(exc).__name__); self.startup.set(False); self.interval.set('0'); return
        self.startup.set(self.settings['startup']); self.interval.set(str(self.settings['interval_minutes'])); self.startup_pending=self.settings['startup']; self.reset_due()
        self.proof.set('Preuves : politique épinglée' if self.settings['proof_watch'] else 'Preuves : veille désactivée')

    def update_settings(self):
        try:
            self.refresh_scope()
            if not self.scope: raise ValueError('ROOT_REQUIRED')
            changed={**self.settings,'startup':self.startup.get(),'interval_minutes':int(self.interval.get())}
            save_settings(self.scope,changed); self.settings=changed; self.startup_pending=False; self.reset_due()
            self.info.set('Réglages locaux enregistrés')
        except Exception as exc: self.startup.set(self.settings['startup']); self.interval.set(str(self.settings['interval_minutes'])); self.info.set('Réglages non enregistrés : '+type(exc).__name__)

    def reset_due(self):
        minutes=self.settings['interval_minutes']; self.next_due=time.monotonic()+minutes*60 if minutes else None
        if not minutes: self.schedule.set('Surveillance périodique désactivée')

    def other_busy(self):
        app=self.winfo_toplevel()
        return any(getattr(app,k,False) for k in ('running','hub_running','ports_running','reboot_running','ik_busy')) or bool(getattr(getattr(app,'workspace',None),'running',False)) or bool(getattr(getattr(app,'contracts_page',None),'busy',False)) or bool(getattr(getattr(app,'qualification_gate_page',None),'busy',False))

    def tick(self):
        try:
            self.refresh_scope()
            try:
                while True:
                    kind,root,run,value=self.events.get_nowait()
                    if kind=='native-progress':
                        if root==self.scope:
                            i,n,test=value; self.native_progress.configure(value=100*i/max(1,n)); self.info.set(f'Tests natifs : {i}/{n} · {test}')
                        continue
                    self.busy=False
                    if root!=self.scope: continue
                    if kind=='proof':
                        if not self.view.result or run!=self.view.result[0]['run_id']: continue
                        self.assessment=value; self.assessment_run=run
                        from collections import Counter
                        c=Counter(r['state'] for r in value['results']); self.proof.set('Preuves historiques : '+ ' · '.join(f'{k} {v}' for k,v in sorted(c.items()))+' — aucune qualification globale')
                    elif kind=='audit': self.info.set('Audit privé : '+value['state']+' · '+value['run_id'])
                    elif kind=='native':
                        self.info.set(('Tests interrompus' if value['cancelled'] else 'Tests terminés')+' : '+str(value['completed'])+' · '+value['path']); self.native_progress.configure(value=0 if value['cancelled'] else 100)
                    elif kind=='native-error': self.info.set('Tests ciblés refusés : '+value); self.native_progress.configure(value=0)
                    elif kind=='proof-error': self.proof.set('Veille des preuves interrompue : '+value+' — revoir la politique')
                    else: self.info.set('Transfert Audit refusé : '+value)
            except queue.Empty: pass
            due=self.startup_pending or (self.next_due is not None and time.monotonic()>=self.next_due)
            if due and self.scope and not self.busy and not self.view.busy and not self.other_busy():
                self.startup_pending=False; self.reset_due(); self.info.set('Observation automatique locale'); self.view.start()
            elif self.next_due is not None and not self.busy and not self.view.busy and not due:
                self.schedule.set(f'Prochaine observation automatique dans {max(0,int((self.next_due-time.monotonic()+59)//60))} min — lecture seule')
        except (OSError, ValueError, RuntimeError) as exc:
            self.info.set('Surveillance suspendue : '+type(exc).__name__)
        finally:
            owned_after(self, 1000, self.tick)

    def started(self):
        self.refresh_scope(); self.assessment=None; self.assessment_run=None; self.startup_pending=False; self.proof.set('Preuves : en attente du nouveau scan' if self.settings['proof_watch'] else 'Preuves : veille désactivée'); self.counts.set('Observation en cours — résultats précédents historiques'); self.reset_due()

    def finished(self, archived):
        self.reset_due()
        if not archived or not self.view.result or self.root()!=str(Path(self.view.active_root).resolve()):
            self.counts.set('Aucune nouvelle observation archivée — consulter l’historique.');return
        result,analysis=self.view.result,self.view.analysis
        data=dashboard(result,analysis); c=data['statuses']; self.counts.set(f"{data['repositories']} dépôts · À aligner {c['MISALIGNED']} · Bloqués {c['BLOCKED']} · À revalider {c['REVALIDATE']} · Inconnus {c['UNKNOWN']} | Modifiés {data['changed']} · Impacts {data['impacts']} · Écarts candidats {data['candidates']} (axes distincts)")
        if self.settings['proof_watch'] and not self.busy:
            watch=dict(self.settings['proof_watch']); root=self.scope
            self.proof.set('Évaluation des preuves en cours…'); self.run('proof',root,result,lambda:assess_watch(root,result,analysis,watch)[0])

    def run(self,kind,root,result,fn):
        self.busy=True; run=result[0]['run_id']
        def worker():
            try: self.events.put((kind,root,run,fn()))
            except Exception as exc: self.events.put((kind+'-error',root,run,str(exc) if isinstance(exc,ValueError) and str(exc).isupper() else type(exc).__name__))
        threading.Thread(target=worker,daemon=True).start()

    def configure_proof(self):
        if self.busy or self.view.busy or not self.scope: return
        path=filedialog.askopenfilename(parent=self,title='Politique JSON propriétaire',filetypes=[('JSON','*.json')]); directory=filedialog.askdirectory(parent=self,title='Dossier des reçus propriétaires') if path else None
        if not path or not directory: return
        try: policy,_=read_json_file(path); token=digest(policy)
        except Exception as exc: self.proof.set('Politique refusée : '+type(exc).__name__); return
        # Explicit review in a scrollable modal, never silently adopt a new policy.
        w=tk.Toplevel(self); w.title('Revue de la politique de preuves'); w.geometry('850x600'); w.transient(self.winfo_toplevel())
        ttk.Label(w,text='La veille réutilise uniquement cette politique exacte. Toute modification nécessite une nouvelle revue.\n'+token,wraplength=800).pack(fill='x',padx=8,pady=5)
        t=tk.Text(w,wrap='word'); t.pack(fill='both',expand=True,padx=8); t.insert('1.0',json.dumps(policy,ensure_ascii=False,indent=2)); t.configure(state='disabled')
        root=self.scope
        def accept():
            try:
                if self.root()!=root: raise ValueError('ROOT_CHANGED')
                changed={**self.settings,'proof_watch':{'policy':str(Path(path).absolute()),'directory':str(Path(directory).absolute()),'accepted_sha256':token}}
                save_settings(root,changed); self.settings=changed; self.assessment=None; self.assessment_run=None; self.proof.set('Preuves : politique épinglée — prochaine observation'); w.destroy()
            except Exception as exc: self.proof.set('Réglages refusés : '+type(exc).__name__); w.destroy()
        ttk.Button(w,text='Accepter et activer',command=accept).pack(side='left',padx=8,pady=6); ttk.Button(w,text='Annuler',command=w.destroy).pack(side='left'); w.grab_set()

    def clear_proof(self):
        if self.busy or self.view.busy or not self.scope: return
        try:
            changed={**self.settings,'proof_watch':None}; save_settings(self.scope,changed); self.settings=changed; self.assessment=None; self.assessment_run=None; self.proof.set('Preuves : veille désactivée')
        except Exception as exc: self.proof.set('Réglages refusés : '+type(exc).__name__)

    def current(self):
        return self.view.result and self.view.analysis and not self.view.busy and self.root()==str(Path(self.view.active_root).resolve())

    def transfer(self):
        if self.busy or self.other_busy() or self.sync_panel.busy or not self.current(): return
        path=filedialog.askdirectory(parent=self,title='Choisir le dépôt GitHub Audit (importateur A6 installé)')
        if not path: return
        if not messagebox.askyesno('Transfert privé','Importer uniquement les compteurs et empreintes de cette observation dans le stockage local Audit ? Aucun réseau ni publication.',parent=self): return
        root=self.scope; result,analysis=self.view.result,self.view.analysis
        self.info.set('Import Audit local en cours…'); self.run('audit',root,result,lambda:audit_import(root,result,analysis,path))

    def priorities(self):
        if not self.current(): return
        data=dashboard(self.view.result,self.view.analysis); w=tk.Toplevel(self); w.title('Interventions prioritaires — non qualifié'); w.geometry('850x550')
        t=tk.Text(w,wrap='word'); t.pack(fill='both',expand=True); t.insert('1.0','Observation '+data['run_id']+'\n\n'+'\n'.join(f'{r["status"]} — {r["repo_id"]}' for r in data['priorities'])); t.configure(state='disabled')

    def native(self):
        if self.busy or self.sync_panel.busy or self.other_busy() or not self.current(): return
        if not self.settings['proof_watch'] or not self.assessment or self.assessment_run!=self.view.result[0]['run_id']:
            self.info.set('Activer la veille et effectuer une nouvelle observation avant les tests ciblés.'); return
        try: selection=native_selection(self.scope,self.assessment)
        except Exception as exc: self.info.set('Sélection native refusée : '+type(exc).__name__); return
        if not selection['tests']:
            self.info.set(f"Aucun test natif exact autorisable · {len(selection['deferred'])} demandes restent chez les propriétaires"); return
        w=tk.Toplevel(self); w.title('Revue des tests natifs ciblés'); w.geometry('900x600'); w.transient(self.winfo_toplevel())
        ttk.Label(w,text='Ces tests exécutent le code local des propriétaires. Vérifier les commandes et leurs effets. Les résultats ne constituent pas de reçus qualifiés.',wraplength=850).pack(fill='x',padx=8,pady=5)
        t=tk.Text(w,wrap='word'); t.pack(fill='both',expand=True,padx=8); t.insert('1.0',json.dumps(selection,ensure_ascii=False,indent=2)); t.configure(state='disabled')
        root=self.scope; result,analysis=self.view.result,self.view.analysis; watch=dict(self.settings['proof_watch']); accepted=digest(selection)
        def approve():
            w.destroy()
            if self.busy or self.other_busy() or not self.current() or root!=self.scope or result is not self.view.result: return
            self.native_cancel.clear(); self.native_progress.configure(value=0)
            self.run('native',root,result,lambda:execute_native_selection(root,result,analysis,watch,accepted,cancel=self.native_cancel,notify=lambda i,n,test:self.events.put(('native-progress',root,result[0]['run_id'],(i,n,test)))))
        ttk.Button(w,text='Autoriser et lancer les tests sélectionnés',command=approve).pack(side='left',padx=8,pady=5); ttk.Button(w,text='Annuler',command=w.destroy).pack(side='left'); w.grab_set()
