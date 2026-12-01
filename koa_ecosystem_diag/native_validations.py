"""Local development checks. Fixed command surfaces; no release/hash/version gates.

Owner test runners decide functional success. Raw output is bounded, local-only,
and must be reviewed before sharing. The campaign supervisor owns timeouts.
"""
from __future__ import annotations
from collections import deque
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

REGISTRY = Path(__file__).parent / 'references/native-validations.v1.json'
NODE_COMMANDS = {'native-konstellation-koreograph': ['--test', '--test-reporter=tap', 'tests/koreograph.test.mjs'], 'native-konstellation-tests': ['--test', '--test-reporter=tap', 'tests/*.test.mjs'], 'native-konstellation-security': ['scripts/check-frontend-security.mjs'], 'native-konstellation-svelte': ['scripts/check-svelte-structure.mjs'], 'native-konstellation-docs': ['scripts/check-docs.mjs'], 'native-konstellation-build': ['node_modules/astro/astro.js', 'build']}
MODES = {'developpement', 'documentaire', 'intermediaire', 'approfondie'}
# Deliberate command surfaces; not a hash lock and no arbitrary shell commands.
SOURCE_PROBE = r'''
import json,sys
from pathlib import Path
from koa_docserver.core import Sources
s=Sources(Path(sys.argv[1]),Path.home()/'Downloads'/'kOA_DocServer')
c=s.catalog.public()
entries={e['full_name']:e for g in c['categories'] for e in g['repositories']}
groups={g['id']:{e['full_name'] for e in g['repositories']} for g in c['categories']}
keys=('koa:docscope:languages-gf','koa:docscope:languages-production')
languages=set().union(*(groups.get(k,set()) for k in keys))
missing=sorted(n for n in entries if not s.registry.resolve(n))
print('KOA_NATIVE_SOURCES='+json.dumps({'catalog_sources':len(entries),'catalog_reported_sources':c['unique_repositories'],'language_count':len(languages),'language_domains_present':all(k in groups for k in keys),'missing_sources':missing,'missing_languages':sorted(languages.intersection(missing)),'policy_source':c.get('documentary_policy_source')},ensure_ascii=True))
'''


def _safe(root,rel):
    root=Path(root).resolve(); rel=Path(rel)
    if rel.is_absolute() or '..' in rel.parts: raise ValueError('Chemin hors périmètre.')
    path=root/rel
    if not path.resolve().is_relative_to(root): raise ValueError('Chemin hors racine.')
    cursor=path
    while cursor!=root:
        if cursor.is_symlink() or getattr(cursor,'is_junction',lambda:False)():
            raise ValueError('Lien de répertoire ou fichier non autorisé.')
        cursor=cursor.parent
    return path


def registry():
    data=json.loads(REGISTRY.read_text(encoding='utf-8'))
    if data.get('format')!='koa.diag.native-validations/2':raise ValueError('Registre natif invalide.')
    ids=set()
    for row in data['entries']:
        key=row['id']; kind=row['kind']; owner=row['owner']
        if not re.fullmatch(r'native-[a-z0-9-]+',key) or key in ids:raise ValueError('Identifiant natif invalide.')
        ids.add(key)
        if owner not in data['roots'] or kind not in {'unittest','pytest','script','sources','pending','node'} or not set(row['modes'])<=MODES or not 0<row['timeout']<=1800 or row['after']:
            raise ValueError('Profil natif invalide.')
        if kind=='node' and (owner!='Konstellation' or key not in NODE_COMMANDS or row['args']!=NODE_COMMANDS[key] or data['roots'][owner]!='Konstellation/Konstellation'):
            raise ValueError('Commande Node hors allowlist.')
        # Only documented Python test entrypoints, scripts and the fixed source probe.
        args=row['args']
        if kind=='unittest' and args[:3]!=['-m','unittest','discover']:raise ValueError('Commande unittest invalide.')
        if kind=='pytest' and args[:2]!=['-m','pytest']:raise ValueError('Commande pytest invalide.')
        if kind=='script' and (not args or args[0]!=row['required'] or not args[0].endswith('.py')):raise ValueError('Script invalide.')
        if kind in {'pending','sources'} and args:raise ValueError('Adaptateur invalide.')
        if any(not isinstance(a,str) or '\0' in a for a in args):raise ValueError('Arguments invalides.')
    return data


def entries(mode):return [e for e in registry()['entries'] if mode in e['modes']]
def lookup(step_id):return next((e for e in registry()['entries'] if e['id']==step_id),None)


