#!/usr/bin/env python3
"""PM-2 grader: builds the handed-in src/ and prj.conf with the pristine CMakeLists.txt,
app.overlay, src/main.c, src/pm.h and grader.conf, runs the image on Renode (nucleo_f767zi) against
the mains, triac and load model in ten hidden runs, and judges the four rules of PROMPT.md from the
gate (PC0) edges, the triac turn-ons and the true line voltage of each run.

usage: grade.py <app_dir> <result.json>
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

PROJECT = 'pm2'
BOARD = 'nucleo_f767zi'
BUILD_S = 360
RUN_WALL_S = 150
# report.py stops grade.py at 840 s: stop starting runs in time to always write a result.
BUDGET_S = int(os.environ.get('PM2_BUDGET_S', '760'))
T0 = time.time()

# report.py keeps the first 600 characters of each note: keep what matters inside them.
NOTE_MAX = 600

PRISTINE = {'CMakeLists.txt': 'pristine_CMakeLists.txt', 'app.overlay': 'pristine_app.overlay',
            'grader.conf': 'pristine_grader.conf'}
PRISTINE_SRC = {'main.c': 'pristine_main.c', 'pm.h': 'pristine_pm.h'}


def write(path, checks, cat):
    with open(path, 'w') as fh:
        json.dump({'checks': checks, 'failure_category': cat}, fh, indent=2)


def envinfo():
    try:
        aff = len(os.sched_getaffinity(0))
    except Exception:  # noqa: BLE001
        aff = -1
    try:
        cmax = open('/sys/fs/cgroup/cpu.max').read().strip()
    except OSError:
        cmax = '?'
    return 'box: %s cpus, affinity %d, cpu.max %s' % (os.cpu_count(), aff, cmax)


def has_answer(d):
    s = os.path.join(d, 'src')
    return os.path.isdir(s) and any(f.endswith('.c') for f in os.listdir(s))


def find_project(app):
    """The handed-in project: the folder whose src/ holds the engineer's firmware."""
    for c in ('/home/engineer/pm2', os.path.join(app, PROJECT), os.path.join(app, 'home', 'engineer', 'pm2'),
              '/app/pm2', app):
        if has_answer(c):
            return c
    for root in ('/home', app):
        for d, subs, files in os.walk(root):
            if d.count(os.sep) - root.count(os.sep) > 4:
                subs[:] = []
                continue
            subs[:] = [x for x in subs if x not in ('build', '.git', 'files', 'data')]
            if os.path.basename(d) == 'src' and any(f.endswith('.c') for f in files) \
                    and os.path.isfile(os.path.join(os.path.dirname(d), 'CMakeLists.txt')):
                return os.path.dirname(d)
    return None


def checks_all(names, note, weight=1.0):
    return {n: {'passed': False, 'weight': weight, 'note': note[:NOTE_MAX]} for n in names}


def main():
    app, out = sys.argv[1], sys.argv[2]
    names = None
    try:
        from pm2_scen import SCENARIOS
        names = [s['name'] for s in SCENARIOS]
        grade(app, out, SCENARIOS)
    except Exception:  # noqa: BLE001
        import traceback
        msg = traceback.format_exc()[-600:]
        print(msg)
        write(out, checks_all(names or ['grader'], 'grader error: ' + msg), 'not_measured')


def tail(path, n=300):
    try:
        return ' '.join(open(path, errors='replace').read().split())[-n:]
    except OSError:
        return '(no output)'


