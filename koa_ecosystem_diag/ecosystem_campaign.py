"""Shared campaign planner and supervised runner for the desktop and CLI."""

from __future__ import annotations

import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
from threading import Event
import time
import uuid

from . import boundary_registry, ik_e2e, native_validations, orgo_validation_environment
from .hardware_profile import HardwareProfile
from .hub_session import ValidationCancelled, stream_process

BUDGETS = {'rapide': 120, 'intermediaire': 900, 'approfondie': 3600, 'documentaire': 600, 'developpement': 3900}
SCHEMA = 'koa.diag.ecosystem.campaign.v1'
REPORTS = Path('reports/Diagnostic-kOA-Digital-Ecosystem/campagnes')
IK_CONTRACTS = {
    ('konnaxion', 'orgo', 'governance.decision.execute/1.0.0'),
    ('orgo', 'konnaxion', 'accountability.impact.publish/1.0.0'),
}
VERDICTS = {'PASS', 'WARN', 'FAIL', 'PARTIAL', 'BLOCKED', 'SKIP', 'ERROR',
            'INFRA_ERROR', 'CONFIG_ERROR', 'CANCELLED', 'TIMEOUT'}
OWNERS = {
    'orgo': ('Orgo', 'Orgo/LevelUpDiag-Orgo', 'Orgo/Orgo', 'levelupdiag.py'),
    'konnaxion': ('Konnaxion', 'Konnaxion/KonnaxionDiag', 'Konnaxion/Konnaxion', 'kdiag.py'),
    'koali': ('Koali', 'kOA-Linux/LevelUpDiag-Koali', 'kOA-Linux/koa-linux', 'levelupdiag.py'),
    'semantik': ('SemantiK Architect', 'SemantiK_Architect/LevelUpDiag_SemantiK_Architect',
                 'SemantiK_Architect/SemantiK_Architect', 'levelupdiag.py'),
    'kristal': ('Kristal', 'Kristal/KristalDiag', 'Kristal/Kristal-Framework', 'kristaldiag.py'),
}


# Exact dependency closures reviewed in the supplied owner manifests.
REVIEWED_LEVELS = {
    'baseline': 'N00 N01 N02 N03 N04 N06',
    'database': 'N00 N01 N07 N08 N09 N11',
    'health-quick': 'N00 N01 N08 S00 S01 S02 S04',
    'backend': 'N00 N01 N02 N04 N06 N11',
    'koali-system': 'N00 N12',
    'koali-final': 'N00 N12 N14',
    'semantik': 'N00 N01 N02 N03 N04 N06 S10 S20 S30 S40 S50 S60 S70',
    'standard': 'N00 N01 N02 N03 N04 N06 S10 S20 S30 S40 S50 S60 S70 S80',
}
ORGO_SCRIPTS = {'check:architecture': 'node scripts/check-architecture.mjs',
                'test': 'npm run test -w api', 'test:pglite': 'node scripts/test-pglite.mjs'}

KRISTAL_V11 = '11.0.0-draft.4'
KRISTAL_V11_SOURCES = {
    'tools/check_contract_set.py': 'cc29fc334d17a354f6e385d3984028a0954de951e65ab2f0640bebc8b732e983',
    'tools/v11/validate_v11.py': '5b4fb2d70a2275d0262195999d85bba36393fce82ea81d69e02e6d1b7f2ea8a7',
    'tools/tests/test_v11_dictionaries.py': 'de5fff827bc2e4a75d390b35c00a7c46501261f046e55b80eb4626e3d0dde2a6',
    'tools/tests/test_v11_dik_contracts.py': '1fe908078bd4d0de37fc0a816ede99fc4ebe85a5771c50fefa285f59bc821f75',
    'tools/tests/test_v11_interop_preflight.py': '7b5f2b231cabf10a59a3720c895c5d352d500ec729468d818e568f9eeb071ac5',
    'tools/tests/test_v11_semantics.py': '1a0c822e83bb06a0e27e48fb31bb4fe3be4b40c4d1cfe90cdf3b66a49a01e7b5',
    'tools/tests/test_v11_unesco_classification.py': 'a0e3b4d6ed89564432284981a1c761c2f560ad96a1eebb6a519a4586a5de02df',
}

@dataclass(frozen=True)
class Step:
    id: str
    owner: str
    label: str
    timeout: int
    resources: tuple[str, ...] = ()
    after: tuple[str, ...] = ()
    boundaries: tuple[str, ...] = ()
    blocked: str = ''


