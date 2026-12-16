"""Sol / Observatory v0.1 DEV. Python 3.9+. Offline selection only.
Inputs below are synthetic. No permissions granted, tasks run or records modified.
A trusted caller must supply ordered, complete, independently checked snapshots.
A missing or unverified capability never counts as available. Use separate
snapshots for each provider, surface, principal, permission scope and run mode.
"""
from itertools import product
import json

CPU='local_code_exec'
WEB='outbound_https_raw'
READ='web_search'
DOC='workspace_read_write'
MISSING='MISSING_CAPABILITY'
ENV=('google','gemini-chat-workspace','synthetic principal','test-scope','interactive')
registry=[('T-01','MATHEMATICAL_IMPOSSIBILITY',{CPU}),
          ('T-02',MISSING,{CPU}),('T-03',MISSING,{WEB,CPU})]
def select(tasks,before,after):
    added=after-before
    return sorted(i for i,b,req in tasks if b==MISSING and req<=after and req&added)

def review(profile,previous,current,tasks=registry):
    # Revisions here are synthetic consecutive snapshot numbers, not timestamps.
    if previous['env']!=profile or current['env']!=profile:
        return 'other environment',[]
    if current['rev']<=previous['rev']:return 'old or duplicate',[]
    if current['rev']!=previous['rev']+1:return 'reconcile gap',[]
    def effective(s):
        return s['inventory'] & s['verified'] & s['allowed'] & s['fresh']
    return 'review only', select(tasks,effective(previous),effective(current))

def snap(rev,tools,**kwargs):
    return dict(dict(env=ENV,rev=rev,inventory=tools,allowed=tools,
                     fresh=tools,verified=tools),**kwargs)

def run():
    prior={READ,DOC}
    now=prior|{CPU}
    both=now|{WEB}
    a,b=snap(1,prior),snap(2,now)
    checks={}
    def check(label,old,new,expected,status='review only'):
        actual=review(ENV,old,new)
        if actual!=(status,expected):raise ValueError((label,actual))
        checks[label]=actual
    check('Gemini three vectors',a,b,['T-02'])
    check('web later',b,snap(3,both),['T-03'])
    check('both arrive',a,snap(2,both),['T-02','T-03'])
    check('unrelated addition',b,snap(3,now|{'other'}),[])
    check('task surface',a,dict(b,env=ENV[:-1]+('scheduled',)),[],'other environment')
    check('repeat event',b,b,[],'old or duplicate')
    check('delayed event',b,a,[],'old or duplicate')
    check('missed update',a,snap(3,both),[],'reconcile gap')
    for field in ['verified','allowed','fresh']:
        check('missing '+field,a,dict(b,**{field:prior}),[])
    check('same names permission lost',b,snap(3,now,allowed=prior),[])
    check('same names permission restored',dict(b,allowed=prior),snap(3,now),['T-02'])
    check('required tool removed alongside addition',b,snap(3,prior|{WEB}),[])
    # Exhaust all tool subsets. Compare delta rule to independent before/after readiness.
    universe=(CPU,WEB,READ,DOC)
    subsets=[{t for j,t in enumerate(universe) if i&(1<<j)} for i in range(16)]
    n=0
    for old,new,req in product(subsets,subsets,subsets):
        ready=lambda tools: all(t in tools for t in req)
        wanted=ready(new) and not ready(old)
        if bool(select([('probe',MISSING,req)],old,new))!=wanted:
            raise ValueError((old,new,req))
        n+=1
    print(json.dumps(dict(scenarios=checks,subset_checks=n),indent=2,sort_keys=True))
if __name__=='__main__': run()