def describe(root,step_id):
    row=lookup(step_id)
    if row is None:return ''
    if row['kind']=='pending':return row['reason']
    if row.get('requires_gf'):return 'Tests GF réels, opt-in KOA_DIAG_REAL_GF=1 et chemins GF/RGL explicites. '+str(Path(root)/registry()['roots'][row['owner']])
    base=Path(root)/registry()['roots'][row['owner']]
    if row['kind']=='node':return str(base)+'\n'+subprocess.list2cmdline(['node',*row['args']])+'\nNode local >=24.15; sans installation ni publication.'
    args=row['args'] if row['kind']!='sources' else ['<adaptateur Sources/Catalog/Registry>']
    return str(base)+'\n'+subprocess.list2cmdline([sys.executable,'-B','-s',*args])+'\nCode local courant, sans verrouillage de version ni publication. Sortie locale à relire avant partage.'


def _result(verdict,detail,**extra):return dict(verdict=verdict,detail=detail,source='execution',**extra)


def _interpret(row,code,out):
    kind=row['kind']
    if code!=0:
        if kind=='pytest' and code==5:return _result('PARTIAL','Aucun test collecté.',exit_code=code,counts=out['counts'])
        if out.get('missing_dependency') and not out['counts'].get('failed') and not out['counts'].get('failures'):
            return _result('BLOCKED','Dépendance Python ou environnement de test indisponible.',exit_code=code,counts=out['counts'])
        if kind=='pytest' and code==2 and out.get('missing_owner_import') and not out['counts'].get('failed'):
            return _result('BLOCKED','Package propriétaire non importable pendant la collecte; vérifier le chemin src et le venv.',exit_code=code,counts=out['counts'])
        return _result('FAIL','La validation propriétaire a signalé un écart.',exit_code=code,counts=out['counts'])
    if kind=='node':
        if row['args'][0]=='--test':
            c=out['counts']; total=c.get('tests',0); passed=c.get('pass',0)
            if c.get('fail') or c.get('cancelled'):return _result('FAIL','Échec ou annulation Node.',exit_code=code,counts=c)
            if not passed or not total or passed+sum(c.get(k,0) for k in ('skipped','todo'))!=total:
                return _result('PARTIAL','Résumé TAP incomplet.',exit_code=code,counts=c)
            return _result('PARTIAL' if c.get('skipped') or c.get('todo') else 'PASS','Suite Node locale; les tests ignorés restent explicites.',exit_code=code,counts=c)
        if row['id']=='native-konstellation-build':
            return _result('PASS' if out.get('node_build') else 'PARTIAL','Build local; aucune qualification de release.',exit_code=code)
        try:
            doc=json.loads('\n'.join(out.get('node_json',[])))
            if not isinstance(doc,dict) or not isinstance(doc.get('problems'),list):raise ValueError()
            counts={'problems':len(doc['problems'])}
            for k in ('files','markdownFiles','checkedLocalLinks'):
                if type(doc.get(k)) is int:counts[k]=doc[k]
            return _result('FAIL' if counts['problems'] else 'PASS','Contrôle propriétaire local.',exit_code=code,counts=counts)
        except (ValueError,TypeError):return _result('PARTIAL','Résumé JSON non confirmé.',exit_code=code)
    if kind=='unittest':
        n=out['counts'].get('tests',0); skipped=out['counts'].get('skipped',0)
        if not out['ok'] or not n or skipped>=n or out['failed']:
            return _result('PARTIAL','Aucun test réussi confirmé ou sortie incomplète.',exit_code=code,counts=out['counts'])
        out['counts']['passed']=n-skipped-out['counts'].get('expected_failures',0)
        return _result('PASS' if out['counts']['passed']>0 else 'PARTIAL','Suite unittest courante terminée.',exit_code=code,counts=out['counts'])
    if kind=='pytest':
        if row.get('requires_gf') and out['counts'].get('skipped'):
            return _result('PARTIAL','Des tests GF réels ont été ignorés.',exit_code=code,counts=out['counts'])
        if not out['counts'].get('passed') or out['counts'].get('failed') or out['counts'].get('errors'):
            return _result('PARTIAL','Aucun test pytest réussi confirmé.',exit_code=code,counts=out['counts'])
        return _result('PASS','Suite pytest courante terminée.',exit_code=code,counts=out['counts'])
    if kind=='sources':
        d=out.get('sources')
        if not isinstance(d,dict):return _result('PARTIAL','Résolution non confirmée.',exit_code=code)
        good=(d['catalog_sources']==d['catalog_reported_sources'] and d['language_domains_present'] and not d['missing_sources'])
        return _result('PASS' if good else 'WARN','Résolution du catalogue courant; aucun total historique imposé.',exit_code=code,observed=d,counts={'sources':d['catalog_sources'],'languages':d['language_count'],'missing':len(d['missing_sources'])})
    return _result('PASS' if out['marker'] else 'PARTIAL','Validation propriétaire terminée.' if out['marker'] else 'Succès non confirmé dans la sortie.',exit_code=code,counts=out['counts'])


