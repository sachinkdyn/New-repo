"""Run one IG-2 firmware image on Renode (nucleo_f767zi) against one crank-line event list.
The Hall line is PC8; the coil driver input is PC0. Every coil edge is logged with its virtual time.
With emi on, every coil falling edge pulls the crank line low for EMI_LEN_US, EMI_DELAY_US after it."""
import os
import shutil
import subprocess

EMI_DELAY_US = 4.0
EMI_LEN_US = 12.0
QUANTUM = os.environ.get("IG2_QUANTUM", "0.01")


def find_renode():
    import glob
    c = [os.environ.get("RENODE"), shutil.which("renode")]
    root = os.environ.get("RENODE_ROOT", "/opt/renode")
    c += [os.path.join(root, "renode"), os.path.join(root, "bin", "renode"), "/usr/bin/renode",
          "/usr/local/bin/renode"] + sorted(glob.glob("/opt/renode*/renode")) + sorted(glob.glob("/opt/*/renode"))
    for x in c:
        if x and os.path.isfile(x) and os.access(x, os.X_OK):
            return x
    return "renode"


RENODE = find_renode()


def platform(d):
    """nucleo_f767zi without its SVD file: Renode would try to download it (register names for
    its log only), and with no network it waits minutes for it."""
    import re
    roots = [os.path.dirname(os.path.realpath(RENODE)), os.environ.get("RENODE_ROOT", "/opt/renode"),
             "/opt/renode", "/usr/lib/renode", "/usr/share/renode"]
    for r in roots:
        cpu = os.path.join(r, "platforms", "cpus", "stm32f777.repl")
        board = os.path.join(r, "platforms", "boards", "nucleo_f767zi.repl")
        if os.path.isfile(cpu) and os.path.isfile(board):
            t = open(cpu).read()
            t = re.sub(r"^[ \t]*ApplySVD[^\n]*\n?", "", t, flags=re.M)
            t = re.sub(r"^sysbus:[ \t]*\n[ \t]+init:[ \t]*\n*(?=\S|\Z)", "", t, flags=re.M)
            ncpu = os.path.join(d, "stm32f777_nosvd.repl")
            open(ncpu, "w").write(t)
            b = open(board).read().replace('using "platforms/cpus/stm32f777.repl"', 'using "%s"' % ncpu)
            nb = os.path.join(d, "nucleo_f767zi_nosvd.repl")
            open(nb, "w").write(b)
            return "@" + nb
    return "@platforms/boards/nucleo_f767zi.repl"

REPL = """ig2_coil: Miscellaneous.LED @ gpioPortC 0

gpioPortC:
    0 -> ig2_coil@0
"""

HOOK = r'''
import System
from Antmicro.Renode.Time import TimeInterval
m = self.Machine
port = m["sysbus.gpioPortC"]
log = open(r"%(log)s", "w")
ev = []
for _l in open(r"%(ev)s"):
    _p = _l.split()
    ev.append((float(_p[0]), int(_p[1])))
EMI = %(emi)d
st = {"i": 1, "tooth": ev[0][1], "glitch": 0}
def now(): return m.ElapsedVirtualTime.TimeElapsed.TotalMicroseconds
def apply():
    port.OnGPIO(8, bool(st["tooth"] and not st["glitch"]))
def step(ts):
    i = st["i"]
    st["tooth"] = ev[i][1]
    apply()
    st["i"] = i + 1
    if st["i"] < len(ev):
        d = ev[st["i"]][0] - now()
        if d < 0.001: d = 0.001
        m.ScheduleAction(TimeInterval.FromMicroseconds(d), System.Action[TimeInterval](step))
def g_on(ts):
    st["glitch"] = 1; apply()
def g_off(ts):
    st["glitch"] = 0; apply()
_th = m["sysbus.cpu"].TimeHandle
def cnow(): return _th.TotalElapsedTime.TotalMicroseconds
def coil(led, s):
    log.write("C %%.3f %%d %%.3f\n" %% (now(), 1 if s else 0, cnow()))
    if EMI and not s:
        m.ScheduleAction(TimeInterval.FromMicroseconds(%(gd)f), System.Action[TimeInterval](g_on))
        m.ScheduleAction(TimeInterval.FromMicroseconds(%(gd)f + %(gl)f), System.Action[TimeInterval](g_off))
m["sysbus.gpioPortC.ig2_coil"].StateChanged += coil
buf = []
def ch(c):
    if c == 10:
        log.write("M %%.3f %%s\n" %% (now(), "".join(buf).strip())); del buf[:]
    elif c != 13 and len(buf) < 200:
        buf.append(chr(c))
m["sysbus.usart3"].CharReceived += ch
apply()
if len(ev) > 1:
    m.ScheduleAction(TimeInterval.FromMicroseconds(ev[1][0]), System.Action[TimeInterval](step))
def done():
    log.write("END %%.3f\n" %% now()); log.close()
'''


def write_events(path, events):
    with open(path, "w") as f:
        for t, lv in events:
            f.write("%.3f %d\n" % (t, lv))


def run(elf, events, emi, seconds, workdir, wall_s):
    os.makedirs(workdir, exist_ok=True)
    evp = os.path.join(workdir, "events.txt")
    logp = os.path.join(workdir, "run.log")
    write_events(evp, events)
    repl = os.path.join(workdir, "ig2.repl")
    open(repl, "w").write(REPL)
    hook = os.path.join(workdir, "hook.py")
    open(hook, "w").write(HOOK % {"log": logp, "ev": evp, "emi": 1 if emi else 0, "gd": EMI_DELAY_US, "gl": EMI_LEN_US})
    resc = os.path.join(workdir, "run.resc")
    open(resc, "w").write("\n".join([
        "mach create \"ig2\"",
        "machine LoadPlatformDescription %s" % platform(workdir),
        "machine LoadPlatformDescription @%s" % repl,
        "sysbus LoadELF @%s" % os.path.abspath(elf),
        "logLevel 3",
        "emulation SetGlobalQuantum \"%s\"" % QUANTUM,
        "emulation SetAdvanceImmediately true",
        "include @%s" % hook,
        "emulation RunFor \"%.6f\"" % seconds,
        "python \"done()\"",
        "quit", ""]))
    if os.path.exists(logp):
        os.remove(logp)
    timed_out = False
    try:
        with open(os.path.join(workdir, "renode.txt"), "w") as fh:
            subprocess.run([RENODE, "--disable-gui", "--console", "--plain", "-e", "include @%s" % resc],
                           stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                           timeout=wall_s, cwd=workdir)
    except subprocess.TimeoutExpired:
        timed_out = True
    except OSError as e:
        return {"coil": [], "msgs": [], "ended": False, "timed_out": False, "error": "Renode could not start (%s): %r" % (RENODE, e)}
    coil, ccoil, msgs, ended = [], [], [], False
    if os.path.exists(logp):
        for ln in open(logp, errors="replace"):
            p = ln.split(None, 2)
            q = ln.split()
            if q and q[0] == "C" and len(q) >= 4:
                coil.append((float(q[1]), int(q[2])))
                ccoil.append((float(q[3]), int(q[2])))
            elif p and p[0] == "M":
                msgs.append(ln.rstrip())
            elif p and p[0] == "END":
                ended = True
    err = ""
    if not ended:
        try:
            err = " ".join(open(os.path.join(workdir, "renode.txt"), errors="replace").read().split())[-300:]
        except OSError:
            err = "(no Renode output)"
    return {"coil": coil, "ccoil": ccoil, "msgs": msgs, "ended": ended, "timed_out": timed_out, "error": err}
