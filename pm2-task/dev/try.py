import sys, time
sys.path.insert(0, '/opt/zt/pm2/verifier')
import pm2_plant, pm2_renode, pm2_judge
from pm2_scen import SCENARIOS
elf = sys.argv[1]; names = sys.argv[2:] or [s['name'] for s in SCENARIOS]
tot = 0
for s in SCENARIOS:
    if s['name'] not in names: continue
    t0 = time.time(); m = pm2_plant.Mains(s); t1 = time.time()
    r = pm2_renode.run(elf, m, s, '/opt/zt/pm2/work/runs/' + s['name'], 300)
    t2 = time.time()
    ok, summ, fails = pm2_judge.judge(m, s, r)
    tot += ok
    print('%-16s %s  %s  [model %.1fs renode %.1fs ended=%s]' % (s['name'], 'PASS' if ok else 'FAIL', summ, t1 - t0, t2 - t1, r['ended']), flush=True)
    for f in fails[:4]: print('     ', f)
print('score', tot)