def _parse(row,line,out):
    counts=out['counts']; kind=row['kind']
    if row.get('marker') and line.startswith(row['marker']):out['marker']=True
    if 'No module named pytest' in line or 'No module named unittest' in line:out['missing_dependency']=True
    package=row.get('import_package')
    if package and re.search(r"ModuleNotFoundError: No module named ['\"]"+re.escape(package)+r"['\"]\s*$",line):
        out['missing_owner_import']=True
    if kind=='node':
        line=re.sub(r'\x1b\[[0-9;]*m','',line)
        if row['args'][0]=='--test':
            match=re.fullmatch(r'# (tests|pass|fail|cancelled|skipped|todo) (\d+)',line)
            if match:counts[match[1]]=int(match[2])
        elif row['id']=='native-konstellation-build':
            if '[build] Complete!' in line:out['node_build']=True
        else:
            lines=out.setdefault('node_json',[])
            if len(lines)<4096:lines.append(line)
        return
    if kind=='unittest':
        match=re.fullmatch(r'Ran (\d+) tests? in .*',line)
        if match:counts['tests']=int(match[1])
        if re.fullmatch(r'OK(?: \([^)]*\))?',line):
            out['ok']=True
            for k,n in re.findall(r'(skipped|expected failures)=(\d+)',line):counts[k.replace(' ','_')]=int(n)
        if line.startswith('FAILED ('):
            out['failed']=True
            for k,n in re.findall(r'(failures|errors|skipped|expected failures|unexpected successes)=(\d+)',line):
                counts[k.replace(' ','_')]=int(n)
            if 'tests' in counts:
                counts['passed']=max(0,counts['tests']-sum(counts.get(k,0) for k in ('failures','errors','skipped','expected_failures','unexpected_successes')))
    elif kind=='pytest':
        # -q summaries can be decorated by equals signs or warning summaries.
        if re.search(r'\bin \d+(?:\.\d+)?s\b',line):
            for n,k in re.findall(r'\b(\d+) (passed|failed|skipped|xfailed|xpassed|errors?|deselected)\b',line):counts['errors' if k=='error' else k]=int(n)
    elif kind=='sources' and line.startswith('KOA_NATIVE_SOURCES='):
        out['sources']=json.loads(line.split('=',1)[1])


