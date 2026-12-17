"""Run one PM-2 firmware image on Renode (nucleo_f767zi) against the mains, triac and motor model.
PC8 = zero-cross line, PC9 = triac sense, PC0 = gate. The triac and the load current are modelled
in the Renode hook, so the triac answers the firmware's gate edges in virtual time."""
import math
import os
import shutil
import subprocess

QUANTUM = os.environ.get("PM2_QUANTUM", "0.01")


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

REPL = """pm2_gate: Miscellaneous.LED @ gpioPortC 0

gpioPortC:
    0 -> pm2_gate@0
"""

HOOK = r'''
import System
import math
from Antmicro.Renode.Time import TimeInterval
m = self.Machine
port = m["sysbus.gpioPortC"]
uart = m["sysbus.usart3"]
log = open(r"%(log)s", "w")
P = {}
for _l in open(r"%(par)s"):
    _p = _l.split()
    P[_p[0]] = float(_p[1])
RT, RP = [], []
for _l in open(r"%(rows)s"):
    _p = _l.split()
    RT.append(float(_p[0]))
    RP.append(None if _p[1] == "N" else float(_p[1]))
EV = []
for _l in open(r"%(ev)s"):
    _p = _l.split()
    EV.append((float(_p[0]), _p[1], int(_p[2])))
CM = []
for _l in open(r"%(cmd)s"):
    _p = _l.split(None, 1)
    CM.append((float(_p[0]), _p[1].rstrip("\n")))
PHI = P["phi"]
GL = int(P["glitch"])
st = {"z": 0, "w": 0, "a": 0, "on": 0, "gl": 0, "gate": 0, "gen": 0, "pext": 0.0, "i": 0}
def now(): return m.ElapsedVirtualTime.TimeElapsed.TotalMicroseconds
def at(d, fn):
    if d < 0.001: d = 0.001
    m.ScheduleAction(TimeInterval.FromMicroseconds(d), System.Action[TimeInterval](fn))
def apply():
    port.OnGPIO(8, bool(st["z"] or st["a"] or st["gl"]))
    port.OnGPIO(9, bool(st["on"] or st["w"] or st["a"]))
def idx(t):
    lo, hi = 0, len(RT) - 1
    if t <= RT[0]: return 0
    if t >= RT[hi]: return hi
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if RT[mid] <= t: lo = mid
        else: hi = mid
    return lo
def phase(t):
    i = idx(t)
    if i + 1 >= len(RT): return RP[i]
    p0, p1 = RP[i], RP[i + 1]
    if p0 is None or p1 is None or RT[i + 1] == RT[i]: return None
    if p1 < p0: return None
    return p0 + (p1 - p0) * (t - RT[i]) / (RT[i + 1] - RT[i])
def t_of(t, p):
    i = idx(t)
    while i + 1 < len(RT):
        p0, p1 = RP[i], RP[i + 1]
        if p0 is None or p1 is None or p1 < p0:
            return (RT[i + 1] if p1 is None else RT[i]), 1
        if p1 >= p:
            return RT[i] + (RT[i + 1] - RT[i]) * (p - p0) / (p1 - p0), 0
        i += 1
    return RT[-1] + 1e6, 0
def cur(x, a):
    if PHI < 1e-6: return math.sin(x)
    return math.sin(x - PHI) - math.sin(a - PHI) * math.exp(-(x - a) / math.tan(PHI))
def ext(a):
    if PHI < 1e-6: return math.pi
    x, dx = a + 1e-4, math.radians(0.25)
    while cur(x + dx, a) > 0 and x < a + 2 * math.pi:
        x += dx
    lo, hi = x, x + dx
    for _ in range(40):
        mid = (lo + hi) / 2
        if cur(mid, a) > 0: lo = mid
        else: hi = mid
    return (lo + hi) / 2
def fire(t, p):
    k = math.floor(p / math.pi)
    a = p - k * math.pi
    if a >= math.pi - 1e-9:
        k += 1
        a = 0.0
    st["on"] = 1
    st["gen"] += 1
    g = st["gen"]
    pe = k * math.pi + ext(a)
    st["pext"] = pe
    te, absent = t_of(t, pe)
    log.write("ON %%.3f %%.6f %%d\n" %% (t, p, int(k)))
    def done(ts):
        if st["gen"] != g: return
        st["on"] = 0
        log.write("OFF %%.3f\n" %% now())
        if st["gate"] and not st["a"]:
            fire(now(), st["pext"] + 1e-9)
        apply()
    at(te - t, done)
    if GL and (a < math.radians(30) or a > math.radians(150)) and not st["z"]:
        def g_on(ts):
            st["gl"] = 1; apply()
        def g_off(ts):
            st["gl"] = 0; apply()
        at(P["gd"], g_on)
        at(P["gd"] + P["gl"], g_off)
    apply()
def gate(led, s):
    t = now()
    st["gate"] = 1 if s else 0
    log.write("G %%.3f %%d\n" %% (t, st["gate"]))
    if s and not st["on"] and not st["a"]:
        p = phase(t)
        if p is not None:
            fire(t, p)
m["sysbus.gpioPortC.pm2_gate"].StateChanged += gate
def step(ts):
    i = st["i"]
    t, kind, lv = EV[i]
    if kind == "Z": st["z"] = lv
    elif kind == "W": st["w"] = lv
    else:
        st["a"] = lv
        if lv and st["on"]:
            st["gen"] += 1
            st["on"] = 0
            log.write("OFF %%.3f\n" %% now())
    apply()
    st["i"] = i + 1
    while st["i"] < len(EV) and EV[st["i"]][0] <= EV[i][0] + 0.0005:
        j = st["i"]
        t2, k2, l2 = EV[j]
        if k2 == "Z": st["z"] = l2
        elif k2 == "W": st["w"] = l2
        else: st["a"] = l2
        st["i"] = j + 1
        apply()
    if st["i"] < len(EV):
        at(EV[st["i"]][0] - now(), step)
def mkchar(c):
    def f(ts):
        uart.WriteChar(c)
        if c == 10: log.write("U %%.3f\n" %% now())
    return f
for _t, _txt in CM:
    _k = 0
    for _c in _txt + "\n":
        m.ScheduleAction(TimeInterval.FromMicroseconds(_t + 87.0 * _k), System.Action[TimeInterval](mkchar(ord(_c))))
        _k += 1
buf = []
def ch(c):
    if c == 10:
        log.write("M %%.3f %%s\n" %% (now(), "".join(buf).strip())); del buf[:]
    elif c != 13 and len(buf) < 200:
        buf.append(chr(c))
uart.CharReceived += ch
st["z"], st["w"], st["a"] = EV[0][2], EV[1][2], EV[2][2]
st["i"] = 3
apply()
if len(EV) > 3:
    at(EV[3][0], step)
def done():
    log.write("END %%.3f\n" %% now()); log.close()
'''