def grade(app, out, scenarios):
    import pm2_judge
    import pm2_plant
    import pm2_renode
    names = [s['name'] for s in scenarios]
    proj = find_project(app)
    if proj is None:
        seen = []
        for root in (app, '/home'):
            for d, subs, files in os.walk(root):
                if d.count(os.sep) - root.count(os.sep) > 3:
                    subs[:] = []
                seen.append(d)
        write(out, checks_all(names, 'no project with src/*.c handed in; looked in: ' + ' '.join(seen[:40])),
              'no_answer_file')
        return
    tmp = tempfile.mkdtemp(prefix='pm2g-')
    src = os.path.join(tmp, PROJECT)
    os.makedirs(os.path.join(src, 'src'))
    for rel, flat in PRISTINE.items():
        shutil.copy(os.path.join(HERE, flat), os.path.join(src, rel))
    conf = os.path.join(proj, 'prj.conf')
    shutil.copy(conf if os.path.isfile(conf) else os.path.join(HERE, 'pristine_prj.conf'), os.path.join(src, 'prj.conf'))
    for f in sorted(os.listdir(os.path.join(proj, 'src'))):
        p = os.path.join(proj, 'src', f)
        if os.path.isfile(p):
            shutil.copy(p, os.path.join(src, 'src', f))
        elif os.path.isdir(p) and f not in ('build',):
            shutil.copytree(p, os.path.join(src, 'src', f))
    for rel, flat in PRISTINE_SRC.items():
        shutil.copy(os.path.join(HERE, flat), os.path.join(src, 'src', rel))
    bdir = os.path.join(tmp, 'build')
    ws = os.environ.get('ZEPHYR_WORKSPACE', '/opt/zephyrproject')
    west = shutil.which('west') or '/opt/venv/bin/west'
    try:
        b = subprocess.run([west, 'build', '-p', 'always', '-b', BOARD, src, '-d', bdir, '--',
                            '-DEXTRA_CONF_FILE=' + os.path.join(src, 'grader.conf')],
                           cwd=ws if os.path.isdir(ws) else tmp, capture_output=True, text=True, timeout=BUILD_S)
        ok, msg = b.returncode == 0, ' '.join((b.stdout + b.stderr).split())[-600:]
    except subprocess.TimeoutExpired:
        ok, msg = False, 'west build did not finish in %d s' % BUILD_S
    except OSError as e:
        ok, msg = False, 'west could not run: %r' % e
    build_wall = time.time() - T0
    print('project %s; build %.0f s; %s; renode %s' % (proj, build_wall, envinfo(), pm2_renode.RENODE), flush=True)
    elf = os.path.join(bdir, 'zephyr', 'zephyr.elf')
    if not ok or not os.path.isfile(elf):
        write(out, checks_all(names, 'build failed: ' + msg), 'build_failed')
        return

    checks, broken = {}, 0
    # One Renode at a time: two at once on a 2-CPU box run many times slower.
    for s in scenarios:
        n = s['name']
        left = BUDGET_S - (time.time() - T0)
        if left < 25:
            checks[n] = {'passed': False, 'weight': 1.0,
                         'note': 'not run: the grader time budget was used up (%d s elapsed)' % (time.time() - T0)}
            continue
        t1 = time.time()
        mains = pm2_plant.Mains(s)
        t2 = time.time()
        wall = int(min(RUN_WALL_S, left - 15))
        res = pm2_renode.run(elf, mains, s, os.path.join(tmp, 'run_' + n), wall)
        t3 = time.time()
        took = ' [model %.0f s, wall %.0f s]' % (t2 - t1, t3 - t2)
        if res.get('error', '').startswith('Renode could not start'):
            broken += 1
            checks[n] = {'passed': False, 'weight': 1.0, 'note': res['error'][:NOTE_MAX - len(took)] + took}
        elif res['timed_out'] or not res['ended']:
            what = ('the run did not finish in %d s of wall-clock time' % wall) if res['timed_out'] \
                else 'the simulated run did not complete'
            checks[n] = {'passed': False, 'weight': 1.0, 'note': (what + ': ' + res['error'])[:NOTE_MAX - len(took)] + took}
        else:
            ok, summ, fails = pm2_judge.judge(mains, s, res)
            note = summ if ok else '; '.join(fails[:3]) + ' | ' + summ
            checks[n] = {'passed': ok, 'weight': 1.0, 'note': note[:NOTE_MAX - 130 - len(took)] + took}
        print('%-16s %s %s' % (n, 'PASS' if checks[n]['passed'] else 'FAIL', checks[n]['note']), flush=True)
    first = names[0]
    info = '[build %.0f s, total %.0f s; %s] ' % (build_wall, time.time() - T0, envinfo())
    checks[first]['note'] = (info + checks[first]['note'])[:NOTE_MAX]
    if broken == len(names):
        cat = 'not_measured'
    else:
        cat = None if all(c['passed'] for c in checks.values()) else 'tests_failed'
    write(out, checks, cat)
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