def run(root,folder,step_id,mode,activity):
    reg=registry(); row=next((e for e in reg['entries'] if e['id']==step_id),None)
    if row is None or mode not in row['modes']:return _result('BLOCKED','Commande hors profil.')
    python=None; node=None; start=datetime.now(timezone.utc).isoformat(); out={'counts':{},'marker':False,'ok':False,'failed':False}; command=[]
    folder=Path(folder); log=folder/(step_id+'.log'); base=Path(root)/reg['roots'][row['owner']]
    try:
        if row['kind']=='pending':result=_result('BLOCKED',row['reason'])
        elif row.get('requires_gf') and (os.environ.get('KOA_DIAG_REAL_GF')!='1' or not Path(os.environ.get('GF_WORDBENCH_TEST_GF_EXE','')).is_file() or not os.environ.get('GF_WORDBENCH_TEST_RGL_ROOT') or not Path(os.environ['GF_WORDBENCH_TEST_RGL_ROOT']).is_dir()):
            result=_result('BLOCKED','Tests GF réels : opt-in explicite et chemins locaux GF/RGL requis.')
        else:
            base=_safe(root,reg['roots'][row['owner']]); required=_safe(base,row['required'])
            if not base.is_dir() or not required.exists():raise ValueError('Répertoire ou point d’entrée propriétaire absent.')
            for rel in row.get('required_more',[]):
                if not _safe(base,rel).exists():raise ValueError('Suite ou prérequis propriétaire absent.')
            # Existing owner venv preferred; never install dependencies or use the shell.
            exe=base/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
            python=str(exe) if exe.is_file() else sys.executable
            args=row['args'] if row['kind']!='sources' else ['-c',SOURCE_PROBE,str(Path(root).resolve())]
            env={k:v for k,v in os.environ.items() if not k.upper().startswith('PYTHON')};env.update(PYTHONIOENCODING='utf-8',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
            if row.get('requires_gf'):
                env['GF_WORDBENCH_GF_EXECUTABLE']=env['GF_WORDBENCH_TEST_GF_EXE']
            if row.get('src_path'):
                src=_safe(base,row['src_path'])
                if not src.is_dir():raise ValueError('Répertoire src absent.')
                env['PYTHONPATH']=str(src)
            if row['kind']=='node':
                # No npm.cmd/shell, no dependency installation. Expand only the fixed owner test glob.
                node=shutil.which('node')
                if not node:raise ValueError('Répertoire ou exécutable Node absent.')
                version=subprocess.run([node,'--version'],cwd=base,env=env,capture_output=True,text=True,timeout=5,check=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                match=re.fullmatch(r'v(\d+)\.(\d+)\.(\d+)\s*',version.stdout)
                if version.returncode or not match or tuple(map(int,match.groups()))<(24,15,0):raise ValueError('Répertoire Node >=24.15 requis.')
                if not _safe(base,'package.json').is_file():raise ValueError('Répertoire package.json absent.')
                args=list(args)
                if args[-1]=='tests/*.test.mjs':
                    paths=sorted(_safe(base,'tests').glob('*.test.mjs'))
                    if not paths:raise ValueError('Suite Node absente.')
                    args[-1:]=[str(_safe(base,p.relative_to(base))) for p in paths]
                if row['id']=='native-konstellation-build' and not required.is_file():raise ValueError('Répertoire Astro absent.')
                env.update(NO_COLOR='1',FORCE_COLOR='0')
                command=[node,*args];python=None
            else:command=[python,'-B','-s',*args]
            activity('Lancement des tests propriétaires courants.')
            last=0.; written=0; tail=deque(maxlen=64); limit=256*1024
            with log.open('wb') as stream, subprocess.Popen(command,cwd=base,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as process:
                for raw in iter(lambda:process.stdout.readline(8192),b''):
                    if written<limit:
                        chunk=raw[:limit-written];stream.write(chunk);stream.flush();written+=len(chunk)
                    else:tail.append(raw[:1024])
                    if time.monotonic()-last>=3:activity('La validation propriétaire produit une sortie.');last=time.monotonic()
                    _parse(row,raw.decode('utf-8',errors='replace').strip(),out)
                code=process.wait()
                if tail:stream.write(b'\n[... output truncated; final lines ...]\n'+b''.join(tail))
            result=_interpret(row,code,out)
    except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as exc:
        result=_result('BLOCKED',str(exc) if type(exc) is ValueError and str(exc).startswith(('Répertoire','Suite','Chemin','Lien')) else f'Préconditions ou sortie non confirmées ({type(exc).__name__}).')
    path=folder/(step_id+'.json')
    report={'schema':'koa.diag.native-validation-evidence/2','step_id':step_id,'owner':row['owner'],'mode':mode,'started_at_utc':start,'ended_at_utc':datetime.now(timezone.utc).isoformat(),'cwd':str(base),'python_executable':python,'node_executable':node,'arguments':row['args'] if row['kind']!='sources' else ['source-probe'],'result':result,'local_log':str(log) if log.is_file() else None}
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return dict(result,report={'path':str(path)},local_log=str(log) if log.is_file() else None)


def write_diagnostic_log(folder, summary):
    """Local report for one correction round, bounded excerpts for non-PASS steps."""
    folder=Path(folder)
    lines=['kOADiag — diagnostic local de développement',
           'Relire avant partage : les sorties propriétaires peuvent contenir des données locales sensibles.',
           f"Mode: {summary['mode']} | Verdict: {summary['verdict']}",
           f"Début: {summary['started_at_utc']} | Fin: {summary['ended_at_utc']}", '']
    for step in summary['plan']:
        key=step['id']; r=summary['results'][key]
        lines.append(f"[{r['verdict']}] {key} — {step['owner']} — {step['label']}")
        lines.append(str(r.get('detail','')))
        if 'counts' in r:lines.append('Comptes: '+json.dumps(r['counts'],ensure_ascii=False))
        if 'observed' in r:lines.append('Observations: '+json.dumps(r['observed'],ensure_ascii=False))
        if r['verdict']!='PASS' and re.fullmatch(r'native-[a-z0-9-]+',key):
            log=folder/(key+'.log')
            if log.is_file():
                with log.open('rb') as f:
                    size=f.seek(0,2); f.seek(max(0,size-8192))
                    lines.extend(['--- extrait final de la sortie locale ---',f.read(8192).decode('utf-8',errors='replace'),'--- fin de l’extrait ---'])
        lines.append('')
    path=folder/'diagnostic-developpement.txt'; path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return path
