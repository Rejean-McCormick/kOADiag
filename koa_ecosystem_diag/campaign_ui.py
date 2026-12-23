"""Tk workspace for plan, live campaign, results and history."""

from dataclasses import asdict
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Event, Thread
import time
from tkinter import filedialog, messagebox, simpledialog, StringVar, Text, ttk

from .tk_lifecycle import owned_after, cancel_owned_after
from . import ecosystem_campaign as campaign, ik_e2e
from .hardware_profile import format_overview

MODES = {'Développement': 'developpement', 'Rapide': 'rapide', 'Intermédiaire': 'intermediaire', 'Approfondie': 'approfondie', 'Documentaire': 'documentaire'}
VALS = {'IN_PROGRESS': 'Incomplète · exécution interrompue ou en cours', 'PARTIAL': 'Incomplète',
        'PASS': 'Réussie', 'FAIL': 'Échec'}


class CampaignWorkspace:
    def __init__(self, app, pane, history_pane, tool, python):
        self.app, self.tool, self.python = app, tool, python
        self.mode = StringVar(value='Développement')
        self.world = StringVar(value='')
        self.status = StringVar(value='Prêt à lancer')
        self.timing = StringVar()
        self.hardware = StringVar()
        self.cancel = None
        self.rows = {}
        self.active = set()
        self.completed = set()
        self.started = self.last_activity = 0.0
        self.summary_path = None
        self.timer = None

        main = ttk.Frame(pane, padding=16)
        main.pack(fill='both', expand=True)
        settings = ttk.Frame(main)
        settings.pack(fill='x', pady=(0, 10))
        ttk.Label(settings, text='Racine des dépôts').pack(side='left')
        self.root = ttk.Entry(settings, textvariable=app.rootvar, width=32)
        self.root.pack(side='left', padx=7)
        self.browse = ttk.Button(settings, text='Parcourir', command=app.choose_root)
        self.browse.pack(side='left')
        ttk.Label(settings, text='Niveau').pack(side='left', padx=(22, 6))
        self.combo = ttk.Combobox(settings, state='readonly', values=tuple(MODES),
                                  textvariable=self.mode, width=19)
        self.combo.pack(side='left')
        self.combo.bind('<<ComboboxSelected>>', lambda _: self.show_plan())

        self.ik_row = ttk.Frame(main)
        ttk.Label(self.ik_row, text='World de test IK').pack(side='left')
        ttk.Entry(self.ik_row, textvariable=self.world, width=32).pack(side='left', padx=7)
        self.start_row = ttk.Frame(main)
        self.start_row.pack(fill='x', pady=(3, 7))
        self.launch = ttk.Button(self.start_row, text='Lancer', command=self.start)
        self.launch.pack(side='left')
        self.stop = ttk.Button(self.start_row, text='Arrêter', command=self.stop_run, state='disabled')
        self.stop.pack(side='left', padx=7)
        ttk.Button(self.start_row, text='Ouvrir le bilan', command=lambda: self.open_report(self.summary_path)).pack(side='left')
        ttk.Label(self.start_row, textvariable=self.status).pack(side='right')
        self.bar = ttk.Progressbar(main, mode='determinate')
        self.bar.pack(fill='x', pady=(2, 4))
        ttk.Label(main, textvariable=self.timing).pack(anchor='w')
        ttk.Label(main, textvariable=self.hardware, wraplength=820).pack(anchor='w', pady=(0, 8))

        self.grid = self.make_tree(main, ('Application / parcours', 'Contrôle', 'État', 'Effet ou résultat'),
                                   (145, 365, 106, 295), height=10)
        self.grid.bind('<<TreeviewSelect>>', lambda _: self.show_detail())
        self.grid.bind('<Double-1>', lambda _: self.open_selected())
        self.detail = Text(main, height=6, wrap='word', state='disabled', padx=9, pady=7)
        self.detail.pack(fill='x', pady=(8, 0))
        ttk.Button(main, text='Ouvrir le rapport sélectionné', command=self.open_selected).pack(anchor='w', pady=(4, 0))

        past = ttk.Frame(history_pane, padding=16)
        past.pack(fill='both', expand=True)
        commands = ttk.Frame(past)
        commands.pack(fill='x', pady=(0, 8))
        ttk.Button(commands, text='Actualiser', command=self.refresh_history).pack(side='left')
        ttk.Button(commands, text='Afficher le bilan', command=self.select_history).pack(side='left', padx=6)
        ttk.Button(commands, text='Importer une sortie E2E', command=self.import_ik).pack(side='left')
        self.historical = self.make_tree(past, ('Date', 'Périmètre', 'Verdict', 'Provenance'),
                                         (205, 300, 140, 190), height=12)
        self.historical.bind('<Double-1>', lambda _: self.select_history())
        self.show_plan()
        self.refresh_history()

    @staticmethod
    def make_tree(parent, columns, widths, height):
        frame = ttk.Frame(parent)
        frame.pack(fill='both', expand=True)
        table = ttk.Treeview(frame, columns=columns, show='headings', height=height, selectmode='browse')
        for index, (heading, width) in enumerate(zip(columns, widths)):
            table.heading(heading, text=heading)
            table.column(heading, width=width, minwidth=70, stretch=index in (1, 3))
        scroll = ttk.Scrollbar(frame, orient='vertical', command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        table.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        return table

    @property
    def running(self):
        return self.cancel is not None

    def _show_steps(self, entries):
        self.grid.delete(*self.grid.get_children())
        self.rows = {step['id']: step for step in entries}
        for step in entries:
            self.grid.insert('', 'end', iid=step['id'],
                             values=(step['owner'], step['label'], 'En attente' if step.get('blocked') else 'À faire',
                                     step.get('blocked') or f"Limite {step['timeout'] // 60} min {step['timeout'] % 60:02d} s"))
        self.bar.configure(maximum=len(entries), value=0)
        self.show_detail()

    def show_plan(self):
        if self.running:
            return
        mode = MODES[self.mode.get()]
        self.ik_row.pack_forget()
        if mode == 'approfondie':
            self.ik_row.pack(fill='x', pady=(0, 5), before=self.start_row)
        self.summary_path = None
        self.status.set('Plan de campagne')
        self.timing.set(f'Budget maximal · {campaign.BUDGETS[mode] // 60} min')
        self._show_steps([asdict(step) for step in campaign.plan(self.tool, mode)])

    def start(self):
        if self.running or any((self.app.running, self.app.ports_running, self.app.reboot_running,
                                self.app.hub_running, self.app.ik_busy,
                                getattr(getattr(self.app, "contracts_page", None), "busy", False),
                                getattr(getattr(self.app, "qualification_gate_page", None), "busy", False),
                                getattr(getattr(self.app, "alignment_page", None), "busy", False),
                                getattr(getattr(getattr(self.app, "alignment_page", None), "operations", None), "busy", False),
                                getattr(getattr(getattr(getattr(self.app, "alignment_page", None), "operations", None), "sync_panel", None), "busy", False))):
            messagebox.showwarning('Validation', 'Une autre opération est en cours.', parent=self.app)
            return
        root = Path(self.app.rootvar.get()).expanduser()
        if not root.is_dir():
            messagebox.showerror('Validation', 'Choisis la racine des dépôts kOA.', parent=self.app)
            return
        mode = MODES[self.mode.get()]
        world = self.world.get().strip()
        confirmed = False
        if mode == 'approfondie' and world:
            if not ik_e2e.WORLD_RE.fullmatch(world):
                messagebox.showerror('Validation', 'Clé du World de test invalide.', parent=self.app)
                return
            confirmed = messagebox.askyesno(
                'Parcours transactionnel IK',
                f'Autoriser ce test à créer des données dans les deux bases isolées pour {world} ?',
                parent=self.app)
            if not confirmed:
                return
            if ik_e2e.test_authorization(self.tool, world)['status'] != 'ATTESTED':
                phrase = simpledialog.askstring('Attestation des bases',
                    "Après avoir vérifié l’isolement des deux bases, saisis BASES DE TEST ISOLEES.",
                    parent=self.app)
                if phrase != ik_e2e.ISOLATION_PHRASE:
                    return
                try:
                    ik_e2e.attest_isolated_test_environment(self.tool, world, phrase)
                except (OSError, ValueError) as error:
                    messagebox.showerror('Attestation', str(error), parent=self.app)
                    return
        self.show_plan()
        self.cancel = Event()
        self.started = self.last_activity = time.monotonic()
        self.active.clear()
        self.completed.clear()
        self.hardware.set('')
        self.status.set('Démarrage')
        self.stop.configure(state='normal')
        self._enable_controls(False)
        self.tick()

        def work():
            try:
                result = campaign.run(self.tool, root, mode, world=world,
                    authorized=confirmed, python=self.python, cancel=self.cancel,
                    notify=lambda *args: self.app.q.put(('campaign_event', args)))
                self.app.q.put(('campaign_done', result))
            except (OSError, ValueError, RuntimeError) as error:
                self.app.q.put(('campaign_error', str(error)))

        Thread(target=work, name='koa-ecosystem-campaign', daemon=True).start()

    def _enable_controls(self, enabled):
        for widget in (self.launch, self.root, self.browse):
            widget.configure(state='normal' if enabled else 'disabled')
        self.combo.configure(state='readonly' if enabled else 'disabled')

    def stop_run(self):
        if self.cancel is not None:
            self.cancel.set()
            self.stop.configure(state='disabled')
            self.status.set('Arrêt des processus de la campagne…')

    def tick(self):
        if self.running:
            now = time.monotonic()
            elapsed, inactive = int(now - self.started), int(now - self.last_activity)
            active = ', '.join(self.rows[key]['owner'] for key in sorted(self.active))
            self.timing.set(f'{len(self.completed)}/{len(self.rows)} contrôles · '
                            f'{elapsed // 60:02d}:{elapsed % 60:02d} écoulées · activité il y a {inactive}s'
                            + (f' · En cours {active}' if active else ''))
            self.timer = owned_after(self.app, 1000, self.tick)

    def event(self, kind, key, value):
        row = self.rows[key]
        self.last_activity = time.monotonic()
        if kind == 'start':
            self.active.add(key)
            self.grid.set(key, 'État', 'En cours')
            self.grid.set(key, 'Effet ou résultat', '')
        elif kind == 'done':
            self.active.discard(key)
            self.completed.add(key)
            self._set_result(key, value)
            self.bar.configure(value=len(self.completed))
            self.show_detail()
        if self.running and not self.cancel.is_set():
            self.status.set(f'{row["owner"]} · {row["label"]}')

    def _set_result(self, key, value):
        self.rows[key]['result'] = value
        self.grid.set(key, 'État', value['verdict'])
        self.grid.set(key, 'Effet ou résultat', value.get('detail', ''))

    def finished(self, summary=None, path=None, error=None):
        cancelled = self.cancel is not None and self.cancel.is_set()
        self.cancel = None
        if self.timer is not None:
            cancel_owned_after(self.app, self.timer)
            self.timer = None
        self.stop.configure(state='disabled')
        self._enable_controls(True)
        if summary is not None:
            self.status.set(('Arrêtée · ' if cancelled else '') + VALS.get(summary['verdict'], summary['verdict']) + campaign.coverage_label(summary))
            self.app.verdict.config(text=summary['verdict'])
            self.summary_path = path
            self.hardware.set(format_overview(summary.get('hardware')))
            self.refresh_history()
        else:
            self.status.set('Campagne interrompue')
            messagebox.showerror('Validation', error or 'Rapport indisponible.', parent=self.app)

    def show_detail(self):
        chosen = self.grid.selection()
        row = self.rows.get(chosen[0], {}) if chosen else {}
        result = row.get('result', {})
        lines = [row.get('label', '')]
        if row.get('boundaries'):
            lines.append('Frontières · ' + ', '.join(row['boundaries']))
        if row and not result:
            lines.append(row.get('blocked') or campaign.describe(
                self.tool, Path(self.app.rootvar.get()), MODES[self.mode.get()], row['id']))
        if result:
            lines.append(result.get('detail', ''))
            if 'elapsed_seconds' in result:
                lines.append(f"Durée · {result['elapsed_seconds']} s")
            if result.get('checks'):
                lines.extend(f"{item['status']} · {item['detail']}" for item in result['checks'])
            if result.get('diagnostics'):
                lines.extend(result['diagnostics'])
            if result.get('health_issues'):
                lines.extend(f"{item['id']} · {item['status']} · {item.get('http_code') or 'sans réponse'}"
                             for item in result['health_issues'])
            if result.get('missing_essentials'):
                lines.append('Services essentiels absents ou indisponibles · ' + ', '.join(result['missing_essentials']))
            if result.get('counts'):
                lines.append('Tests · ' + ', '.join(f'{key} {n}' for key, n in result['counts'].items()))
            if result.get('optional_skips'):
                lines.append('Fixtures ignorées · ' + ', '.join(result['optional_skips']))
            if result.get('observed'):
                observed = result['observed']
                if observed.get('missing_sources'):
                    lines.append('Sources absentes · ' + ', '.join(observed['missing_sources']))
                if observed.get('missing_alignment_addenda'):
                    lines.append('Addenda absents · ' + ', '.join(observed['missing_alignment_addenda']))
                lines.append('Registre C0 identique · ' + ('oui' if result.get('policy_equal') else 'non'))
            if result.get('report'):
                report = result['report']
                levels = report.get('non_pass_levels', [])
                if levels:
                    lines.append('Niveaux à examiner · ' + ', '.join(f"{row['id']} {row['verdict']}" for row in levels))
                lines.append('Rapport · ' + report['path'])
        self.detail.configure(state='normal')
        self.detail.delete('1.0', 'end')
        self.detail.insert('end', '\n'.join(lines))
        self.detail.configure(state='disabled')

    def open_selected(self):
        chosen = self.grid.selection()
        if chosen:
            self.open_report(self.rows[chosen[0]].get('result', {}).get('report', {}).get('path'))

    def open_report(self, path):
        if not path:
            return
        file = Path(path)
        if file.suffix.lower() != '.json' or not file.is_file():
            messagebox.showerror('Rapport', 'Rapport JSON indisponible.', parent=self.app)
            return
        try:
            if os.name == 'nt':
                os.startfile(str(file))
            else:
                subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(file)])
        except OSError as error:
            messagebox.showerror('Rapport', str(error), parent=self.app)

    def refresh_history(self):
        self.historical.delete(*self.historical.get_children())
        entries = [(path, data, data['started_at_utc'], data['mode'], 'Campagne kOADiag')
                   for path, data in campaign.history(self.tool)]
        for path in sorted((self.tool / campaign.REPORTS.parent / 'ik-e2e').glob('*.json'), reverse=True)[:100]:
            try:
                if path.stat().st_size > 50_000:
                    continue
                data = json.loads(path.read_text(encoding='utf-8-sig'))
                if data.get('schema') != ik_e2e.SCHEMA:
                    continue
                date = data.get('imported_at_utc') or data['started_at_utc']
                origin = 'Import PowerShell' if data.get('source') == 'terminal_import' else 'Kit exécuté par kOADiag'
                entries.append((path, data, date, data.get('world_key', 'E2E IK'), origin))
            except (OSError, ValueError, KeyError, AttributeError):
                continue
        self.entries = {}
        for i, (path, data, date, subject, origin) in enumerate(sorted(entries, key=lambda entry: entry[2], reverse=True)):
            key = str(i)
            self.entries[key] = (path, data)
            try:
                display_date = datetime.fromisoformat(date).astimezone().strftime('%Y-%m-%d %H:%M:%S')
            except ValueError:
                display_date = date
            self.historical.insert('', 'end', iid=key,
                                   values=(display_date, subject, data.get('verdict', ''), origin))

    def select_history(self):
        if self.running:
            return
        selection = self.historical.selection()
        if not selection:
            return
        path, summary = self.entries[selection[0]]
        if summary.get('schema') != campaign.SCHEMA:
            self.open_report(path)
            return
        self.app.main_tabs.select(self.app.campaign_page)
        self._show_steps(summary['plan'])
        for key, result in summary['results'].items():
            self._set_result(key, result)
        self.bar.configure(value=len(summary['results']))
        self.summary_path = path
        self.status.set('Historique · ' + VALS.get(summary['verdict'], summary['verdict']) + campaign.coverage_label(summary))
        self.timing.set('Résultat enregistré · ' + summary['started_at_utc'])
        self.hardware.set(format_overview(summary.get('hardware')))

    def import_ik(self):
        path = filedialog.askopenfilename(parent=self.app, title='Sortie PowerShell du kit officiel',
                                         filetypes=[('Sortie texte', '*.txt *.log'), ('Tous', '*.*')])
        if not path:
            return
        try:
            ik_e2e.import_terminal_result(Path(path), self.tool)
        except (OSError, ValueError) as error:
            messagebox.showerror('Import IK', str(error), parent=self.app)
            return
        self.refresh_history()
