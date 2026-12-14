import sys, os, time, json
sys.path.insert(0, '/opt/zt/task/verifier')
from ig2_engine import Run
from ig2_scen import SCENARIOS
import ig2_renode, ig2_judge
elf = sys.argv[1]; names = sys.argv[2:] or [s['name'] for s in SCENARIOS]
for s in SCENARIOS:
    if s['name'] not in names: continue
    t0=time.time(); r = Run(s['prof'], s['theta0'], s['load'])
    t1=time.time()
    res = ig2_renode.run(elf, r.line_events(), s['emi'], r.t_end, '/opt/zt/work/runs/'+s['name'], 300)
    t2=time.time()
    ok, summ, fails = ig2_judge.judge(r, res['coil'], r.t_end*1e6)
    print('%-16s %s  %s  [model %.1fs renode %.1fs ended=%s]' % (s['name'], 'PASS' if ok else 'FAIL', summ, t1-t0, t2-t1, res['ended']))
    for f in fails[:4]: print('     ', f)
