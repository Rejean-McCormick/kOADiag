"""Private export shortcuts. No scan, publication or recursive archive."""
from __future__ import annotations
import os
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import zipfile
from .alignment_operations import _plain


def report_file(base, path):
    base = _plain(base)
    p = _plain(path)
    if not p.is_relative_to(base) or not p.is_file() or p.suffix.lower() not in ('.json', '.md'):
        raise ValueError('PRIVATE_REPORT_REQUIRED')
    return p


def latest_report(base, categories):
    candidates = []
    for category in categories:
        folder = _plain(Path(base) / category)
        if folder.is_dir():
            for p in folder.glob('*.json'):
                try: candidates.append(report_file(base, p))
                except (ValueError, OSError): continue
    return max(candidates, key=lambda p: (p.stat().st_mtime_ns, str(p))) if candidates else None


def zip_report(base, source, destination, *, markdown=False):
    p = report_file(base, source)
    paths = [p]
    md = p.with_suffix('.md')
    if markdown and p.suffix == '.json' and md.exists():
        paths.append(report_file(base, md))
    dest = _plain(destination)
    if dest.suffix.lower() != '.zip': raise ValueError('ZIP_EXTENSION_REQUIRED')
    # Exclusive creation: existing exports are never overwritten.
    with dest.open('xb') as handle:
        try:
            with zipfile.ZipFile(handle, 'w', compression=zipfile.ZIP_DEFLATED) as z:
                for path in paths: z.write(report_file(base, path), arcname=path.name)
        except BaseException:
            handle.close(); dest.unlink(missing_ok=True); raise
    return dest


def open_local(path):
    path = _plain(path)
    if not path.exists(): raise FileNotFoundError(path)
    if sys.platform == 'win32': os.startfile(str(path))
    elif sys.platform == 'darwin': subprocess.Popen(['open', str(path)])
    else: subprocess.Popen(['xdg-open', str(path)])


class ReportActions(ttk.Frame):
    """One context-bound group for the last export, including a previous local export."""
    def __init__(self, parent, base, categories, *, guard=lambda: True, markdown=False):
        super().__init__(parent)
        self.base_factory, self.categories, self.guard, self.markdown = base, categories, guard, markdown
        self.path = None
        self.message = tk.StringVar(self, value='Rapport privé : aucun export sélectionné')
        ttk.Label(self, textvariable=self.message, wraplength=1050).pack(anchor='w')
        buttons = ttk.Frame(self); buttons.pack(fill='x')
        for label, fn in [('Ouvrir le dossier', self.folder), ('Ouvrir le rapport', self.open_report), ('Copier le chemin', self.copy), ('Exporter ZIP…', self.export_zip)]:
            ttk.Button(buttons, text=label, command=lambda f=fn: self.run(f)).pack(side='left', padx=(0, 5))

    def run(self, fn):
        try:
            if self.guard(): fn()
        except (OSError, ValueError, RuntimeError, tk.TclError) as e:
            self.message.set('Aucun rapport à ouvrir — exporter d’abord le dossier de revue.' if str(e)=='NO_REPORT' else 'Action refusée : ' + type(e).__name__)

    def set_report(self, path):
        self.path = report_file(self.base_factory(), path)
        self.message.set('Dernier export : ' + str(self.path))

    def selected(self):
        base = self.base_factory()
        if self.path is None:
            p = latest_report(base, self.categories)
            if p is None: raise ValueError('NO_REPORT')
            self.set_report(p)
        return report_file(base, self.path)

    def folder(self):
        open_local(self.selected().parent)

    def open_report(self):
        open_local(self.selected())

    def copy(self):
        path = self.selected(); self.clipboard_clear(); self.clipboard_append(str(path))
        self.message.set('Chemin copié : ' + str(path))

    def export_zip(self):
        path = self.selected()
        if not messagebox.askyesno('Export privé', 'Créer un ZIP du rapport sélectionné uniquement (et son Markdown associé si disponible) ? Vérifier son contenu avant partage.', parent=self.winfo_toplevel()): return
        initial = Path.home() / 'Downloads'
        target = filedialog.asksaveasfilename(parent=self.winfo_toplevel(), title='Enregistrer le ZIP privé (nouveau fichier)', initialdir=str(initial if initial.is_dir() else Path.home()), initialfile=path.stem+'.zip', defaultextension='.zip', filetypes=[('ZIP','*.zip')])
        if target and self.guard():
            dest = zip_report(self.base_factory(), path, target, markdown=self.markdown)
            self.message.set('ZIP privé : ' + str(dest))
