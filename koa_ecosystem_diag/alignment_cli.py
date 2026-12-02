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


def save(inventory, details, base, *, analysis=None):
    """Explicit local export; no latest pointer, no overwrite, no Audit export."""
    validate(inventory)
    if analysis is not None:
        validate_analysis(inventory, *analysis)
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
        objects=[('inventory.json', inventory), ('observation-details.json', details)]
        if analysis is not None:
            objects.extend(zip(('dependencies.json','report.json','alignment-details.json'),analysis))
        for name, obj in objects:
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


def validate_analysis(inventory, dependencies, report, extra):
    from jsonschema import Draft202012Validator, FormatChecker
    from .alignment_analysis import digest
    for name, obj in [('dependencies',dependencies),('report',report)]:
        schema=json.loads((Path(__file__).parent / f'schemas/alignment-{name}.v1.schema.json').read_text(encoding='utf-8'))
        Draft202012Validator(schema,format_checker=FormatChecker()).validate(obj)
    if any(x['run_id']!=inventory['run_id'] for x in (dependencies,report,extra)):
        raise ValueError('ANALYSIS_RUN_MISMATCH')
    if report['inventory_sha256']!=digest(inventory) or report['dependencies_sha256']!=digest(dependencies):
        raise ValueError('ANALYSIS_DIGEST_MISMATCH')
    ids={r['id'] for r in inventory['components']}; edges=dependencies['edges']; eids={e['edge_id'] for e in edges}
    if len(eids)!=len(edges) or any(e['consumer'] not in ids or e['provider'] not in ids or (e['review']!='APPROVED' and e['required'] is not None) for e in edges):
        raise ValueError('INVALID_EDGE')
    if len(report['results'])!=len(eids) or {r['edge_id'] for r in report['results']}!=eids or set(extra['observations'])!=eids:
        raise ValueError('INVALID_RESULTS')
    if report['coverage']!='PARTIAL' or any(r['status']=='ALIGNED' or r['evidence'] for r in report['results']):
        raise ValueError('QUALIFICATION_NOT_SUPPORTED')
    done=set(); repositories={r['repo_id'] for r in inventory['components']}
    for a in report['actions']:
        if a['id'] in done or not set(a['edge_ids'])<=eids or not set(a['depends_on'])<=done or a['owner'] not in repositories:
            raise ValueError('INVALID_ACTION_ORDER')
        done.add(a['id'])


def history_cli(argv):
    from .alignment_history import history_directory, list_runs, load_run, compare, simulate, create_baseline, csv_export
    parser=argparse.ArgumentParser(prog='alignment '+argv[0])
    action=argv[0]
    parser.add_argument('--root',default=r'C:\mycode')
    if action=='compare':
        parser.add_argument('--before',required=True); parser.add_argument('--after',required=True)
    elif action!='history':
        parser.add_argument('--run',required=True)
    if action=='simulate':
        parser.add_argument('--component',required=True); parser.add_argument('--version')
    if action=='baseline': parser.add_argument('--label',required=True)
    if action=='csv': parser.add_argument('--out',required=True)
    args=parser.parse_args(argv[1:])
    try:
        base=history_directory(args.root)
        if action=='history': value={'directory':str(base),'runs':[p.name for p in list_runs(base)]}
        elif action=='compare': value=compare(load_run(args.before),load_run(args.after))
        elif action=='simulate': value=simulate(*load_run(args.run),args.component,args.version)
        elif action=='baseline': value={'candidate':str(create_baseline(base,args.run,args.label))}
        else: value={'csv':str(csv_export(args.out,*load_run(args.run)))}
        print(json.dumps(value,ensure_ascii=True,indent=2)); return 10
    except Exception as exc:
        print('ALIGNMENT_ERROR: '+type(exc).__name__,file=sys.stderr); return 20


def cli(argv=None):
    argv=list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ('mandates','review-catalog','proof-requests','assess-proofs','review-scope','audit-export','audit-check'):
        from .alignment_release_cli import release_cli
        return release_cli(argv)
    if argv and argv[0] in ('history','compare','simulate','baseline','csv'):
        return history_cli(argv)
    parser = argparse.ArgumentParser(prog='alignment', description='Local version observation and candidate dependency analysis')
    parser.add_argument('action', choices=['observe','analyze'])
    parser.add_argument('--root', default=r'C:\mycode')
    parser.add_argument('--registry', help='Registry directory inside --root')
    parser.add_argument('--out', help='Explicit private output directory; creates a new run folder')
    parser.add_argument('--reference', help='Previous private observation run directory (analyze only)')
    parser.add_argument('--json', action='store_true', help='JSON inventory on stdout')
    parser.add_argument('--archive',action='store_true',help='Store analyzed observation in private local history; use latest archived reference by default')
    args = parser.parse_args(argv)
    try:
        inventory, details = observe(args.root, registry=args.registry)
        validate(inventory)
        analysis=None
        if args.action=='analyze':
            from .alignment_analysis import analyse, load_reference
            from .alignment_history import history_directory, latest_reference, archive, load_run
            if args.reference:
                rr,aa=load_run(args.reference); reference=(*rr,aa[2] if aa else None)
            else: reference=latest_reference(history_directory(args.root)) if args.archive else None
            analysis=analyse(args.root,inventory,details,registry=args.registry,reference=reference)
            validate_analysis(inventory,*analysis)
        elif args.reference or args.archive:
            raise ValueError('REFERENCE_OR_ARCHIVE_REQUIRES_ANALYZE')
        if args.archive:
            print('ALIGNMENT_ARCHIVE='+str(archive(history_directory(args.root),(inventory,details),analysis)),file=sys.stderr)
        if args.out:
            path = save(inventory, details, args.out, analysis=analysis)
            print('ALIGNMENT_OBSERVATION='+str(path), file=sys.stderr)
        if args.json:
            print(json.dumps(inventory if analysis is None else {'inventory':inventory,'dependencies':analysis[0],'report':analysis[1],'details':analysis[2]}, ensure_ascii=True, indent=2))
        else:
            print('OBSERVATION ONLY — NOT QUALIFIED | '+inventory['as_of'])
            print('REPOSITORY | COMPONENT | LOCAL VERSION | GIT | COVERAGE')
            for row in inventory['components']:
                local = row['positions']['local'] or {}
                print(' | '.join([row['repo_id'], row['id'], local.get('version') or 'UNKNOWN', row['dirty'], row['coverage']]))
            print('REGISTRY_COUNT='+str(details['registry_count']))
            print('Remote, release, target and qualified positions are UNKNOWN.')
            if analysis:
                print('DEPENDENCIES='+str(len(analysis[0]['edges'])))
                for rid,status in sorted(analysis[2]['repository_status'].items()):
                    print(rid+' | '+status)
                print('PARTIAL COVERAGE — NO QUALIFICATION')
        return 10  # no qualified result
    except (KeyboardInterrupt, Cancelled):
        return 130
    except Exception as exc:
        print('ALIGNMENT_ERROR: '+type(exc).__name__, file=sys.stderr)
        return 20
