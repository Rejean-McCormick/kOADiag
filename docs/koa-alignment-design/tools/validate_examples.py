"""Validate candidate fixtures only. No network or owner repository access."""
from pathlib import Path
from hashlib import sha256
import json
from collections import Counter
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))

def digest(path):
    return sha256((ROOT / path).read_bytes()).hexdigest()

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def unique(rows, key):
    ids = [r[key] for r in rows]
    require(len(ids) == len(set(ids)), 'duplicate ' + key)
    return set(ids)

def validate(data):
    for name, instance in data.items():
        schema = read(f'schemas/{name}.schema.json')
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(instance)
    i, d, r, b = [data[n] for n in ('inventory', 'dependencies', 'report', 'baseline')]
    require(len({x['run_id'] for x in data.values()}) == 1, 'mixed runs')
    require(i['mode'] == r['mode'], 'mixed modes')
    ids = unique(i['components'], 'id')
    edges = unique(d['edges'], 'edge_id')
    require(unique(r['results'], 'edge_id') == edges, 'result coverage mismatch')
    lookup = {x['edge_id']: x for x in d['edges']}
    for e in d['edges']:
        require(e['consumer'] in ids and e['provider'] in ids, 'unknown endpoint')
        require(e['review'] == 'APPROVED' or e['required'] is None, 'unapproved obligation')
    evidence = set()
    for result in r['results']:
        e = lookup[result['edge_id']]
        require(bool(result['reasons']), 'missing reason')
        if result['status'] in ('ALIGNED', 'MISALIGNED'):
            require(e['review'] == 'APPROVED', 'unapproved compatibility claim')
        if result['status'] == 'ALIGNED':
            require(bool(result['evidence']) and all(x['freshness'] == 'CURRENT' and x['provider_revision'] and x['consumer_revision'] for x in result['evidence']), 'aligned without exact current evidence')
        evidence.update(x['id'] for x in result['evidence'])
    aids = unique(r['actions'], 'id')
    todo = {x['id']: set(x['depends_on']) for x in r['actions']}
    for act in r['actions']:
        require(set(act['edge_ids']) <= edges, 'unknown action edge')
        require(set(act['depends_on']) <= aids, 'unknown action prerequisite')
        require(act['id'] not in act['depends_on'], 'self dependency')
    while todo:
        ready = {k for k,v in todo.items() if not v}
        require(bool(ready), 'action cycle; coordinate SCC before planning')
        todo = {k:v-ready for k,v in todo.items() if k not in ready}
    require(set(b['scope']) <= ids and set(b['evidence_ids']) <= evidence, 'baseline unknown reference')
    if b['status'] == 'QUALIFIED':
        require(i['mode'] == 'OBSERVATION' and r['coverage'] == 'COMPLETE' and b['review'] and b['review']['decision'] == 'APPROVED', 'baseline not eligible')
        require(all(x['status'] in ('ALIGNED','NOT_APPLICABLE') for x in r['results']), 'open boundary')
    return True

if __name__ == '__main__':
    from copy import deepcopy
    from jsonschema.exceptions import ValidationError
    data = {n:read(f'examples/{n}.json') for n in ('inventory','dependencies','report','baseline')}
    validate(data)
    r,b=data['report'],data['baseline']
    for name in ('inventory','dependencies'):
        require(r[f'{name}_sha256'] == digest(f'examples/{name}.json'), 'digest mismatch')
    require(b['report_sha256'] == digest('examples/report.json'), 'report digest mismatch')
    print('PASS: 4 candidate schemas, fixtures, references and file digests')
    inv=read('examples/c0-inventory-observed-20261130.json')['repositories']
    unique(inv,'repo_id'); counts=Counter(x['scope'] for x in inv)
    require(counts == {'C0':55,'COMPANION':3}, 'dated source projection mismatch')
    print('PASS: dated inventory projection, 55 C0 + 3 companions (not runtime gate)')
    def rejection(label, mutate):
        bad=deepcopy(data); mutate(bad)
        try: validate(bad)
        except (ValueError,ValidationError): print('PASS: rejected '+label); return
        raise ValueError('not rejected: '+label)
    rejection('unknown endpoint',lambda x:x['dependencies']['edges'][0].update(provider='missing'))
    rejection('unapproved obligation',lambda x:x['dependencies']['edges'][0].update(review='UNREVIEWED'))
    rejection('green without evidence',lambda x:x['report']['results'][0].update(status='ALIGNED'))
    rejection('qualified fixture',lambda x:x['baseline'].update(status='QUALIFIED'))
    rejection('action cycle',lambda x:x['report']['actions'][0].update(depends_on=['demo-action']))
    rejection('invalid status',lambda x:x['report']['results'][0].update(status='GREEN'))
    print('Fixture checks only — no runtime or owner qualification.')
