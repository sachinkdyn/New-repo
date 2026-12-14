"""Hidden IG-2 runs: mean-speed profile [(s, rpm)], start angle, load (ripple factor), spark EMI on the crank line.
Speed changes are jerk-limited: the rpm rate ramps between 0 and its level over RAMP_S (cosine), as in the docs."""
import math

RAMP_S = 0.08


def move(t0, r0, r1, rate, ramp=RAMP_S, step=0.004):
    """Points of a jerk-limited speed change from r0 at t0 to r1 at a peak rate of `rate` rpm/s."""
    sgn = 1.0 if r1 > r0 else -1.0
    dv = abs(r1 - r0)
    tr = min(ramp, dv / rate)
    rate_eff = dv / (tr + max(0.0, dv / rate - tr)) if dv / rate > tr else dv / tr
    hold = max(0.0, dv / rate_eff - tr)
    total = 2 * tr + hold if hold > 0 else 2 * tr

    def acc(t):
        if t < tr:
            return rate_eff * 0.5 * (1 - math.cos(math.pi * t / tr))
        if t < tr + hold:
            return rate_eff
        if t < total:
            return rate_eff * 0.5 * (1 + math.cos(math.pi * (t - tr - hold) / tr))
        return 0.0
    pts, v, t = [], r0, 0.0
    while t < total:
        pts.append((t0 + t, v))
        v += sgn * acc(t + step / 2) * step
        t += step
    pts.append((t0 + total, r1))
    return pts


def prof(*segs, end=None):
    """segs: (t, rpm) holds and ('move', r1, rate) changes, in order."""
    pts, t, r = [], 0.0, None
    for s in segs:
        if s[0] == 'move':
            m = move(t, r, s[1], s[2])
            pts += m[1:]
            t, r = m[-1]
        else:
            t, r = s
            pts.append((t, r))
    if end is not None and end > t:
        pts.append((end, r))
    return pts


SCENARIOS = [
    {"name": "crank_start", "load": 1.0, "check": "crank_start", "theta0": 120, "emi": False,
     "prof": prof((0, 0), ('move', 450, 4000), (0.75, 450), ('move', 1500, 4000), end=1.45)},
    {"name": "idle_1500", "load": 1.3, "check": "idle_ripple", "theta0": 200, "emi": False,
     "prof": prof((0, 1500), end=1.0)},
    {"name": "mid_3200", "load": 0.8, "check": "mid_ripple", "theta0": 30, "emi": False,
     "prof": prof((0, 3200), end=0.7)},
    {"name": "high_6800", "load": 1.2, "check": "high_speed", "theta0": 250, "emi": False,
     "prof": prof((0, 6800), end=0.5)},
    {"name": "snap_2000_7000", "load": 1.35, "check": "snap_high", "theta0": 300, "emi": False,
     "prof": prof((0, 2000), (0.3, 2000), ('move', 7000, 15000), end=0.95)},
    {"name": "snap_1300_5000", "load": 1.35, "check": "snap_low", "theta0": 80, "emi": False,
     "prof": prof((0, 1300), (0.35, 1300), ('move', 5000, 10000), end=0.95)},
    {"name": "decel_7000_1500", "load": 0.7, "check": "decel", "theta0": 170, "emi": False,
     "prof": prof((0, 7000), (0.2, 7000), ('move', 1500, 8000), end=1.15)},
    {"name": "stall", "load": 1.0, "check": "stall", "theta0": 10, "emi": False,
     "prof": [(0, 1500)] + move(0.4823, 1500, 0, 22000, ramp=0.006, step=0.001) + [(0.85, 0)]},
    {"name": "emi_2600", "load": 1.1, "check": "emi_steady", "theta0": 140, "emi": True,
     "prof": prof((0, 2600), end=0.7)},
    {"name": "emi_snap", "load": 1.3, "check": "emi_snap", "theta0": 330, "emi": True,
     "prof": prof((0, 2000), (0.3, 2000), ('move', 6000, 12000), end=0.85)},
]
