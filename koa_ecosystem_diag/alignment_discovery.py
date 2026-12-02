"""A10 bounded static adapters. No imports from owner trees, no URL fetching.

Only literal requirements and exact registered GitHub identities. Unsupported
syntax is a coverage gap, never proof of absence or of compatibility.
"""
import configparser
import json
import re
from packaging.requirements import Requirement
from packaging.version import Version, InvalidVersion

REQ_FILE = re.compile(r'requirements(?:[-_.][A-Za-z0-9_-]+)?\.txt\Z', re.I)
GITHUB = re.compile(r'(?:git\+)?https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?(?:[@#][A-Za-z0-9._/-]{1,160})?(?:#subdirectory=[A-Za-z0-9._/-]{1,160})?\Z', re.I)
SHORT = re.compile(r'github:([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?(?:#[A-Za-z0-9._/-]{1,160})?\Z', re.I)

def github_id(value):
    if not isinstance(value,str): return None
    m=GITHUB.fullmatch(value) or SHORT.fullmatch(value)
    return m.group(1).casefold() if m else None

def cfg(raw):
    obj=configparser.ConfigParser(interpolation=None,strict=True)
    try: obj.read_string(raw.decode('utf-8-sig'))
    except configparser.Error as e: raise ValueError('SETUP_CFG_INVALID') from e
    return obj

def cfg_version(raw):
    p=cfg(raw); name=p.get('metadata','name',fallback=None); v=p.get('metadata','version',fallback=None)
    try: Version(v or '')
    except (InvalidVersion,TypeError): v=None
    return name,v

def requirements(text, contextual=False):
    """Return literal rows and number of skipped non-comment declarations.

    No recursive includes, index directives, environment expansion or URL logging.
    """
    rows=[]; skipped=0
    lines=text.splitlines()
    if len(lines)>2000: return [],len(lines)
    for line in lines:
        line=re.split(r'\s+#',line,maxsplit=1)[0].strip()
        if not line or line.startswith('#'): continue
        if line.startswith('-') or line.endswith('\\') or '${' in line:
            skipped+=1; continue
        try: r=Requirement(line)
        except (ValueError,TypeError):
            if github_id(line): rows.append((None,'OPAQUE',None,True,github_id(line)))
            else: skipped+=1
            continue
        if r.url:
            rid=github_id(r.url)
            if rid: rows.append((r.name,'OPAQUE',None,contextual or bool(r.marker or r.extras),rid))
            else: skipped+=1
        else: rows.append((r.name,'PEP440',str(r.specifier) or None,contextual or bool(r.marker or r.extras),None))
    return rows,skipped

def extra_manifest_rows(raw,kind):
    """Only additional explicit repository links; ordinary package matches stay A2."""
    if kind=='npm':
        obj=json.loads(raw.decode('utf-8-sig'))
        for section in ('dependencies','peerDependencies','optionalDependencies','devDependencies'):
            deps=obj.get(section,{})
            if not isinstance(deps,dict): continue
            for name,value in deps.items():
                rid=github_id(value)
                if rid: yield name,section,rid,section!='dependencies' or name in obj.get('optionalDependencies',{})
    elif kind in ('pep621','poetry','cargo'):
        import tomllib
        obj=tomllib.loads(raw.decode('utf-8-sig'))
        if kind=='pep621':
            p=obj.get('project',{}); groups=[('dependencies',p.get('dependencies',[]),False)]
            groups += [('optional:'+k,v,True) for k,v in p.get('optional-dependencies',{}).items()]
            for section,values,optional in groups:
                for value in values:
                    try: req=Requirement(value)
                    except (ValueError,TypeError): continue
                    rid=github_id(req.url)
                    if rid: yield req.name,section,rid,optional or bool(req.marker or req.extras)
        else:
            sections=[('poetry',obj.get('tool',{}).get('poetry',{}).get('dependencies',{}),False)] if kind=='poetry' else [(s,obj.get(s,{}),s!='dependencies') for s in ('dependencies','build-dependencies','dev-dependencies')]
            for section,deps,optional in sections:
                if not isinstance(deps,dict): continue
                for name,value in deps.items():
                    rid=github_id(value.get('git')) if isinstance(value,dict) else None
                    if rid: yield name,section,rid,optional or bool(value.get('optional') or value.get('markers') or value.get('extras') or value.get('python') or value.get('platform'))
