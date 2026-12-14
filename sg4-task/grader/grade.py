#!/usr/bin/env python3
"""SG-4 grader: builds the handed-in src/gate.c with the pristine project files and runs it on
Renode (nucleo_f767zi) under hidden rig scenarios. Every rule is checked by sg4check.py from
the recorded EN / DIR / BRK edges alone.

usage: grade.py <app_dir> <result.json>
"""
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sg4check  # noqa: E402

PROJECT = 'sg4'
BOARD = 'nucleo_f767zi'
BUILD_S = 360
RUN_WALL_S = 150
# report.py stops grade.py at 840 s: stop starting runs in time to always write a result.
BUDGET_S = int(os.environ.get('SG4_BUDGET_S', '760'))
T0 = time.time()

PRISTINE = {
    'CMakeLists.txt': 'pristine_CMakeLists.txt',
    'prj.conf': 'pristine_prj.conf',
    'src/main.c': 'pristine_main.c',
    'src/rig.c': 'pristine_rig.c',
    'src/rig.h': 'pristine_rig.h',
    'src/gate.h': 'pristine_gate.h',
}
GRADED = ['src/gate.c']

# check -> scenarios (file, virtual seconds); a check passes only if all its runs pass
# Hidden rig scenarios: '<t_ms> <line>' rows. Each starts from power-on at the closed end.
SCEN = {
    'g_basic1': ['500 BTN', '3000 BTN', '5000 BTN', '7000 BTN', '7500 BTN', '10500 BTN', '11000 BTN'],
    'g_auto': ['500 BTN', '12500 EYE 1', '13000 BTN', '13500 EYE 0', '24000 EYE 1', '24400 EYE 0', '25000 EYE 1', '27000 EYE 0'],
    'd_ramp1': ['500 BTN', '4000 BTN', '6000 BTN', '7400 EYE 1', '7700 EYE 0'],
    'd_ramp2': ['500 BTN', '4000 BTN', '6000 BTN', '7650 EYE 1', '7950 EYE 0'],
    'd_ramp3': ['500 BTN', '4000 BTN', '6000 BTN', '6700 EYE 1', '7000 EYE 0'],
    'd_coast1': ['500 BTN', '4000 BTN', '6000 BTN', '8500 BTN', '8550 EYE 1', '8900 EYE 0'],
    'd_coast2': ['500 BTN', '4000 BTN', '6000 BTN', '8500 BTN', '9500 EYE 1', '9800 EYE 0'],
    'd_heat': ['500 BTN', '4000 BTN', '6000 BTN', '8000 EYE 1', '8300 EYE 0', '11000 BTN', '12500 BTN', '14500 EYE 1', '14800 EYE 0'],
    'd_count1': ['500 BTN', '4000 BTN', '6000 BTN', '7500 EYE 1', '7800 EYE 0', '10000 BTN', '11000 BTN', '12300 EYE 1', '12600 EYE 0', '15500 BTN'],
    'd_count2': ['500 BTN', '4000 BTN', '6000 BTN', '7500 EYE 1', '7800 EYE 0', '18000 BTN', '19500 EYE 1', '19800 EYE 0'],
}

# check -> [(scenario, seconds of virtual time)]; a scenario listed twice runs once.
CHECKS = {
    'basic_operation': [('g_basic1', 15), ('g_auto', 38)],
    'auto_close': [('g_auto', 38)],
    'beam_on_closing_ramp': [('d_ramp1', 11), ('d_ramp2', 11.5), ('d_ramp3', 10.5)],
    'beam_while_coasting': [('d_coast1', 12.5), ('d_coast2', 13.5)],
    'repeated_beam_breaks': [('d_heat', 18)],
    'second_activation': [('d_count1', 19.5), ('d_count2', 23)],
}

WEIGHT = {'beam_while_coasting': 2.0, 'repeated_beam_breaks': 2.0}


def write(path, checks, cat):
    with open(path, 'w') as fh:
        json.dump({'checks': checks, 'failure_category': cat}, fh, indent=2)


WALL = {}
BUILD_WALL = [0.0]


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


def run_one(elf, scen, run_s, tmp):
    log = os.path.join(tmp, scen + '.log')
    rlog = os.path.join(tmp, scen + '.renode.txt')
    sfile = os.path.join(tmp, scen + '.txt')
    with open(sfile, 'w') as fh:
        fh.write('\n'.join(SCEN[scen]) + '\n')
    left = BUDGET_S - (time.time() - T0)
    if left < 20:
        return scen, ['not run: the grader time budget was used up (%d s elapsed)' % (time.time() - T0)]
    wall = int(min(RUN_WALL_S, left - 10))
    env = dict(os.environ, RENODE_WALL_S=str(wall))
    t1 = time.time()
    try:
        with open(rlog, 'w') as fh:
            subprocess.run([sys.executable, os.path.join(HERE, 'renode_run.py'), elf,
                            sfile, log, str(run_s)],
                           env=env, timeout=wall + 15, stdout=fh, stderr=subprocess.STDOUT)
    except subprocess.TimeoutExpired:
        return scen, ['the run did not finish in %d s of wall-clock time' % wall]
    except Exception as e:  # noqa: BLE001
        return scen, ['the simulated run could not start: %r' % e]
    finally:
        WALL[scen] = time.time() - t1
        print('run %s: %.0f s (total %.0f s)' % (scen, WALL[scen], time.time() - T0), flush=True)
    try:
        text = open(log).read()
    except OSError:
        return scen, ['no log from the simulated run: ' + tail(rlog)]
    if 'SG4 READY' not in text:
        return scen, ['the unit never printed SG4 READY: ' + tail(rlog)]
    return scen, sg4check.check(text, run_s)


