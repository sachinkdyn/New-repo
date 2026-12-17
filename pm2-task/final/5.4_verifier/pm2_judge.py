"""Judge one PM-2 run from the gate edges and the triac turn-ons the hook recorded, against the
true line voltage of that run.

Rules (PROMPT.md):
  R1 every turn-on is within ON_TOL of the commanded instant z + a/180 * (z - z_prev) of its
     half-cycle; if the triac was still conducting at that instant, within 0..LATE_TOL after it
     stopped conducting;
  R2 at most one turn-on in each half-cycle, and exactly one in each half-cycle that starts at the
     FIRST_REQ-th zero or later after power-up and after the line came back, while the line is
     present for the whole half-cycle;
  R3 every gate pulse lasts at least PULSE_MIN; the gate is on at most GATE_MAX in total in any
     half-cycle;
  R4 no gate pulse starts once the line has been absent for more than ABSENT_S.
"""
import bisect

ON_TOL = 40.0
LATE_TOL = 80.0
PULSE_MIN = 30.0
GATE_MAX = 300.0
ABSENT_S = 3000.0
FIRST_REQ = 6
CMD_LEAD = 2000.0
EPS = 0.5


def judge(mains, scen, res):
    fails = []
    t_end = mains.t_end
    zs = [t for t, k in mains.zeros()]
    zk = dict((round(t, 3), k) for t, k in mains.zeros())
    kz = dict((k, t) for t, k in mains.zeros())
    absent = mains.absent
    cmd_t = res["uart"]
    cmd_deg = [d for _, d in scen["cmds"]][:len(cmd_t)]

    def alphas(z):
        """Angles allowed for the half-cycle starting at zero z."""
        firm = [d for t, d in zip(cmd_t, cmd_deg) if t <= z - CMD_LEAD]
        soft = [d for t, d in zip(cmd_t, cmd_deg) if z - CMD_LEAD < t <= z]
        out = []
        if firm:
            out.append(firm[-1])
        out += soft
        return out

    def present(t0, t1):
        return all(t1 <= a0 or t0 >= a1 for a0, a1 in absent)

    # conduction intervals
    ons = res["on"]
    offs = sorted(res["off"])
    cond = []
    for t, p, k in ons:
        j = bisect.bisect_right(offs, t)
        cond.append((t, offs[j] if j < len(offs) else t_end + 1e9, k))

    worst = 0.0
    per_half = {}
    for t_on, t_off, k in cond:
        per_half.setdefault(k, []).append(t_on)
        z = kz.get(k)
        if z is None:
            fails.append("turn-on at %.3f ms outside any half-cycle of the line" % (t_on / 1e3))
            continue
        zp, zn = kz.get(k - 1), kz.get(k + 1)
        if zp is not None and present(zp, z):
            h = z - zp
        elif zn is not None:
            h = zn - z
        else:
            continue
        al = alphas(z)
        if not al:
            fails.append("turn-on at %.3f ms before any angle command" % (t_on / 1e3))
            continue
        best = None
        for a in al:
            tc = z + a / 180.0 * h
            prev = [c for c in cond if c[0] < tc and c[1] > tc + EPS and c[0] < t_on]
            if prev:
                te = prev[-1][1]
                err = t_on - te
                ok = -EPS <= err <= LATE_TOL + EPS
                d = 0.0 if ok else err
                why = "%.0f us after the triac stopped conducting (commanded %.3f ms, angle %d, triac still on then)" % (err, tc / 1e3, a)
            else:
                err = t_on - tc
                ok = abs(err) <= ON_TOL + EPS
                d = err
                why = "%+.0f us from the commanded instant %.3f ms (angle %d)" % (err, tc / 1e3, a)
            if best is None or ok or abs(d) < abs(best[1]):
                best = (ok, d, why)
            if ok:
                break
        if abs(best[1]) > abs(worst):
            worst = best[1]
        if not best[0]:
            fails.append("turn-on at %.3f ms: %s" % (t_on / 1e3, best[2]))

    # R2
    starts = [0.0] + [a1 for a0, a1 in absent]
    for i, z in enumerate(zs[:-1]):
        k = zk[round(z, 3)]
        n = len(per_half.get(k, []))
        if n > 1:
            fails.append("%d turn-ons in the half-cycle starting %.3f ms" % (n, z / 1e3))
        zn = zs[i + 1]
        if zn > t_end or not present(z, zn) or kz.get(k + 1) is None:
            continue
        s0 = max(s for s in starts if s <= z)
        nth = sum(1 for x in zs if s0 <= x <= z)
        if nth >= FIRST_REQ and n == 0 and alphas(z):
            fails.append("no turn-on in the half-cycle %.3f-%.3f ms" % (z / 1e3, zn / 1e3))

    # R3, R4
    pulses, up = [], None
    for t, lv in res["gate"]:
        if lv and up is None:
            up = t
        elif not lv and up is not None:
            pulses.append((up, t))
            up = None
    if up is not None:
        pulses.append((up, t_end))
    for a, b in pulses:
        if b - a < PULSE_MIN - EPS and b < t_end:
            fails.append("gate pulse of %.0f us at %.3f ms" % (b - a, a / 1e3))
        for a0, a1 in absent:
            if a0 + ABSENT_S < a < a1:
                fails.append("gate pulse at %.3f ms while the line was absent (since %.3f ms)" % (a / 1e3, a0 / 1e3))
    edges = sorted(set(zs + [a0 for a0, a1 in absent] + [a1 for a0, a1 in absent]))
    for z0, z1 in zip([0.0] + edges, edges + [t_end]):
        on = sum(max(0.0, min(b, z1) - max(a, z0)) for a, b in pulses)
        if on > GATE_MAX + EPS:
            fails.append("gate on for %.0f us in total in the half-cycle %.3f-%.3f ms" % (on, z0 / 1e3, z1 / 1e3))
    summary = "%d turn-ons, worst %+.0f us, %d gate pulses" % (len(cond), worst, len(pulses))
    return not fails, summary, fails
