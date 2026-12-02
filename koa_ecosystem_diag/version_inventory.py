"""A1: local, non-qualifying version observation. No owner commands or network.

Candidate inventory v1 plus a separate diagnostic sidecar. Cached tracking refs
are not remote observations. Unknown is deliberately not a compatibility verdict.
"""
from __future__ import annotations

import ast
import hashlib
from itertools import islice
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .ik_diag_core import relative_repo_path
from .revisions import COMMIT, checkout_revision

REGISTRY = Path('kOA_Digital_Ecosystem/kOA_Digital_Ecosystem/docs/inventory')
LIMIT = 600_000
MAX_DIRS = 500
MAX_DEPTH = 4
MAX_ENTRIES_PER_DIR = 4000
EXCLUDED = {'node_modules', 'vendor', 'venv', 'dist', 'build', 'target', 'reports', 'docs',
            'tests', 'test', 'fixtures', 'examples', 'coverage', '__pycache__', 'assets', 'bin', 'obj'}
POSITIONS = ('local', 'remote', 'release', 'target', 'qualified')

class Cancelled(Exception):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _check(stop):
    if stop and stop():
        raise Cancelled()


def _safe(root, path):
    """Refuse symlinks and Windows junctions, including ancestors below root."""
    path = Path(path)
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        raise ValueError('OUTSIDE_ROOT') from None
    current = root
    for part in parts:
        if part in ('..', '.'):
            raise ValueError('OUTSIDE_ROOT')
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('LINK_REFUSED')
    if not path.resolve().is_relative_to(root):
        raise ValueError('OUTSIDE_ROOT')
    return path


def _read(root, path, limit=LIMIT):
    p = _safe(root, path)
    if not stat.S_ISREG(p.stat().st_mode):
        raise ValueError('NOT_REGULAR_FILE')
    with p.open('rb') as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('SIZE_LIMIT')
    return raw


def _source(kind, locator, raw=None):
    return {'kind': kind, 'locator': locator, 'sha256': hashlib.sha256(raw).hexdigest() if raw is not None else None,
            'observed_at': _now()}