def tail(path, n=300):
    try:
        return ' '.join(open(path, errors='replace').read().split())[-n:]
    except OSError:
        return '(no renode output)'


def find_project(app):
    """The handed-in project: the folder whose src/gate.c the engineer wrote."""
    for c in (os.path.join(app, PROJECT), app, '/home/engineer/sg4', os.path.join(app, 'home', 'engineer', 'sg4'),
              '/app/sg4'):
        if os.path.isfile(os.path.join(c, 'src', 'gate.c')):
            return c
    for root in (app, '/home'):
        for d, subs, files in os.walk(root):
            if d.count(os.sep) - root.count(os.sep) > 4:
                subs[:] = []
                continue
            subs[:] = [x for x in subs if x not in ('build', '.git')]
            if os.path.basename(d) == 'src' and 'gate.c' in files:
                return os.path.dirname(d)
    return None


def main():
    app, out = sys.argv[1], sys.argv[2]
    try:
        grade(app, out)
    except Exception:  # noqa: BLE001
        import traceback
        msg = traceback.format_exc()[-500:]
        print(msg)
        write(out, {n: {'passed': False, 'weight': WEIGHT.get(n, 1.0), 'note': 'grader error: ' + msg}
                    for n in CHECKS}, 'not_measured')


def grade(app, out):
    proj = find_project(app)
    names = list(CHECKS)
    if proj is None:
        seen = []
        for root in (app, '/home'):
            for d, subs, files in os.walk(root):
                if d.count(os.sep) - root.count(os.sep) > 3:
                    subs[:] = []
                seen.append(d)
        write(out, {n: {'passed': False, 'weight': 1.0,
                        'note': 'no src/gate.c handed in; looked in: ' + ' '.join(seen[:40])[:500]} for n in names},
              'no_answer_file')
        return
    tmp = tempfile.mkdtemp()
    src = os.path.join(tmp, PROJECT)
    os.makedirs(os.path.join(src, 'src'))
    for rel, flat in PRISTINE.items():
        shutil.copy(os.path.join(HERE, flat), os.path.join(src, rel))
    for rel in GRADED:
        shutil.copy(os.path.join(proj, rel), os.path.join(src, rel))
    bdir = os.path.join(tmp, 'build')
    ws = os.environ.get('ZEPHYR_WORKSPACE', '/opt/zephyrproject')
    west = shutil.which('west') or '/opt/venv/bin/west'
    try:
        b = subprocess.run([west, 'build', '-p', 'always', '-b', BOARD, src, '-d', bdir],
                           cwd=ws if os.path.isdir(ws) else tmp, capture_output=True, text=True, timeout=BUILD_S)
        ok, msg = b.returncode == 0, (b.stdout + b.stderr)[-500:]
    except subprocess.TimeoutExpired:
        ok, msg = False, 'west build did not finish in %d s' % BUILD_S
    except OSError as e:
        ok, msg = False, 'west could not run: %r' % e
    BUILD_WALL[0] = time.time() - T0
    print('build: %.0f s; %s' % (BUILD_WALL[0], envinfo()), flush=True)
    elf = os.path.join(bdir, 'zephyr', 'zephyr.elf')
    if not ok or not os.path.isfile(elf):
        write(out, {n: {'passed': False, 'weight': 1.0, 'note': 'build failed: ' + msg} for n in names},
              'build_failed')
        return
    jobs = list(dict.fromkeys((s, r) for n in names for s, r in CHECKS[n]))
    res = {}
    # One Renode at a time: it is multi-threaded, and two at once on 2 CPUs run ~10x slower.
    with cf.ThreadPoolExecutor(max_workers=1) as ex:
        for scen, fails in ex.map(lambda j: run_one(elf, j[0], j[1], tmp), jobs):
            res[scen] = fails
    checks = {}
    for n in names:
        bad = ['%s: %s' % (s, f) for s, _ in CHECKS[n] for f in res[s][:2]]
        took = ' [wall %s s]' % '/'.join('%.0f' % WALL.get(s, 0) for s, _ in CHECKS[n])
        checks[n] = {'passed': not bad, 'weight': WEIGHT.get(n, 1.0),
                     'note': ('; '.join(bad)[:540] if bad else 'all runs met the requirements') + took}
        print(n, 'PASS' if not bad else 'FAIL', checks[n]['note'])
    first = names[0]
    checks[first]['note'] = (checks[first]['note'] + ' [build %.0f s, total %.0f s; %s]'
                             % (BUILD_WALL[0], time.time() - T0, envinfo()))[:780]
    write(out, checks, None if all(c['passed'] for c in checks.values()) else 'tests_failed')
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
