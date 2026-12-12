"""Federate owner-verified LevelUpDiag runs, without executing target tests."""
import argparse, json, re, subprocess, sys, hashlib
from pathlib import Path
from datetime import datetime

BASE = Path(r'C:\mycode')
SOURCES = {
    'Daat': (BASE/'Interaction-Kernel'/'Daat_Diag', 'daat_diag.py', '.daat_diag', ('DaAT_Diag','Daat_Diag'), BASE/'Interaction-Kernel'/'Daat'),
    'diK': (BASE/'diK'/'diK_diag', 'dik_diag.py', '.dik_diag', ('diK_diag',), BASE/'diK'/'diK'),
}
VERDICTS = {'PASS','WARN','FAIL','ERROR','PARTIAL','BLOCKED','SKIP','CONFIG_ERROR','INFRA_ERROR'}
RUN = re.compile(r'\d{8}T\d{6}Z-[a-f0-9]{8}\Z')
VERSION = re.compile(r'\d+\.\d+\.\d+(?:[-.][a-zA-Z0-9]+)*\Z')

def require(ok, message):
    if not ok: raise ValueError(message)

def load(p):
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 4_000_000, 'Invalid report file')
    return json.loads(p.read_text(encoding='utf-8-sig'))

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def uint(v):
    require(type(v) is int and 0 <= v <= 10_000_000, 'Invalid counter')
    return v

def observe(owner, rid):
    require(owner in SOURCES and RUN.fullmatch(rid), 'Unknown owner/run')
    root, cli, control, standards, target = SOURCES[owner]
    run = root/control/'runs'/rid
    summary = run/'summary.json'
    # Check byte identity before/after owner verification (local trusted executable).
    env = load(run/'integrity.json')
    files = env['files']
    require(len(files) <= 110, 'Too many files')
    for rel, sha in files.items():
        require(re.fullmatch(r'(summary\.json|levels/[A-Z][0-9]{2}/result\.json|feedback\.json|FEEDBACK-(DIK|DAAT)\.md|previous-snapshot\.json)', rel), 'Unexpected integrity path')
        p=run/rel
        require(p.resolve().is_relative_to(run.resolve()) and not p.is_symlink() and p.is_file() and p.stat().st_size <= 4_000_000 and digest(p)==sha, 'Hash mismatch')
    before=digest(run/'integrity.json')
    verified=subprocess.run([sys.executable, str(root/cli), 'verify-run', str(summary)], cwd=root, capture_output=True, timeout=60)
    require(verified.returncode==0, f'Owner verification failed: {owner} {rid}')
    require(before==digest(run/'integrity.json') and all(digest(run/k)==v for k,v in files.items()), 'Reports changed during verification')
    s=load(summary)
    require(s['run_id']==rid and s['standard'] in standards and Path(s['target_repo_root']).resolve()==target.resolve(), 'Wrong owner/run/target')
    require(VERSION.fullmatch(s['standard_version']) and s['verdict'] in VERDICTS, 'Invalid version/verdict')
    require(s['selection']=='local' if owner=='Daat' else s['selection'] in {'local','identites','federation','lecteurs','langues','interfaces'}, 'Selection not authorized')
    end=datetime.fromisoformat(s['ended_at']); require(end.tzinfo is not None, 'Missing time zone')
    levels=[]; metrics={}
    for entry in s['levels']:
        lid=entry['id']; rel=f'levels/{lid}/result.json'
        require(rel in files and re.fullmatch(r'[A-Z][0-9]{2}',lid) and entry['verdict'] in VERDICTS, 'Invalid level')
        levels.append({'id':lid,'verdict':entry['verdict'],'sha256':files[rel]})
        report=load(run/rel)
        for finding in report['findings']:
            ev=finding.get('evidence',{})
            if owner=='diK' and s['selection']=='local' and finding['id']=='dik.tests.D14':
                counts=ev['counts']; metrics={k:uint(counts[k]) for k in ('passed','failures','errors','skipped','subtests_passed','subtests_failed','tests')}
                require(metrics['tests']>=sum(metrics[k] for k in ('passed','failures','errors','skipped')), 'Invalid test counts')
                metrics['exit_code']=uint(ev['exit_code'])
            if owner=='Daat' and finding['id']=='daat.bridge.catalog':
                metrics.update({k:uint(ev[k]) for k in ('profiles','families','official_documented_routes')})
                metrics['not_certified']=uint(ev['connector_states']['not_certified'])
            if owner=='Daat' and finding['id'] in {'daat.tests.daat-pytest','daat.tests.daat-contracts','daat.tests.daat-links'}:
                metrics[finding['id'].split('daat-')[-1]+'_exit_code']=uint(ev['exit_code'])
    return {'owner':owner,'run_id':rid,'selection':s['selection'],'version':s['standard_version'],'ended_at':end.isoformat(),'verdict':s['verdict'],'levels':levels,'metrics':metrics,'summary_sha256':files['summary.json'],'verification':'owner_verifier_local_consistency'}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--run',action='append',required=True,help='Owner=run_id'); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    rows=[observe(*item.split('=',1)) for item in a.run]
    require(len({(r['owner'],r['selection']) for r in rows})==len(rows), 'Duplicate owner/selection')
    require('docs' not in {x.casefold() for x in a.out.resolve().parts}, 'Private output only')
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open('x',encoding='utf-8') as f: json.dump({'format':'koa.specialized_observations.v1','runs':rows},f,indent=2); f.write('\n')
    print(f'{len(rows)} owner-verified observations exported locally.')
if __name__=='__main__': main()