def _registry(root, registry):
    folder = _safe(root, registry)
    entries, sources = [], []
    seen, paths = set(), set()
    for filename, scope in [('repositories.json', 'C0'), ('companion-tools.v1.json', 'COMPANION')]:
        path = folder / filename
        raw = _read(root, path)
        obj = json.loads(raw.decode('utf-8-sig'))
        if scope == 'COMPANION':
            if not isinstance(obj, dict) or obj.get('format') != 'koa.ecosystem.companion-tools.v1':
                raise ValueError('INVALID_COMPANION_REGISTRY')
            obj = obj.get('repositories')
        if not isinstance(obj, list):
            raise ValueError('INVALID_REGISTRY')
        sources.append(_source('CONFIGURATION', path.relative_to(root).as_posix(), raw))
        for row in obj:
            if not isinstance(row, dict):
                raise ValueError('INVALID_REGISTRY_ENTRY')
            rid = row.get('github_repo')
            if not isinstance(rid, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', rid):
                raise ValueError('INVALID_REPO_ID')
            rel = relative_repo_path(row.get('local_root'))
            if rid.casefold() in seen or rel.as_posix().casefold() in paths:
                raise ValueError('DUPLICATE_REGISTRY_ID_OR_PATH')
            seen.add(rid.casefold()); paths.add(rel.as_posix().casefold())
            entries.append((rid, scope, rel))
    return entries, sources


def _run_git(args, **kwargs):
    """Capture local Git commands without creating a console on Windows."""
    if sys.platform == 'win32':
        kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW
    return subprocess.run(args, **kwargs)


def _git(root, repo, stop):
    """Use Git read commands only, rejecting external config includes/filters.

    Registered checkouts are operator-trusted, not a sandbox for hostile Git
    repositories. Worktree metadata must remain inside the authorized root.
    """
    result = {'revision': None, 'dirty': 'UNKNOWN', 'tracking_revision': None,
              'tracking_relation': 'UNKNOWN', 'identity': 'UNKNOWN', 'branch': None}
    gaps = []
    git = shutil.which('git')
    try:
        marker = _safe(root, repo / '.git')
        if marker.is_file():
            text = _read(root, marker, 4096).decode('utf-8').strip()
            if not text.startswith('gitdir: '):
                raise ValueError('INVALID_GITDIR')
            gitdir = (repo / text[8:]).absolute()
            # Worktree pointers legitimately contain ../; normalize then check.
            gitdir = Path(os.path.abspath(gitdir))
        elif marker.is_dir():
            gitdir = marker
        else:
            return result, ['NO_GIT_METADATA']
        _safe(root, gitdir)
        common = gitdir / 'commondir'
        common_dir = gitdir
        if common.exists() or common.is_symlink():
            common_dir = Path(os.path.abspath(gitdir / _read(root, common, 4096).decode('utf-8').strip()))
            _safe(root, common_dir)
        for base in {common_dir, gitdir}:
            for name in ('HEAD', 'config', 'config.worktree', 'index', 'packed-refs', 'refs', 'objects'):
                _safe(root, base / name)
        for base in {common_dir, gitdir}:
            for name in ('objects/info/alternates', 'objects/info/http-alternates'):
                alternate = _safe(root, base / name)
                if alternate.exists():
                    raise ValueError('GIT_ALTERNATES_REQUIRE_REVIEW')
        # Reject configuration directives capable of executing external programs
        # or redirecting the worktree. Git status may invoke clean filters.
        for conf in {common_dir / 'config', gitdir / 'config.worktree'}:
            if conf.exists():
                _read(root, conf, 128_000)
                # Parse with Git itself, without expanding includes.
                if git is None:
                    return result, ['GIT_UNAVAILABLE']
                _check(stop)
                env = _git_env()
                cp = _run_git([git, 'config', '--no-includes', '--file', str(conf), '--null', '--list'],
                                    cwd=repo, env=env, capture_output=True, timeout=4, check=False)
                if cp.returncode or len(cp.stdout) > LIMIT:
                    raise ValueError('GIT_CONFIG_UNREADABLE')
                keys = [part.split(b'\n', 1)[0].lower() for part in cp.stdout.split(b'\0') if part]
                if any(k.startswith((b'include.', b'includeif.', b'filter.')) or k in
                       {b'core.worktree', b'core.alternaterefscommand', b'core.sshcommand'} for k in keys):
                    # core.worktree is normal in some repositories, but not needed here.
                    raise ValueError('GIT_CONFIG_REQUIRES_REVIEW')
        if git is None:
            # Existing passive reader is useful only for classic Git directories.
            result['revision'] = checkout_revision(repo) if marker.is_dir() else None
            return result, ['GIT_UNAVAILABLE']
    except (OSError, ValueError, UnicodeError, subprocess.SubprocessError):
        return result, ['GIT_METADATA_UNSAFE_OR_UNREADABLE']

    def command(*args):
        _check(stop)
        cp = _run_git([git, '--no-optional-locks', '-c', 'core.fsmonitor=false',
            '-c', 'core.untrackedCache=false', '-c', 'core.hooksPath='+os.devnull,
            '-c', 'core.attributesFile='+os.devnull, '-c', 'core.quotePath=true',
            '-c', 'submodule.recurse=false', '-c', 'core.preloadIndex=false',
            '-C', str(repo), *args], env=_git_env(), capture_output=True, timeout=6, check=False)
        if len(cp.stdout) > 2_000_000:
            raise ValueError('GIT_OUTPUT_LIMIT')
        return cp.returncode, cp.stdout.decode('utf-8', errors='replace').strip()

    def revision(ref):
        rc, value = command('rev-parse', '--verify', ref)
        return value if rc == 0 and COMMIT.fullmatch(value) else None

    try:
        rc, top = command('rev-parse', '--show-toplevel')
        if rc != 0 or Path(top).resolve() != repo.resolve():
            return result, ['GIT_WORKTREE_MISMATCH']
        result['revision'] = revision('HEAD')
        rc, branch = command('symbolic-ref', '--quiet', '--short', 'HEAD')
        result['branch'] = branch if rc == 0 else None
        rc, origin = command('config', '--no-includes', '--get', 'remote.origin.url')
        # Never persist URL, which may contain credentials. Identity is checked separately.
        if rc == 0:
            match = re.fullmatch(r'(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([\w.-]+/[\w.-]+?)(?:\.git)?/?', origin, re.I)
            result['_origin_id'] = match.group(1) if match else None
        rc, status = command('status', '--porcelain=v1', '--untracked-files=normal', '--ignore-submodules=all')
        if rc == 0:
            result['dirty'] = 'DIRTY' if status else 'CLEAN'
        else:
            gaps.append('DIRTY_UNKNOWN')
        rc, ref = command('rev-parse', '--symbolic-full-name', '@{upstream}')
        if rc == 0 and ref.startswith('refs/remotes/'):
            result['tracking_revision'] = revision('@{upstream}')
        a, b = result['revision'], result['tracking_revision']
        if a and b:
            if a == b:
                result['tracking_relation'] = 'SAME'
            else:
                rc1, _ = command('merge-base', '--is-ancestor', a, b)
                rc2, _ = command('merge-base', '--is-ancestor', b, a)
                if rc1 == 0:
                    result['tracking_relation'] = 'REMOTE_AHEAD'
                elif rc2 == 0:
                    result['tracking_relation'] = 'LOCAL_AHEAD'
                elif rc1 == rc2 == 1:
                    # Shallow history cannot prove divergence.
                    rc, shallow = command('rev-parse', '--is-shallow-repository')
                    if rc == 0 and shallow == 'false':
                        result['tracking_relation'] = 'DIVERGED'
        if revision('HEAD') != result['revision']:
            return {**result, 'revision': None, 'dirty': 'UNKNOWN', 'tracking_relation': 'UNKNOWN'}, ['HEAD_CHANGED']
    except (OSError, ValueError, subprocess.SubprocessError):
        result['dirty'] = 'UNKNOWN'; gaps.append('GIT_OBSERVATION_INCOMPLETE')
    if not result['revision']:
        gaps.append('HEAD_UNKNOWN')
    return result, gaps


def _git_env():
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
               GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0', GIT_NO_LAZY_FETCH='1',
               GIT_NO_REPLACE_OBJECTS='1', GIT_PROTOCOL_FROM_USER='0', GIT_ALLOW_PROTOCOL='')
    return env


