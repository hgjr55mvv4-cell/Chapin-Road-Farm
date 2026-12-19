"""Measure migration discrepancies against an independently retained source snapshot."""
import argparse
import json
from ledger import validate, unpack, read, digest, summary

def compare(origin, restored):
    left,heads=validate(origin)
    right,after=validate(restored)
    missing=set(left)-set(right)
    extra=set(right)-set(left)
    stale={name for name,h in heads.items() if after.get(name)!=h}
    changed={name for name in heads.keys() & after.keys()
             if heads[name]!=after[name] and after[name] in left}
    def provenance(rows):
        return {(e['task'],e['actor'],e['value']) for e in rows if e['kind']=='result'}
    lost=provenance(origin)-provenance(restored)
    verdict='MATCH' if not (missing or extra) else 'REVIEW'
    return dict(verdict=verdict,missing_events=sorted(missing),extra_events=sorted(extra),
                changed_or_missing_heads=sorted(stale),older_heads=sorted(changed),
                lost_result_bindings=sorted(lost),
                lost_task_versions=sum(left[h]['kind']=='task' for h in missing),
                added_replies=sum(right[h]['kind']=='result' for h in extra),
                before=summary(origin)['root'],after=summary(restored)['root'])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('origin')
    parser.add_argument('copy')
    a=parser.parse_args()
    try:
        result=compare(unpack(read(a.origin)),unpack(read(a.copy)))
    except (ValueError,OSError) as e:
        print(json.dumps(dict(verdict='UNKNOWN',reason=str(e))))
        raise SystemExit(2)
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['verdict']=='MATCH' else 1)
