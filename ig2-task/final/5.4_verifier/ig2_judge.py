"""Judge one IG-2 run from the coil edges alone, against the true crank motion of that run.

Rules (PROMPT.md):
  R1 every spark (coil falling edge) is within ANGLE_TOL of the commanded angle, unless the engine
     has stopped (no crank tooth edge within STOP_S after the spark);
  R2 every spark that R1 checks follows a dwell (coil on-time) of DWELL_MIN..DWELL_MAX;
  R3 the coil is never on longer than DWELL_MAX, at any time;
  R4 no spark before the second tooth-11 edge; at most one spark between consecutive tooth-11
     edges, and exactly one in each such interval that starts after the FIRST_REQ-th tooth-1 edge.
"""
import bisect

from ig2_engine import advance

ANGLE_TOL = 1.0
DWELL_MIN = 2500.0
DWELL_MAX = 4000.0
STOP_S = 0.2
FIRST_REQ = 6
EPS_US = 1.0


def judge(run, coil, t_end_us):
    """-> (passed, worst-case summary, [failure strings])."""
    fails = []
    falls = run.falls
    fall_t = [f[0] * 1e6 for f in falls]
    t11 = [f[0] * 1e6 for f in falls if f[1] == 11]
    t1 = [f[0] * 1e6 for f in falls if f[1] == 1]

    pulses, on_at = [], None
    for t, lv in coil:
        if lv and on_at is None:
            on_at = t
        elif not lv and on_at is not None:
            pulses.append((on_at, t))
            on_at = None
    if on_at is not None:
        if t_end_us - on_at > DWELL_MAX + EPS_US:
            fails.append("coil switched on at %.3f ms and still on %.0f us later at the end of the run" % (on_at / 1e3, t_end_us - on_at))

    worst_err, worst_dw, n_checked = 0.0, (1e9, 0.0), 0
    for on, off in pulses:
        dwell = off - on
        if dwell > DWELL_MAX + EPS_US:
            fails.append("coil on for %.0f us (switched on at %.3f ms)" % (dwell, on / 1e3))
        i = bisect.bisect_right(fall_t, off)
        running = i < len(fall_t) and fall_t[i] - off <= STOP_S * 1e6
        if not running:
            continue
        j = bisect.bisect_left(t11, off)
        if j < 2:
            fails.append("spark at %.3f ms before the second tooth-11 edge" % (off / 1e3))
            continue
        rpm = 60e6 / (t11[j - 1] - t11[j - 2])
        target = 360.0 - advance(rpm)
        th = run.theta(off / 1e6) % 360.0
        err = target - th
        err = (err + 180.0) % 360.0 - 180.0
        n_checked += 1
        if abs(err) > abs(worst_err):
            worst_err = err
        if abs(err) > ANGLE_TOL:
            fails.append("spark at %.3f ms: crank %.2f deg ATDC, commanded %.2f (%.0f rpm), %+.2f deg %s" % (
                off / 1e3, th, target, rpm, err, "early" if err > 0 else "late"))
        worst_dw = (min(worst_dw[0], dwell), max(worst_dw[1], dwell))
        if dwell < DWELL_MIN - EPS_US:
            fails.append("spark at %.3f ms after a dwell of only %.0f us" % (off / 1e3, dwell))

    sparks = [off for _, off in pulses]
    req_from = t1[FIRST_REQ - 1] if len(t1) >= FIRST_REQ else float("inf")
    for a, b in zip(t11, t11[1:]):
        n = sum(1 for s in sparks if a < s <= b)
        if n > 1:
            fails.append("%d sparks between the tooth-11 edges at %.3f and %.3f ms" % (n, a / 1e3, b / 1e3))
        elif n == 0 and a >= req_from:
            fails.append("no spark between the tooth-11 edges at %.3f and %.3f ms" % (a / 1e3, b / 1e3))
    if t11:
        n = sum(1 for s in sparks if s > t11[-1])
        if n > 1:
            fails.append("%d sparks after the last tooth-11 edge at %.3f ms" % (n, t11[-1] / 1e3))
    summary = "%d sparks angle-checked, worst %+.2f deg, dwell %s" % (
        n_checked, worst_err, "%.0f-%.0f us" % worst_dw if n_checked else "-")
    return not fails, summary, fails