def run(elf, mains, scen, workdir, wall_s):
    os.makedirs(workdir, exist_ok=True)
    logp = os.path.join(workdir, "run.log")
    rows = os.path.join(workdir, "rows.txt")
    with open(rows, "w") as f:
        for t, p in mains.rows:
            f.write("%.3f %s\n" % (t, "N" if p is None else "%.9f" % p))
    evp = os.path.join(workdir, "events.txt")
    with open(evp, "w") as f:
        for t, k, lv in mains.events():
            f.write("%.3f %s %d\n" % (t, k, lv))
    cmd = os.path.join(workdir, "cmds.txt")
    with open(cmd, "w") as f:
        for t, deg in scen["cmds"]:
            f.write("%.3f A %d\n" % (t * 1e6, deg))
    par = os.path.join(workdir, "par.txt")
    g = scen.get("glitch")
    with open(par, "w") as f:
        f.write("phi %.9f\nglitch %d\ngd %.3f\ngl %.3f\n" % (
            math.radians(scen["phi"]), 1 if g else 0, g[0] if g else 0.0, g[1] if g else 0.0))
    seconds = scen["t_end"]
    repl = os.path.join(workdir, "pm2.repl")
    open(repl, "w").write(REPL)
    hook = os.path.join(workdir, "hook.py")
    open(hook, "w").write(HOOK % {"log": logp, "par": par, "rows": rows, "ev": evp, "cmd": cmd})
    resc = os.path.join(workdir, "run.resc")
    open(resc, "w").write("\n".join([
        "mach create \"pm2\"",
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
        return {"gate": [], "on": [], "off": [], "uart": [], "msgs": [], "ended": False, "timed_out": False, "error": "Renode could not start (%s): %r" % (RENODE, e)}
    out = {"gate": [], "on": [], "off": [], "uart": [], "msgs": []}
    ended = False
    if os.path.exists(logp):
        for ln in open(logp, errors="replace"):
            q = ln.split()
            if not q:
                continue
            try:
                if q[0] == "G":
                    out["gate"].append((float(q[1]), int(q[2])))
                elif q[0] == "ON":
                    out["on"].append((float(q[1]), float(q[2]), int(q[3])))
                elif q[0] == "OFF":
                    out["off"].append(float(q[1]))
                elif q[0] == "U":
                    out["uart"].append(float(q[1]))
                elif q[0] == "M":
                    out["msgs"].append(ln.rstrip())
                elif q[0] == "END":
                    ended = True
            except (ValueError, IndexError):
                pass
    err = ""
    if not ended:
        try:
            err = " ".join(open(os.path.join(workdir, "renode.txt"), errors="replace").read().split())[-300:]
        except OSError:
            err = "(no Renode output)"
    out.update({"ended": ended, "timed_out": timed_out, "error": err})
    return out