def _steps(mode):
    deep = mode == 'approfondie'
    yield Step('transversal', 'kOADiag',
               {'rapide': 'Ports C0 et santé des services essentiels',
                'intermediaire': 'Services, contrats, frontières et traces',
                'approfondie': 'Analyse inter-applications N00 à N13'}[mode],
               {'rapide': 105, 'intermediaire': 160, 'approfondie': 2100}[mode])
    if not deep:
        yield Step('ik-preflight', 'Précontrôle IK', 'Configuration Docker et authentification IK', 60,
                   ('orgo-db', 'kx-db'))
    if mode == 'rapide':
        return
    if deep:
        yield Step('orgo', 'Orgo', 'OrgoDiag database · copie isolée et PostgreSQL jetable',
                   2400, ('orgo-db', 'orgo-repo'))
    else:
        yield Step('orgo', 'Orgo', 'OrgoDiag baseline · prérequis et hygiène', 150, ('orgo-repo',))
        for key, label in (('check:architecture', 'Architecture'), ('test', 'Tests unitaires métier'),
                           ('test:pglite', 'Intégration PGlite')):
            yield Step('orgo-' + key, 'Orgo', label, 180, ('orgo-repo',), ('orgo',))
    yield Step('konnaxion', 'Konnaxion',
               'KonnaxionDiag backend · Django, API et Celery' if deep else 'KonnaxionDiag health-quick',
               2100 if deep else 240, ('kx-db',))
    if not deep:
        yield Step('kx-contracts', 'Konnaxion', 'Contrats IK Konnaxion', 75, ('kx-db',), ('konnaxion',))
    yield Step('koali', 'Koali', 'KoaliDiag koali-final' if deep else 'KoaliDiag koali-system',
               360 if deep else 150, ('koali',))
    yield Step('semantik', 'SemantiK Architect', 'SemantiK standard' if deep else 'SemantiK semantik',
               1500 if deep else 330)
    yield Step('kristal', 'Kristal', 'Kristal · validation du Framework' if deep else 'Kristal · contrats et exemples du Framework',
               1200 if deep else 240)


def plan(tool: Path, mode: str) -> tuple[Step, ...]:
    if mode not in BUDGETS:
        raise ValueError('Niveau de validation inconnu.')
    steps = [] if mode in ('documentaire', 'developpement') else list(_steps(mode))
    for row in native_validations.entries(mode):
        steps.append(Step(row['id'], row['owner'], row['label'], row['timeout'],
                          ('native-' + row['owner'],), tuple(row['after']),
                          blocked=row.get('reason', '') if row['kind'] == 'pending' else ''))
    if mode != 'approfondie':
        return tuple(steps)

    try:
        relations = boundary_registry.read(tool)['relations']
    except (OSError, ValueError):
        relations = []
    required = [row for row in relations if row.get('required') is True]
    covered = []
    for row in required:
        source, target, contract = (str(row.get(key) or '') for key in ('source_repo', 'target_repo', 'contract'))
        identity = row['boundary_key']
        if (source.casefold(), target.casefold(), contract) in IK_CONTRACTS:
            covered.append(identity)
        else:
            steps.append(Step('boundary-' + identity, 'Parcours métier',
                              f'{source} → {target}' + (f' · {contract}' if contract else ''), 0,
                              boundaries=(identity,), blocked='Aucun parcours officiel raccordé pour cette frontière.'))
    if not required:
        steps.append(Step('boundaries', 'Parcours métier', 'Périmètre obligatoire', 0,
                          blocked='Aucune frontière obligatoire lisible dans le registre.'))
    steps.append(Step('ik-e2e', 'Parcours métier', 'Konnaxion → Orgo → Konnaxion', 360,
                      ('orgo-db', 'kx-db'), ('orgo', 'konnaxion'), tuple(covered)))
    return tuple(steps)


def _now():
    return datetime.now(timezone.utc).isoformat()


def _write_json(path, data):
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def _result(verdict, detail='', **extra):
    return {'verdict': verdict, 'detail': detail, 'source': 'execution', **extra}


def _owner_target(root, key):
    _, folder, target, entry = OWNERS[key]
    base, target_dir = root / folder, root / target
    if key == 'semantik' and not target_dir.is_dir():
        target_dir = root / 'SemantiK_Architect/SemantiK-Architect'
    return base, target_dir, base / entry


