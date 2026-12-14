#!/usr/bin/env python3
"""Run a zephyr.elf for nucleo_f767zi on Renode with one rig scenario.

usage: renode_run.py <zephyr.elf> <scenario.txt> <out.log> [run_s]

scenario.txt: one rig line per row, "<t_ms> <line>", for example
    1000 BTN
    14000 EYE 1
    14300 EYE 0
Each line is typed on the unit's console (usart3) at t_ms of virtual time after power-on.
The run lasts run_s seconds of virtual time (default: last line + 30 s).

out.log lines (times in us of virtual time after power-on):
    I <t_us> <line>          a rig line was sent
    E <t_us> <pin> <level>   an MD-40 input changed: pin EN, DIR or BRK
    M <t_us> <text>          a console line from the unit
"""
import os
import shutil
import subprocess
import sys
import tempfile

def find_renode():
    import glob
    c = [os.environ.get('RENODE'), shutil.which('renode')]
    root = os.environ.get('RENODE_ROOT', '/opt/renode')
    c += [os.path.join(root, 'renode'), os.path.join(root, 'bin', 'renode'), '/usr/bin/renode',
          '/usr/local/bin/renode'] + sorted(glob.glob('/opt/renode*/renode')) + sorted(glob.glob('/opt/*/renode'))
    for x in c:
        if x and os.path.isfile(x) and os.access(x, os.X_OK):
            return x
    return 'renode'


RENODE = find_renode()
WALL_S = int(os.environ.get('RENODE_WALL_S', '600'))

def platform(d):
    """The nucleo_f767zi platform without its SVD file: Renode would download that file
    (register names for its log only) and, with no network, wait minutes for it."""
    import re
    roots = [os.path.dirname(os.path.realpath(RENODE)), os.environ.get('RENODE_ROOT', '/opt/renode'),
             '/opt/renode', '/usr/lib/renode', '/usr/share/renode']
    for r in roots:
        cpu = os.path.join(r, 'platforms', 'cpus', 'stm32f777.repl')
        board = os.path.join(r, 'platforms', 'boards', 'nucleo_f767zi.repl')
        if os.path.isfile(cpu) and os.path.isfile(board):
            t = open(cpu).read()
            t = re.sub(r'^[ \t]*ApplySVD[^\n]*\n?', '', t, flags=re.M)
            t = re.sub(r'^sysbus:[ \t]*\n[ \t]+init:[ \t]*\n*(?=\S|\Z)', '', t, flags=re.M)
            ncpu = os.path.join(d, 'stm32f777_nosvd.repl')
            open(ncpu, 'w').write(t)
            b = open(board).read().replace('using "platforms/cpus/stm32f777.repl"', 'using "%s"' % ncpu)
            nb = os.path.join(d, 'nucleo_f767zi_nosvd.repl')
            open(nb, 'w').write(b)
            return '@' + nb
    return '@platforms/boards/nucleo_f767zi.repl'


HOOK = r'''
m = self.Machine
log = open(r"%(log)s", "w")
def now(): return int(m.ElapsedVirtualTime.TimeElapsed.TotalMicroseconds)
# Output edges are stamped with the unit's own 1 ms kernel tick count (read from RAM when the
# pin changes), so the stamp does not depend on how Renode schedules its threads.
_tick = m.SystemBus.GetSymbolAddress("curr_tick")
def tick_us(): return int(m.SystemBus.ReadDoubleWord(_tick)) * 1000
def mk(p):
    def edge(led, s):
        log.write("E %%d %%s %%d\n" %% (tick_us(), p, 1 if s else 0)); log.flush()
    return edge
for _p, _n in (("EN", "GreenLED"), ("DIR", "BlueLED"), ("BRK", "RedLED")):
    m["sysbus.gpioPortB." + _n].StateChanged += mk(_p)
buf = []
def ch(c):
    if c == 10:
        log.write("M %%d %%s\n" %% (now(), "".join(buf).strip())); log.flush(); del buf[:]
    elif c != 13:
        buf.append(chr(c))
m["sysbus.usart3"].CharReceived += ch
def mark(s): log.write("I %%d %%s\n" %% (now(), s)); log.flush()
'''


def at(t_ms):
    return '"%d.%03d"' % (t_ms // 1000, t_ms % 1000)


def main():
    elf, scen, out = sys.argv[1:4]
    rows = []
    for raw in open(scen):
        raw = raw.split('#')[0].strip()
        if raw:
            t, text = raw.split(None, 1)
            rows.append((int(t), text.strip()))
    rows.sort(key=lambda r: r[0])
    run_ms = int(float(sys.argv[4]) * 1000) if len(sys.argv) > 4 else (rows[-1][0] if rows else 0) + 30000
    d = tempfile.mkdtemp()
    hook = os.path.join(d, 'hook.py')
    open(hook, 'w').write(HOOK % {'log': os.path.abspath(out)})
    lines = ['mach create',
             'machine LoadPlatformDescription %s' % platform(d),
             'sysbus LoadELF @%s' % os.path.abspath(elf),
             'logLevel 3',
             'emulation SetAdvanceImmediately true',
             'emulation SetGlobalQuantum "%s"' % os.environ.get('RENODE_QUANTUM', '0.05'),
             'include @%s' % hook]
    t_now = 0
    for t, text in rows:
        if t > t_now:
            lines.append('emulation RunFor %s' % at(t - t_now))
            t_now = t
        lines.append('python "mark(\'%s\')"' % text)
        lines.append('sysbus.usart3 WriteLine "%s"' % text)
    if run_ms > t_now:
        lines.append('emulation RunFor %s' % at(run_ms - t_now))
    lines.append('q')
    resc = os.path.join(d, 'run.resc')
    open(resc, 'w').write('\n'.join(lines) + '\n')
    try:
        subprocess.run([RENODE, '--disable-gui', '--console', '-e', 'include @%s' % resc],
                       stdout=None,
                       stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=WALL_S)
    except subprocess.TimeoutExpired:
        open(out, 'a').write('TIMEOUT\n')
    shutil.rmtree(d, ignore_errors=True)


if __name__ == '__main__':
    main()
