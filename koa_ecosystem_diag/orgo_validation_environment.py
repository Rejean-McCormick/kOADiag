"""Disposable source and PostgreSQL environment for OrgoDiag's database campaign."""
from __future__ import annotations

import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time

SOURCE_DIR = '.orgo-validation'
LABEL = 'org.koa.diag.orgo-validation'
DATABASE = 'orgo_validation'


def _command(args, cwd, *, env=None, timeout=30):
    return subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout)


def _container_name(folder: Path) -> str:
    name = folder.name
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', name):
        raise ValueError('Identifiant de campagne invalide pour PostgreSQL.')
    return f'koadiag-orgo-{name.lower()}'


def _copy_source(source, target):
    inventory = _command(['git', 'ls-files', '--cached', '-z'], source)
    if inventory.returncode or not inventory.stdout or not inventory.stdout.endswith(b'\0'):
        raise RuntimeError('Inventaire Git Orgo indisponible.')
    target.mkdir()
    for name in set(inventory.stdout.split(b'\0')) - {b''}:
        relative = Path(os.fsdecode(name))
        leaf = relative.name.casefold()
        if (relative.is_absolute() or '..' in relative.parts or
                leaf == '.env' or leaf.startswith('.env.') or leaf.endswith(('.pem', '.key', '.pfx')) or
                any(p.casefold() in {'.git', 'node_modules', '.next', '.levelupdiag'} for p in relative.parts)):
            continue
        origin = source / relative
        if not origin.is_file() or origin.is_symlink() or not origin.resolve().is_relative_to(source):
            continue
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, dest)
    if not (target / 'package-lock.json').is_file():
        raise RuntimeError('Le verrou npm Orgo est absent de la copie.')


def prepare(source: Path, folder: Path, activity) -> tuple[Path, str]:
    docker = shutil.which('docker')
    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
    if not docker or not npm:
        raise RuntimeError('Docker et npm sont requis pour Orgo Approfondie.')
    target = folder / SOURCE_DIR
    activity('Copie isolée des sources Orgo suivies par Git.')
    _copy_source(source.resolve(), target)

    activity('Installation des dépendances npm dans la copie Orgo.')
    setup_env = {key: value for key, value in os.environ.items()
                 if key.upper() not in {'DATABASE_URL', 'TEST_DATABASE_URL'}}
    if _command([npm, 'ci', '--no-audit', '--no-fund'], target, env=setup_env, timeout=360).returncode:
        raise RuntimeError('npm ci a échoué dans la copie Orgo.')

    activity('Préparation du PostgreSQL jetable Orgo.')
    name = _container_name(folder)
    password = secrets.token_hex(24)
    docker_env = dict(os.environ, POSTGRES_PASSWORD=password)
    command = [docker, 'run', '--detach', '--rm', '--pull=never', '--name', name,
               '--label', f'{LABEL}={folder.name}', '-p', '127.0.0.1::5432',
               '-e', f'POSTGRES_USER={DATABASE}', '-e', f'POSTGRES_DB={DATABASE}',
               '-e', 'POSTGRES_PASSWORD', 'postgres:16']
    if _command(command, target, env=docker_env, timeout=60).returncode:
        raise RuntimeError('Démarrage de PostgreSQL jetable impossible. Vérifier Docker et l’image locale postgres:16.')
    mapping = _command([docker, 'port', name, '5432/tcp'], target)
    bound = re.fullmatch(r'127\.0\.0\.1:([1-9][0-9]{0,4})', mapping.stdout.decode('ascii', 'replace').strip())
    if mapping.returncode or not bound or int(bound[1]) > 65535:
        raise RuntimeError('Publication locale de PostgreSQL jetable non confirmée.')
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        ready = _command([docker, 'exec', name, 'pg_isready', '-q', '-h', '127.0.0.1',
                          '-U', DATABASE, '-d', DATABASE], target, timeout=5)
        if not ready.returncode:
            return target, f'postgresql://{DATABASE}:{password}@127.0.0.1:{bound[1]}/{DATABASE}?connection_limit=5'
        time.sleep(1)
    raise RuntimeError('Le PostgreSQL jetable Orgo ne répond pas.')


def cleanup(folder: Path) -> list[str]:
    """Run outside the worker so cancellation and timeouts also clean up."""
    warnings = []
    docker = shutil.which('docker')
    if docker and (folder / SOURCE_DIR).exists():
        try:
            containers = _command([docker, 'ps', '-aq',
                                   '--filter', f'name=^/{_container_name(folder)}$',
                                   '--filter', f'label={LABEL}={folder.name}'], folder, timeout=8)
            ids = containers.stdout.split()
            if containers.returncode or any(not re.fullmatch(rb'[0-9a-f]{12,64}', item) for item in ids):
                warnings.append('Impossible de confirmer l’état du conteneur PostgreSQL jetable Orgo.')
            elif ids:
                command = [docker, 'stop', '--time', '3', *(item.decode('ascii') for item in ids)]
                if _command(command, folder, timeout=10).returncode:
                    warnings.append('Nettoyage du conteneur PostgreSQL jetable Orgo à vérifier.')
        except (OSError, ValueError, subprocess.TimeoutExpired):
            warnings.append('Nettoyage du conteneur PostgreSQL jetable Orgo à vérifier.')
    try:
        shutil.rmtree(folder / SOURCE_DIR)
    except FileNotFoundError:
        pass
    except OSError:
        warnings.append('Nettoyage de la copie temporaire Orgo à vérifier.')
    return warnings