def _manifest_versions(root, repo, rid, stop):
    """Bounded, static adapters. Never import or execute owner code."""
    found, gaps = [], []
    dirs = [(repo, 0)]; count = 0; deadline = time.monotonic() + 5
    while dirs:
        _check(stop)
        if count >= MAX_DIRS or time.monotonic() >= deadline:
            gaps.append({'code': 'SCAN_LIMIT', 'path': '.'}); break
        folder, depth = dirs.pop(); count += 1
        try:
            children = list(islice(folder.iterdir(), MAX_ENTRIES_PER_DIR + 1))
            if len(children) > MAX_ENTRIES_PER_DIR:
                gaps.append({'code': 'DIRECTORY_ENTRY_LIMIT', 'path': folder.relative_to(repo).as_posix()})
                # Skip the oversized directory rather than return an arbitrary subset.
                continue
            children.sort(key=lambda p: p.name.casefold())
        except OSError:
            gaps.append({'code': 'DIRECTORY_UNREADABLE', 'path': folder.relative_to(repo).as_posix()}); continue
        for path in children:
            _check(stop)
            name = path.name
            if name.startswith('.') or name.casefold() in EXCLUDED:
                continue
            relative = path.relative_to(repo).as_posix()
            try:
                _safe(root, path)
                if path.is_dir():
                    if depth < MAX_DEPTH:
                        dirs.append((path, depth+1))
                    else:
                        gaps.append({'code': 'DEPTH_LIMIT', 'path': relative})
                    continue
                kind = {'package.json': 'npm', 'pyproject.toml': 'python', 'Cargo.toml': 'cargo', 'setup.cfg': 'setup-cfg'}.get(name)
                if name in ('VERSION', 'VERSION.txt') and depth == 0:
                    kind = 'version-file'
                if rid.lower().endswith('/koadiag') and relative == 'koa_ecosystem_diag/__init__.py':
                    kind = 'koadiag-version'
                if not kind:
                    continue
                raw = _read(root, path)
                text = raw.decode('utf-8-sig')
                rows = []
                if kind == 'npm':
                    obj = json.loads(text)
                    rows = [(kind, obj.get('name'), obj.get('version'))]
                elif kind in ('python', 'cargo'):
                    import tomllib
                    obj = tomllib.loads(text)
                    if kind == 'cargo':
                        package = obj.get('package')
                        if isinstance(package, dict):
                            rows = [(kind, package.get('name'), package.get('version'))]
                    else:
                        for label, section in [('pep621', obj.get('project')), ('poetry', obj.get('tool', {}).get('poetry'))]:
                            if isinstance(section, dict):
                                rows.append((label, section.get('name'), section.get('version')))
                elif kind == 'setup-cfg':
                    from .alignment_discovery import cfg_version
                    package, version = cfg_version(raw)
                    if package or version: rows = [(kind, package, version)]
                elif kind == 'version-file':
                    rows = [(kind, None, text.strip())]
                else:
                    for node in ast.parse(text).body:
                        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'VERSION' for t in node.targets):
                            rows.append((kind, 'koa_ecosystem_diag', node.value.value if isinstance(node.value, ast.Constant) else None))
                for label, package, version in rows:
                    version = version.strip() if isinstance(version, str) and 0 < len(version.strip()) <= 160 and not any(c.isspace() for c in version.strip()) else None
                    package = package if isinstance(package, str) and len(package) <= 180 else None
                    found.append({'key': f'{relative}#{label}', 'kind': label, 'package': package,
                                  'version': version, 'source': _source('OWNER_MANIFEST', f'{rid}:{relative}', raw)})
                    if version is None:
                        gaps.append({'code': 'VERSION_UNDECLARED', 'path': relative})
            except (OSError, ValueError, TypeError, AttributeError, ImportError, SyntaxError, RecursionError):
                gaps.append({'code': 'SOURCE_UNREADABLE_OR_UNSAFE', 'path': relative})
    return sorted(found, key=lambda row: row['key']), gaps


