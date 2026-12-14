"""Crank model of the IG-2 bench: piecewise-linear mean speed, compression ripple, 12-1 wheel, Hall line."""
import bisect
import math

PITCH = 30.0
TEETH = [(345.0 + PITCH * k) % 360.0 for k in range(11)]
TOOTH_W = 15.0
DT = 5e-6
SAMPLE = 2


def ripple(rpm, load=1.0):
    return load * (0.35 if rpm <= 180.0 / 0.35 else 180.0 / rpm)


def mean_rpm(prof, t):
    if t <= prof[0][0]:
        return prof[0][1]
    if t >= prof[-1][0]:
        return prof[-1][1]
    i = bisect.bisect_right([p[0] for p in prof], t) if not hasattr(prof, "ts") else bisect.bisect_right(prof.ts, t)
    (t0, r0), (t1, r1) = prof[i - 1], prof[i]
    return r0 + (r1 - r0) * (t - t0) / (t1 - t0) if t1 > t0 else r1


class Profile(list):
    def __init__(self, pts):
        super().__init__(pts)
        self.ts = [p[0] for p in pts]


def omega(prof, t, th, load):
    r = mean_rpm(prof, t)
    return r * 6.0 * (1.0 - ripple(r, load) * math.cos(math.radians(th)))


class Run:
    def __init__(self, prof, theta0, load=1.0):
        prof = Profile(prof)
        self.prof = prof
        self.t_end = prof[-1][0]
        th, t = float(theta0), 0.0
        self.ts, self.ths = [0.0], [th]
        self.edges = []
        marks = sorted([(a, 0, k + 1) for k, a in enumerate(TEETH)] + [((a + TOOTH_W) % 360.0, 1, k + 1) for k, a in enumerate(TEETH)])
        n = 0
        while t < self.t_end:
            w1 = omega(prof, t, th, load)
            w2 = omega(prof, t + DT / 2, th + w1 * DT / 2, load)
            th2 = th + w2 * DT
            if th2 > th:
                for a, lv, k in marks:
                    base = math.floor((th - a) / 360.0)
                    if math.floor((th2 - a) / 360.0) > base:
                        x = (base + 1) * 360.0 + a
                        self.edges.append((t + DT * (x - th) / (th2 - th), lv, k, x))
            t, th = t + DT, th2
            n += 1
            if n % SAMPLE == 0:
                self.ts.append(t)
                self.ths.append(th)
        self.edges.sort()
        self.falls = [(e[0], e[2], e[3]) for e in self.edges if e[1] == 0]

    def theta(self, t):
        i = bisect.bisect_left(self.ts, t)
        if i <= 0:
            return self.ths[0]
        if i >= len(self.ts):
            return self.ths[-1]
        f = (t - self.ts[i - 1]) / (self.ts[i] - self.ts[i - 1])
        return self.ths[i - 1] + f * (self.ths[i] - self.ths[i - 1])

    def line_events(self):
        """[(t_us, level)] of the Hall line: low while a tooth passes; first entry is the level at t=0."""
        th0 = self.ths[0] % 360.0
        low = any((th0 - a) % 360.0 < TOOTH_W for a in TEETH)
        ev = [(0.0, 0 if low else 1)]
        for t, lv, k, x in self.edges:
            ev.append((t * 1e6, lv))
        return ev


ADV_MAP = [(1200, 15.0), (2000, 22.0), (3000, 27.0), (4000, 30.0), (5000, 32.0)]


def advance(rpm):
    if rpm <= ADV_MAP[0][0]:
        return ADV_MAP[0][1]
    for (r0, a0), (r1, a1) in zip(ADV_MAP, ADV_MAP[1:]):
        if rpm <= r1:
            return a0 + (a1 - a0) * (rpm - r0) / (r1 - r0)
    return ADV_MAP[-1][1]
