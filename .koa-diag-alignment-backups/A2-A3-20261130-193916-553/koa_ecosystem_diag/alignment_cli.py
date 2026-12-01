"""A1 observation command, intentionally separate from native campaigns."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from .version_inventory import observe, Cancelled


def validate(inventory):
    from jsonschema import Draft202012Validator, FormatChecker
    schema = json.loads((Path(__file__).parent / 'schemas/alignment-inventory.v1.schema.json').read_text(encoding='utf-8'))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(inventory)
    ids = [r['id'] for r in inventory['components']]
    if len(ids) != len(set(ids)):
        raise ValueError('DUPLICATE_COMPONENT_ID')


def save(inventory, details, base):
    """Explicit local export; no latest pointer, no overwrite, no Audit export."""
    validate(inventory)
    if inventory['run_id'] != details['run_id']:
        raise ValueError('RUN_ID_MISMATCH')
    import re
    if not re.fullmatch(r'[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}', inventory['run_id']):
        raise ValueError('INVALID_RUN_ID')
    base = Path(base).expanduser().resolve()
    base.mkdir(parents=True, exist_ok=True)
    target = base / inventory['run_id']
    if target.exists():
        raise FileExistsError('RUN_ALREADY_EXISTS')
    staging = Path(tempfile.mkdtemp(prefix='.alignment-', dir=base))
    try:
        digests = {}
        for name, obj in [('inventory.json', inventory), ('observation-details.json', details)]:
            raw = (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
            (staging / name).write_bytes(raw)
            digests[name] = hashlib.sha256(raw).hexdigest()
        (staging / 'SHA256SUMS.json').write_text(json.dumps(digests, indent=2)+'\n', encoding='utf-8')
        if target.exists():
            raise FileExistsError('RUN_ALREADY_EXISTS')
        os.rename(staging, target)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return target


def cli(argv=None):
    parser = argparse.ArgumentParser(prog='alignment', description='A1 — local version observation only')
    parser.add_argument('action', choices=['observe'])
    parser.add_argument('--root', default=r'C:\mycode')
    parser.add_argument('--registry', help='Registry directory inside --root')
    parser.add_argument('--out', help='Explicit private output directory; creates a new run folder')
    parser.add_argument('--json', action='store_true', help='JSON inventory on stdout')
    args = parser.parse_args(argv)
    try:
        inventory, details = observe(args.root, registry=args.registry)
        validate(inventory)
        if args.out:
            path = save(inventory, details, args.out)
            print('ALIGNMENT_OBSERVATION='+str(path), file=sys.stderr)
        if args.json:
            print(json.dumps(inventory, ensure_ascii=True, indent=2))
        else:
            print('OBSERVATION ONLY — NOT QUALIFIED | '+inventory['as_of'])
            print('REPOSITORY | COMPONENT | LOCAL VERSION | GIT | COVERAGE')
            for row in inventory['components']:
                local = row['positions']['local'] or {}
                print(' | '.join([row['repo_id'], row['id'], local.get('version') or 'UNKNOWN', row['dirty'], row['coverage']]))
            print('REGISTRY_COUNT='+str(details['registry_count']))
            print('Remote, release, target and qualified positions are UNKNOWN in A1.')
        return 10  # compatibility/proofs are not evaluated in A1
    except (KeyboardInterrupt, Cancelled):
        return 130
    except Exception as exc:
        print('ALIGNMENT_ERROR: '+type(exc).__name__, file=sys.stderr)
        return 20