def observe(root, *, registry=None, stop=None, notify=None, progress=None):
    """progress(completed, total, next_repo); notify retains its A1 signature.

    A final next_repo=None means collection is done, not validation/qualification.
    """
    _check(stop)
    root = Path(root).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError('ROOT_NOT_DIRECTORY')
    folder = Path(registry).expanduser().absolute() if registry else root / REGISTRY
    entries, sources = _registry(root, folder)
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:12]
    inventory = {'format': 'koa.alignment.inventory.v1', 'run_id': run_id, 'as_of': _now(),
                 'mode': 'OBSERVATION', 'sources': sources, 'components': []}
    details = {'format': 'koa.alignment.observation-details.v1', 'run_id': run_id,
               'registry_count': len(entries), 'repositories': [], 'qualification': 'NOT_EVALUATED'}
    for index, (rid, scope, rel) in enumerate(entries):
        _check(stop)
        if notify:
            notify(index, len(entries))
        if progress:
            progress(index, len(entries), rid)
        record = {'repo_id': rid, 'scope': scope, 'gaps': [], 'packages': []}
        details['repositories'].append(record)
        git = {'revision': None, 'dirty': 'UNKNOWN', 'tracking_relation': 'UNKNOWN', 'tracking_revision': None,
               'branch': None, 'identity': 'UNKNOWN'}
        coverage = 'PARTIAL'
        try:
            repo = _safe(root, root / rel)
            if not repo.is_dir():
                coverage = 'MISSING'; record['gaps'].append({'code': 'REPO_MISSING', 'path': '.'})
            else:
                git, warnings = _git(root, repo, stop)
                identity = git.pop('_origin_id', None)
                git['identity'] = ('MATCH' if identity.casefold() == rid.casefold() else 'MISMATCH') if identity else 'UNKNOWN'
                if git['identity'] != 'MATCH':
                    warnings.append('IDENTITY_'+git['identity'])
                record['gaps'].extend({'code': code, 'path': '.'} for code in warnings)
                packages, gaps = _manifest_versions(root, repo, rid, stop)
                record['packages'] = packages; record['gaps'].extend(gaps)
                # Re-read the Git observation and source digests; not a worktree snapshot.
                after, after_gaps = _git(root, repo, stop)
                changed = (git['revision'], git['dirty'], git['tracking_revision'], git['branch']) != (after['revision'], after['dirty'], after['tracking_revision'], after['branch']) or 'HEAD_CHANGED' in after_gaps
                for package in packages:
                    try:
                        source_path = package['source']['locator'].split(':', 1)[1]
                        changed |= hashlib.sha256(_read(root, repo / source_path)).hexdigest() != package['source']['sha256']
                    except (OSError, ValueError):
                        changed = True
                if changed:
                    record['gaps'].append({'code': 'SCAN_CHANGED', 'path': '.'})
                    git['revision'] = None; git['dirty'] = 'UNKNOWN'; git['tracking_relation'] = 'UNKNOWN'
                    for package in packages:
                        package['version'] = None
                if not packages:
                    record['gaps'].append({'code': 'NO_SUPPORTED_VERSION_SOURCE', 'path': '.'})
        except (OSError, ValueError):
            coverage = 'UNKNOWN'; record['gaps'].append({'code': 'REPO_UNSAFE_OR_UNREADABLE', 'path': '.'})
        record['git'] = git; record['coverage'] = coverage
        # Repo row is independent from package rows. Do not choose one package as the repo's version.
        versions = record['packages']
        repo_version = next((p for p in versions if p['kind'] == 'koadiag-version'), None)
        if repo_version is None:
            declared = [p for p in versions if p['key'] in ('VERSION#version-file', 'VERSION.txt#version-file')]
            if len(declared) == 1: repo_version = declared[0]
            elif len(declared) > 1: record['gaps'].append({'code':'MULTIPLE_REPOSITORY_VERSION_SOURCES','path':'.'})
        def component(cid, kind, package=None):
            source = package['source'] if package else _source('GIT_HEAD', rid+':HEAD')
            local = {'version': package['version'] if package else None, 'revision': git['revision'], 'source': source}
            return {'id': cid, 'repo_id': rid, 'scope': scope, 'component_kind': kind,
                    'positions': {p: local if p == 'local' and coverage != 'MISSING' and (package or git['revision']) else None for p in POSITIONS},
                    'git_state': 'LOCAL_CHANGED' if git['dirty'] == 'DIRTY' else 'UNKNOWN',
                    'dirty': git['dirty'], 'coverage': coverage}
        inventory['components'].append(component(rid, 'repository', repo_version))
        inventory['components'].extend(component(rid+'::'+p['key'], p['kind'], p) for p in versions)
    _check(stop)
    # Verify source registry files have not changed during observation.
    for source in sources:
        if hashlib.sha256(_read(root, root / source['locator'])).hexdigest() != source['sha256']:
            raise ValueError('REGISTRY_CHANGED_DURING_SCAN')
    if notify:
        notify(len(entries), len(entries))
    if progress:
        progress(len(entries), len(entries), None)
    details['finished_at'] = _now()
    return inventory, details