def _selection(root, folder, step_id, mode):
    deep = mode == 'approfondie'
    key = step_id.split('-', 1)[0] if step_id.startswith('orgo-') else step_id
    if key in OWNERS:
        base, target, entry = _owner_target(root, key)
        if not entry.is_file() or (key != 'koali' and not target.is_dir()):
            return None
    if step_id.startswith('orgo-'):
        npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
        return ([npm, 'run', step_id.removeprefix('orgo-')], target, (target,)) if npm else None
    if step_id == 'kx-contracts':
        _, target, _ = _owner_target(root, 'konnaxion')
        backend = target / 'backend'
        docker = shutil.which('docker')
        tests = ['-m', 'unittest', 'discover', '-s', 'konnaxion/ethikos/tests',
                 '-p', 'test_interaction_kernel_contract.py', '-v']
        executable = Path('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        for base in (backend, target):
            python = base / '.venv' / executable
            if python.is_file() and backend.is_dir():
                return [str(python), *tests], backend, (target,)
        if docker and backend.is_dir():
            return [docker, 'exec', '-w', '/app', 'konnaxion_local_django', 'python', *tests], backend, (target,)
        return None
    if key == 'kristal':
        profile = ['conform', str(target), '--profile', 'V10-Standard'] if deep else ['run-level', 'K32', str(target)]
        control = folder / 'kristal-evidence'
        return [sys.executable, str(entry), *profile, '--control-dir', str(control)], base, (control,)
    choices = {
        'orgo': 'database' if deep else 'baseline',
        'konnaxion': 'backend' if deep else 'health-quick',
        'koali': 'koali-final' if deep else 'koali-system',
        'semantik': 'standard' if deep else 'semantik',
    }
    selected = choices[key]
    if key == 'konnaxion':
        args = ['run', selected, '--target', str(target)]
    elif key == 'koali':
        return [sys.executable, str(entry), 'run', selected], base, (base, base.parent)
    else:
        args = ['--target', str(target), 'run', selected, '--jobs', '1']
    return [sys.executable, str(entry), *args], base, (base, target)


def _reviewed_command(step_id, command, cwd):
    try:
        if step_id == 'kx-contracts':
            return True
        if step_id.startswith('orgo-'):
            script = command[-1]
            package = json.loads((cwd / 'package.json').read_text(encoding='utf-8-sig'))
            if package['scripts'][script] != ORGO_SCRIPTS[script]:
                return False
            if script == 'test':
                api = json.loads((cwd / 'apps/api/package.json').read_text(encoding='utf-8-sig'))
                return api['scripts']['test'] == 'node --import tsx --test test/unit/*.test.ts'
            return True
        if step_id == 'kristal':
            data = json.loads((cwd / 'kristaldiag_manifest.json').read_text(encoding='utf-8-sig'))
            return (data.get('kristal_standard_target') == '10.0.0-draft.3.1'
                    and data.get('suite_version') == '1.0.0-alpha.4')
        name = 'kdiag_manifest.json' if step_id == 'konnaxion' else 'levelupdiag_manifest.json'
        data = json.loads((cwd / name).read_text(encoding='utf-8-sig'))
        selection = command[command.index('run') + 1]
        graph = {level['id']: level.get('depends_on', []) for level in data['levels']}
        pending = list(data['campaigns'][selection]['levels'])
        resolved = set()
        while pending:
            level = pending.pop()
            if level not in resolved:
                resolved.add(level)
                pending.extend(graph[level])
        return resolved == set(REVIEWED_LEVELS[selection].split())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def _failure_signal(line):
    """Show useful classifications without storing raw process output."""
    known = {
        'missing configuration': 'Fichier de configuration propriétaire absent.',
        'unsupported config schema': 'Schéma de configuration propriétaire incompatible.',
        'target repository root is not a directory': 'Répertoire cible absent dans la configuration du diagnostic.',
        'control_dir must be relative': 'control_dir doit être relatif au dépôt cible.',
        'control_dir escapes target_repo_root': 'control_dir sort du dépôt cible configuré.',
        'missing manifest': 'Manifeste propriétaire introuvable.',
        'unsupported manifest schema': 'Schéma du manifeste propriétaire incompatible.',
        'unknown level or campaign': 'Campagne ou niveau inconnu dans le diagnostic propriétaire.',
        'access is denied': 'Accès refusé au lancement ou à un fichier.',
        'permission denied': 'Accès refusé au lancement ou à un fichier.',
        'unable to create process': 'L’interpréteur Python local ne peut pas démarrer.',
        'no python at': 'L’interpréteur référencé par le venv est introuvable.',
        'is not running': 'Le conteneur requis ne tourne pas.',
        'no such container': 'Le conteneur requis est introuvable.',
    }
    lower = line.casefold()
    for marker, detail in known.items():
        if marker in lower:
            return detail
    match = re.search(r'\b(?:ModuleNotFoundError|ImportError|FileNotFoundError|PermissionError|JSONDecodeError|SyntaxError)\b', line)
    if match:
        extra = re.search(r"No module named '([A-Za-z0-9_.-]{1,120})'", line)
        return match[0] + (f' · module {extra[1]}' if extra else '')
    if line.startswith('LevelUpDiag error:'):
        return 'Le lanceur LevelUpDiag a signalé une erreur avant le rapport.'
    return ''


def _owner_report(candidate, bases, started):
    if candidate is None:
        return None, None
    # Only reports in paths owned by this command may be linked in the campaign.
    path = Path(candidate)
    if not path.is_absolute():
        path = bases[0] / path
    if path.is_symlink():
        return None, None
    path = path.resolve()
    if not any(path.is_relative_to(root.resolve()) for root in bases):
        return None, None
    if path.is_dir():
        path = path / 'summary.json'
    try:
        if path.name != 'summary.json' or path.is_symlink():
            return None, None
        info = path.stat()
        if info.st_size > 2_000_000 or info.st_mtime < started - 2:
            return None, None
        raw = path.read_bytes()
        report = json.loads(raw.decode('utf-8-sig'))
        verdict = report.get('verdict')
        if verdict in VERDICTS:
            levels = report.get('levels', [])
            non_pass = [{'id': row['id'], 'verdict': row['verdict']} for row in levels[:100]
                        if isinstance(row, dict) and row.get('verdict') in VERDICTS - {'PASS', 'SKIP'}
                        and isinstance(row.get('id'), str) and re.fullmatch(r'[A-Z][0-9A-Z]{1,9}', row['id'])]
            return verdict, {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(),
                             'non_pass_levels': non_pass}
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        pass
    return None, None


def _kristal_versions(target):
    versions = []
    for name in ('release.json', 'contract-set.json'):
        path = target / 'contracts' / name
        version = json.loads(path.read_text(encoding='utf-8-sig')).get('version') if path.is_file() else None
        versions.append(version)
    return tuple(versions)


def _run_kristal_v11(target, folder, versions, mode, activity):
    if versions != (KRISTAL_V11, KRISTAL_V11):
        return _result('BLOCKED', f'Les déclarations Kristal doivent correspondre au profil vérifié {KRISTAL_V11}.')
    deep = mode == 'approfondie'
    tests = tuple(name for name in KRISTAL_V11_SOURCES if name.startswith('tools/tests/'))
    paths = ('tools/check_contract_set.py', 'tools/v11/validate_v11.py')
    if deep:
        discovered = {path.relative_to(target).as_posix()
                      for path in (target / 'tools/tests').glob('test_v11_*.py')}
        if discovered != set(tests):
            return _result('BLOCKED', 'La sélection des tests v11 a changé dans le Framework.')
        paths += tests
    for name in paths:
        file = target / name
        if (not file.is_file() or not file.resolve().is_relative_to(target.resolve())
                or hashlib.sha256(file.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != KRISTAL_V11_SOURCES[name]):
            return _result('BLOCKED', f'Le contrôle natif vérifié est absent ou différent · {name}.')

    executable = target / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    python = str(executable) if executable.is_file() else sys.executable
    semantic_pass = 'Kristal v11 draft.3 semantic profile: PASS (local fixture/integrity only)'
    commands = [
        ('Contrats', [paths[0]], 'contract set: PASS'),
        ('Schémas et exemples v11', [paths[1]], semantic_pass),
    ]
    if deep:
        commands.append(('Tests natifs v11', ['-m', 'unittest', 'discover', '-s', 'tools/tests',
                                               '-p', 'test_v11_*.py', '-v'], None))

    checks = []
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    for label, args, marker in commands:
        activity(f'Kristal Framework · {label}')
        process = subprocess.run([python, *args], cwd=target, env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
        diagnostics = list(dict.fromkeys(filter(None, map(_failure_signal, process.stdout.splitlines()))))[:5]
        count = re.search(r'^Ran ([1-9][0-9]*) tests? in ', process.stdout, re.MULTILINE)
        confirmed = marker in process.stdout.splitlines() if marker else bool(count)
        verdict = 'FAIL' if process.returncode else 'PASS' if confirmed else 'PARTIAL'
        if process.returncode and any(line.startswith(('ModuleNotFoundError', 'ImportError')) for line in diagnostics):
            verdict = 'BLOCKED'
        checks.append({'label': label, 'arguments': args, 'verdict': verdict,
                       'exit_code': process.returncode, 'tests': int(count[1]) if count else None,
                       'diagnostics': diagnostics})
    verdicts = {check['verdict'] for check in checks}
    verdict = next(status for status in ('FAIL', 'BLOCKED', 'PARTIAL', 'PASS') if status in verdicts)
    path = folder / 'kristal-v11.json'
    _write_json(path, {'schema': 'koa.diag.kristal-reference.v1', 'verdict': verdict, 'version': KRISTAL_V11,
                       'scope': 'framework_reference', 'target': str(target), 'checks': checks})
    detail = 'Validation native du Framework Kristal v11.'
    if verdict == 'BLOCKED':
        detail += ' Vérifier les dépendances locales de requirements-dev.txt.'
    return _result(verdict, detail, report={'path': str(path),
                   'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})

def _run_owner(root, folder, step_id, mode, activity):
    if step_id == 'kristal':
        _, target, _ = _owner_target(root, step_id)
        versions = _kristal_versions(target)
        if any(isinstance(version, str) and version.startswith('11.') for version in versions):
            return _run_kristal_v11(target, folder, versions, mode, activity)
    launch = _selection(root, folder, step_id, mode)
    if launch is None:
        return _result('BLOCKED', 'Dépôt, commande ou dépendance locale introuvable.')
    command, cwd, bases = launch
    if not _reviewed_command(step_id, command, cwd):
        return _result('BLOCKED', 'La sélection locale diffère du périmètre vérifié dans les snapshots.')
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    if mode == 'approfondie' and step_id == 'orgo':
        _, source, _ = _owner_target(root, 'orgo')
        try:
            target, url = orgo_validation_environment.prepare(source, folder, activity)
        except RuntimeError as error:
            return _result('BLOCKED', str(error))
        except subprocess.TimeoutExpired:
            return _result('TIMEOUT', 'Préparation de la copie ou de la base Orgo trop longue.')
        command[command.index('--target') + 1] = str(target)
        env.update(DATABASE_URL=url, TEST_DATABASE_URL=url)

    candidate = None
    counts = {}
    unittest_row = {'kind': 'unittest'}
    unittest_output = {'counts': counts, 'ok': False, 'failed': False}
    diagnostics = []
    last = 0.0
    started = time.time()
    with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:
        for raw in iter(lambda: process.stdout.readline(8192), b''):
            line = raw.decode('utf-8', errors='replace').strip()
            signal = _failure_signal(line)
            if signal and signal not in diagnostics and len(diagnostics) < 5:
                diagnostics.append(signal)
            for marker in ('Report: ', 'Evidence: '):
                if marker in line and len(line) < 1024:
                    candidate = line.split(marker, 1)[1].strip()
            match = re.fullmatch(r'[ℹ#]\s+(tests|pass|fail|cancelled|skipped)\s+(\d+)', line)
            if match:
                counts[match[1]] = int(match[2])
            if step_id == 'kx-contracts':
                native_validations._parse(unittest_row, line, unittest_output)
            else:
                match = re.fullmatch(r'Ran (\d+) tests? in .*', line)
                if match:
                    counts['tests'] = int(match[1])
            if time.monotonic() - last >= 3:
                activity('Le diagnostic propriétaire a produit une sortie.')
                last = time.monotonic()
        exit_code = process.wait()

    if step_id.startswith('orgo-') or step_id == 'kx-contracts':
        if exit_code:
            launched = step_id == 'orgo-check:architecture' or bool(counts.get('tests'))
            detail = 'La commande propriétaire a échoué.' if launched else 'Les tests n’ont pas démarré.'
            return _result('FAIL' if launched else 'ERROR', detail, exit_code=exit_code,
                           counts=counts, diagnostics=diagnostics)
        if step_id == 'kx-contracts':
            # Ran N tests also includes skipped cases and expected failures.
            return native_validations._interpret(unittest_row, exit_code, unittest_output)
        if step_id in ('orgo-test', 'orgo-test:pglite') and (
            not counts.get('tests') or not counts.get('pass')
        ):
            return _result('PARTIAL', 'Aucun test réussi ne peut être confirmé dans la sortie.',
                           exit_code=exit_code, counts=counts)
        if counts.get('fail') or counts.get('cancelled'):
            return _result('FAIL', 'La sortie indique un échec ou une annulation.', exit_code=exit_code, counts=counts)
        return _result('PASS', 'Commande officielle terminée.', exit_code=exit_code, counts=counts)

    verdict, report = _owner_report(candidate, bases, started)
    if verdict is None:
        detail = diagnostics[0] if diagnostics else 'Résumé propriétaire absent ou invalide.'
        return _result('ERROR' if exit_code else 'PARTIAL', detail,
                       exit_code=exit_code, diagnostics=diagnostics)
    if exit_code and verdict == 'PASS':
        verdict = 'ERROR'
    return _result(verdict, 'Verdict du diagnostic propriétaire.', exit_code=exit_code, report=report)


def _run_transversal(tool, root, mode, activity):
    from . import validation_hub

    result = validation_hub.validate(root, mode=mode, tool=tool, progress=lambda _: activity('Analyse transversale en cours.'))
    if mode == 'rapide':
        essentials = [row for row in result['services'] if row['id'] in validation_hub.ESSENTIALS]
        health = [validation_hub.health_probe(row, timeout=0.75) for row in essentials if row.get('tcp')]
        result['health'] = health
        result['summary'] = validation_hub.summarize(
            {'services': result['services']}, result['links'], health, mode)
    report_dir = validation_hub.save_report(result, tool / REPORTS.parent / 'validations')
    summary = result['summary']
    verdict = {'ECART': 'FAIL', 'PARTIEL': 'PARTIAL', 'CONDITIONNEL': 'PASS'}[summary['verdict']]
    if verdict == 'PASS' and mode == 'rapide' and (
        len(essentials) != len(validation_hub.ESSENTIALS) or len(health) != len(essentials)
        or any(row['status'] != 'HTTP_OK' for row in health)
    ):
        verdict = 'PARTIAL'
    health_issues = [dict(id=row['id'], status=row['status'], http_code=row.get('http_code'))
                     for row in result['health'] if row['status'] in ('HTTP_NON_OK', 'ERREUR_HTTP')]
    missing = summary['services_essentiels_indisponibles']
    return _result(verdict, 'Ports, santé et couverture inter-applications.',
                   report={'path': str(report_dir / 'validation.json')}, coverage=summary,
                   health_issues=health_issues, missing_essentials=missing)


def _worker(tool, root, folder, step_id, mode, world, authorized, activity):
    if step_id.startswith('native-'):
        return native_validations.run(root, folder, step_id, mode, activity)
    if step_id == 'transversal':
        return _run_transversal(tool, root, mode, activity)
    if step_id == 'ik-preflight':
        try:
            ports = ik_e2e._ports(root)
            if ports != {'orgo-api': 21111, 'konnaxion-api': 21131}:
                raise ValueError()
            checks = ik_e2e.runtime_checks(root, shutil.which('docker'), ports)
        except (OSError, ValueError, KeyError, TypeError):
            return _result('BLOCKED', 'Registre C0 absent, invalide ou différent des routes IK supportées.')
        verdict = 'PASS' if all(item['status'] == 'PASS' for item in checks) else 'BLOCKED'
        return _result(verdict, 'Précontrôle technique, sans transaction.', checks=checks)
    if step_id == 'ik-e2e':
        if not authorized:
            return _result('BLOCKED', 'World et autorisation nécessaires pour les écritures du parcours de test.')
        try:
            result = ik_e2e.run_e2e(root, tool, world_key=world, confirmation=ik_e2e.CONFIRM_PHRASE,
                                    progress=activity)
        except PermissionError as error:
            return _result('BLOCKED', str(error))
        verdict = result['verdict']
        if verdict == 'PASS' and result['observations']['status'] != 'METADONNEES_PRESENTES':
            verdict = 'PARTIAL'
        return _result(verdict, result['details'], world_key=world,
                       report={'path': result['report_path']}, observations=result['observations'])
    return _run_owner(root, folder, step_id, mode, activity)


def _execute(python, tool, root, folder, step, mode, world, authorized, timeout, cancel, notify):
    if mode != 'approfondie' or step.id != 'orgo':
        return _execute_worker(python, tool, root, folder, step, mode, world, authorized, timeout, cancel, notify)
    try:
        result = _execute_worker(python, tool, root, folder, step, mode, world, authorized, timeout, cancel, notify)
    finally:
        warnings = orgo_validation_environment.cleanup(folder)
    if warnings:
        result['cleanup_warnings'] = warnings
        result['detail'] += ' ' + ' '.join(warnings)
    return result


def _execute_worker(python, tool, root, folder, step, mode, world, authorized, timeout, cancel, notify):
    result = None

    def receive(line):
        nonlocal result
        if line.startswith('CAMPAGNE='):
            kind, payload = json.loads(line.removeprefix('CAMPAGNE='))
            if kind == 'done':
                result = payload
            elif kind == 'activity':
                notify('activity', step.id, payload)

    tick = max(0.01, timeout)
    try:
        code = stream_process(
            [str(python), '-u', '-m', __spec__.name, '_worker', str(root), str(folder),
             step.id, mode, world, 'yes' if authorized else 'no'],
            tool, receive, timeout=tick, cancel=cancel, owned=True)
        if code == 0 and result is not None:
            return result
        return _result('ERROR', 'Le processus isolé a terminé sans rapport.', exit_code=code)
    except ValidationCancelled:
        return _result('CANCELLED', 'Processus arrêté par la campagne.')
    except subprocess.TimeoutExpired:
        return _result('TIMEOUT', 'Budget du contrôle dépassé.')
    except (OSError, ValueError, RuntimeError):
        return _result('ERROR', 'Le processus isolé ou son rapport est indisponible.')


def _coverage(steps, results):
    """Keep pending obligations in the verdict and expose executable coverage."""
    blocked = [step.id for step in steps if step.blocked]
    executable = [step.id for step in steps if not step.blocked]
    passed = [key for key in executable if results.get(key, {}).get("verdict") == "PASS"]
    return {"planned": len(steps), "pending_by_design": blocked,
            "executable": len(executable), "passed_executable": len(passed),
            "executable_not_passed": [key for key in executable if key not in passed],
            "missing_results": [step.id for step in steps if step.id not in results],
            "global_certified": False}


def coverage_label(summary):
    coverage = summary.get("execution_coverage")
    if not isinstance(coverage, dict):
        return ""
    return (f" · {coverage.get('passed_executable', '?')}/{coverage.get('executable', '?')} contrôles exécutables réussis"
            f" · {len(coverage.get('pending_by_design') or [])} en attente au plan")


def _campaign_verdict(results):
    verdicts = {row['verdict'] for row in results.values()}
    if 'FAIL' in verdicts:
        return 'FAIL'
    return 'PASS' if verdicts == {'PASS'} else 'PARTIAL'


def _run(tool, root, mode, *, world='', authorized=False, python=None, cancel=None,
        notify=None, execute=None, budget=None):
    tool, root = Path(tool).resolve(), Path(root).resolve()
    if not root.is_dir():
        raise ValueError('Racine kOA introuvable.')
    steps = plan(tool, mode)
    ids = {step.id for step in steps}
    if not ids or len(ids) != len(steps) or any(set(step.after) - ids for step in steps):
        raise ValueError('Plan vide, dupliqué ou dépendance manquante.')
    cancel = cancel if cancel is not None else Event()
    notify = notify if notify is not None else lambda *_: None
    execute = execute if execute is not None else _execute
    budget = BUDGETS[mode] if budget is None else budget
    if budget <= 0:
        raise ValueError('Budget de campagne invalide.')
    started = time.monotonic()
    deadline = started + budget
    folder = tool / REPORTS / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8])
    folder.mkdir(parents=True)
    hardware = HardwareProfile(root, folder)
    pending = {step.id: step for step in steps}
    active, results, start_times = {}, {}, {}
    summary = {'schema': SCHEMA, 'mode': mode, 'started_at_utc': _now(), 'root': str(root),
               'budget_seconds': budget, 'plan': [asdict(step) for step in steps],
               'verdict': 'IN_PROGRESS', 'results': results}

    def save():
        summary['hardware'] = hardware.report()
        summary['execution_coverage'] = _coverage(steps, results)
        _write_json(folder / 'summary.json', summary)

    def finish(step, result):
        elapsed = round(time.monotonic() - start_times[step.id], 2) if step.id in start_times else 0
        if (not isinstance(result, dict) or not isinstance(result.get('verdict'), str)
                or result['verdict'] not in VERDICTS):
            result = _result('ERROR', 'Résultat du contrôle absent ou verdict invalide.')
        result = dict(result, elapsed_seconds=elapsed, finished_at_utc=_now())
        results[step.id] = result
        save()
        notify('done', step.id, result)

    save()
    with ThreadPoolExecutor(max_workers=3) as pool:
        while pending or active:
            hardware.sample()
            remaining = deadline - time.monotonic()
            busy = {resource for step in active.values() for resource in step.resources}
            for step in list(pending.values()):
                if cancel.is_set() or remaining <= 0 or step.blocked:
                    pending.pop(step.id)
                    verdict = 'CANCELLED' if cancel.is_set() else 'TIMEOUT' if remaining <= 0 else 'BLOCKED'
                    finish(step, _result(verdict, step.blocked or 'Contrôle non démarré.'))
                    continue
                if len(active) == 3 or set(step.resources) & busy or any(key not in results for key in step.after):
                    continue
                pending.pop(step.id)
                # The live E2E has its own stronger preflight. A baseline warning is not a dependency failure.
                if step.id != 'ik-e2e' and any(results[key]['verdict'] not in (('PASS',) if step.id.startswith('native-') else ('PASS', 'WARN', 'PARTIAL'))
                                               for key in step.after):
                    finish(step, _result('BLOCKED', 'Un contrôle préalable a échoué.'))
                    continue
                start_times[step.id] = time.monotonic()
                notify('start', step.id, step.label)
                future = pool.submit(execute, python or sys.executable, tool, root, folder, step,
                                     mode, world, authorized, min(step.timeout, remaining - 0.01), cancel, notify)
                active[future] = step
                busy.update(step.resources)
            if not active:
                if pending and not any(set(step.after) <= results.keys() for step in pending.values()):
                    for key in list(pending):
                        finish(pending.pop(key), _result('CONFIG_ERROR', 'Dépendances cycliques.'))
                continue
            for future in wait(active, timeout=0.2, return_when=FIRST_COMPLETED).done:
                step = active.pop(future)
                try:
                    result = future.result()
                except Exception:
                    result = _result('ERROR', 'Le contrôle a rencontré une erreur interne.')
                finish(step, result)

    hardware.sample(force=True)
    summary['ended_at_utc'] = _now()
    summary['elapsed_seconds'] = round(time.monotonic() - started, 2)
    by_owner = {}
    for step in steps:
        by_owner.setdefault(step.owner, {})[step.id] = results[step.id]
    summary['owners'] = {owner: _campaign_verdict(rows) for owner, rows in by_owner.items()}
    summary['verdict'] = _campaign_verdict(results)
    save()
    if mode in ('developpement', 'documentaire'):
        native_validations.write_diagnostic_log(folder, summary)
    return summary, folder / 'summary.json'


@contextmanager
def _execution_lock(tool):
    directory = tool / REPORTS
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'execution.lock').open('a+b') as lock:
        lock.seek(0, os.SEEK_END)
        if lock.tell() == 0:
            lock.write(b'0')
            lock.flush()
        lock.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError('Une autre campagne kOADiag utilise déjà ce dossier.') from error
        yield
    # Closing the handle releases the lock, including after an interrupted process.


def run(tool, root, mode, **options):
    tool = Path(tool).resolve()
    with _execution_lock(tool):
        return _run(tool, root, mode, **options)


def describe(tool, root, mode, step_id):
    if step_id.startswith('native-'):
        return native_validations.describe(root, step_id)
    if step_id == 'transversal':
        return 'Contrôles kOADiag en lecture seule.'
    if step_id == 'ik-preflight':
        return 'Inspection Docker, routes C0 et authentification du jeton local.'
    if step_id == 'ik-e2e':
        return (str(root / ik_e2e.OFFICIAL_SCRIPT) + '\nWorld, attestation, pile de test et jeton local requis.')
    if step_id in OWNERS or step_id.startswith('orgo-') or step_id == 'kx-contracts':
        launch = _selection(root, tool / REPORTS, step_id, mode)
        if launch:
            return subprocess.list2cmdline([str(part) for part in launch[0]])
        return 'Dépôt, commande ou dépendance locale à vérifier.'
    return ''


def history(tool):
    for path in sorted((Path(tool) / REPORTS).glob('*/summary.json'), reverse=True)[:100]:
        try:
            if path.stat().st_size <= 2_000_000:
                summary = json.loads(path.read_text(encoding='utf-8'))
                if summary.get('schema') == SCHEMA:
                    yield path, summary
        except (OSError, ValueError, AttributeError):
            continue


def cli(argv=None):
    parser = argparse.ArgumentParser(description='Campagne kOADiag')
    parser.add_argument('mode', choices=BUDGETS)
    parser.add_argument('--root', default=r'C:\mycode')
    parser.add_argument('--plan', action='store_true')
    parser.add_argument('--world', default='')
    parser.add_argument('--confirm-e2e', choices=[ik_e2e.CONFIRM_PHRASE])
    args = parser.parse_args(argv)
    tool = Path(__file__).resolve().parents[1]
    if args.plan:
        root = Path(args.root).resolve()
        entries = [dict(asdict(step), action=describe(tool, root, args.mode, step.id))
                   for step in plan(tool, args.mode)]
        print(json.dumps(entries, ensure_ascii=False, indent=2))
        return 0
    cancel = Event()
    previous = signal.signal(signal.SIGINT, lambda *_: cancel.set())
    try:
        summary, report = run(tool, args.root, args.mode, world=args.world,
                              authorized=args.confirm_e2e is not None, cancel=cancel,
                              notify=lambda kind, key, data: print(f'{kind} {key}', flush=True))
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    finally:
        signal.signal(signal.SIGINT, previous)
    print(f"{summary['verdict']}{coverage_label(summary)} · {report}")
    if args.mode in ('developpement', 'documentaire'):
        print(f"DIAGNOSTIC_LOG={report.parent / 'diagnostic-developpement.txt'}")
    return {'PASS': 0, 'PARTIAL': 10, 'FAIL': 20}[summary['verdict']]


def _worker_cli(argv):
    if sys.stdin.buffer.readline().strip() != b'START':
        return 2
    root, folder, step_id, mode, world, authorized = argv
    tool = Path(__file__).resolve().parents[1]

    def emit(kind, result):
        print('CAMPAGNE=' + json.dumps([kind, result]), flush=True)

    try:
        result = _worker(tool, Path(root), Path(folder), step_id, mode, world, authorized == 'yes',
                         lambda detail: emit('activity', detail))
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        result = _result('ERROR', f'Contrôle interrompu ({type(error).__name__}).')
    emit('done', result)
    return 0


if __name__ == '__main__':
    args = sys.argv[1:]
    raise SystemExit(_worker_cli(args[1:]) if args and args[0] == '_worker' else cli(args))
