"""Explicit A6/A7 local operations. Existing exit codes are preserved."""
import argparse, json, sys
from .alignment_history import load_run
from .alignment_qualification import (private_base, proof_requests, evaluate, mandates, mandates_markdown, audit_projection, validate_audit, read_json_file, write_private, scoped_review, review_catalog)


def release_cli(argv):
    action=argv[0]; p=argparse.ArgumentParser(prog='alignment '+action)
    if action=='audit-check': p.add_argument('--input',required=True)
    else:
        p.add_argument('--root',default=r'C:\mycode'); p.add_argument('--run',required=True)
        if action=='mandates': p.add_argument('--locale',choices=('fr','en'),default='fr')
        if action in ('assess-proofs','review-scope'):
            p.add_argument('--policy',required=True); p.add_argument('--evidence-dir',required=True); p.add_argument('--accept-policy-sha256',required=True)
        if action=='review-scope':
            p.add_argument('--edge',action='append',required=True); p.add_argument('--accept-assessment-sha256',required=True)
    args=p.parse_args(argv[1:])
    try:
        if action=='audit-check':
            data,_=read_json_file(args.input); validate_audit(data); print(json.dumps(data,ensure_ascii=True,indent=2)); return 10
        result,analysis=load_run(args.run); base=private_base(args.root); md=None
        if action=='mandates': data=mandates(result,analysis); category='mandates'; md=mandates_markdown(data,args.locale)
        elif action=='review-catalog': data=review_catalog(result,analysis); category='review-catalogs'
        elif action=='proof-requests': data=proof_requests(result,analysis); category='proof-requests'
        elif action=='audit-export': data=validate_audit(audit_projection(result,analysis)); category='audit-candidates'
        else:
            policy,_=read_json_file(args.policy); data=evaluate(result,analysis,policy,args.evidence_dir,accepted_policy_sha256=args.accept_policy_sha256); category='assessments'
            if action=='review-scope': data=scoped_review(data,args.edge,accepted_assessment_sha256=args.accept_assessment_sha256); category='scoped-reviews'
        path=write_private(base,category,data,markdown=md)
        from .alignment_analysis import digest
        print(json.dumps({'path':str(path),'content_sha256':digest(data),'data':data},ensure_ascii=True,indent=2)); return 10
    except Exception as exc:
        print('ALIGNMENT_ERROR: '+type(exc).__name__+' '+(str(exc) if isinstance(exc,ValueError) and str(exc).isupper() else ''),file=sys.stderr); return 20
