"""PM-2 bench model: mains phase, H11AA1 zero-cross line (PC8), near-zero window of the triac
sense opto, line dropouts with a phase jump. Everything here is open-loop; the triac and the
motor current are modelled inside Renode (closed loop, pm2_renode.py)."""
import math

DT_US = 20.0
SENSE_V = 20.0


class Mains:
    def __init__(self, s):
        self.s = s
        self.vpk = s["vrms"] * math.sqrt(2.0)
        self.t_end = s["t_end"] * 1e6
        f = s["f"]
        drop = s.get("drop")
        self.absent = []
        if drop:
            self.absent = [(drop[0] * 1e6, (drop[0] + drop[1]) * 1e6)]
        a0, a1, jump = (self.absent[0][0], self.absent[0][1], math.radians(drop[2])) if drop else (None, None, 0.0)
        ph = math.radians(s.get("phase0", 0.0))
        t = 0.0
        pts = []
        while True:
            pts.append((t, ph))
            if t >= self.t_end + DT_US:
                break
            tn = t + DT_US
            for edge in (a0, a1):
                if edge is not None and t < edge < tn:
                    tn = edge
            ph += 2 * math.pi * fhz(f, (t + tn) / 2 * 1e-6) * (tn - t) * 1e-6
            t = tn
        rows = []
        for t, p in pts:
            if a0 is None or t <= a0:
                rows.append((t, p))
            elif t < a1:
                continue
            else:
                rows.append((t, p + jump))
        if a0 is not None:
            i = [r[0] for r in rows].index(a0)
            rows.insert(i + 1, (a0, None))
        self.rows = rows
        self.live = []
        seg = []
        for t, p in rows:
            if p is None:
                if seg:
                    self.live.append(seg)
                seg = []
            else:
                seg.append((t, p))
        if seg:
            self.live.append(seg)

    def t_of_phase(self, seg, p):
        lo, hi = 0, len(seg) - 1
        if p < seg[0][1] or p > seg[-1][1]:
            return None
        while hi - lo > 1:
            m = (lo + hi) // 2
            if seg[m][1] <= p:
                lo = m
            else:
                hi = m
        (t0, p0), (t1, p1) = seg[lo], seg[hi]
        return t0 if p1 == p0 else t0 + (t1 - t0) * (p - p0) / (p1 - p0)

    def crossings(self, base_fn):
        """[(t_us, k, tag)] for phases k*pi + offset given by base_fn(k) -> [(offset, tag)]."""
        out = []
        for seg in self.live:
            k0 = int(math.floor(seg[0][1] / math.pi)) - 1
            k1 = int(math.floor(seg[-1][1] / math.pi)) + 1
            for k in range(k0, k1 + 1):
                for off, tag in base_fn(k):
                    t = self.t_of_phase(seg, k * math.pi + off)
                    if t is not None:
                        out.append((t, k, tag))
        out.sort()
        return out

    def levels(self, p):
        v = self.vpk * math.sin(p)
        return (1 if -self.s["vn"] < v < self.s["vp"] else 0), (1 if abs(v) < SENSE_V else 0)

    def phase_at(self, t):
        for seg in self.live:
            if seg[0][0] <= t <= seg[-1][0]:
                lo, hi = 0, len(seg) - 1
                while hi - lo > 1:
                    m = (lo + hi) // 2
                    if seg[m][0] <= t:
                        lo = m
                    else:
                        hi = m
                (t0, p0), (t1, p1) = seg[lo], seg[hi]
                return p0 if t1 == t0 else p0 + (p1 - p0) * (t - t0) / (t1 - t0)
        return None

    def zeros(self):
        return [(t, k) for t, k, _ in self.crossings(lambda k: [(0.0, 'z')])]

    def events(self):
        """Open-loop events [(t_us, kind, level)]: Z = PC8 raw level, W = |v| below the sense
        threshold, A = line absent. Initial levels at t=0 come first."""
        vp, vn = self.s["vp"], self.s["vn"]
        ap = math.asin(min(1.0, vp / self.vpk))
        an = math.asin(min(1.0, vn / self.vpk))
        aw = math.asin(min(1.0, SENSE_V / self.vpk))

        def zc(k):
            if k % 2 == 0:
                return [(ap, 0), (math.pi - ap, 1)]
            return [(an, 0), (math.pi - an, 1)]

        def win(k):
            return [(aw, 0), (math.pi - aw, 1)]
        ev = [(t, 'Z', lv) for t, k, lv in self.crossings(zc)]
        ev += [(t, 'W', lv) for t, k, lv in self.crossings(win)]
        for a0, a1 in self.absent:
            ev.append((a0, 'A', 1))
            ev.append((a1, 'A', 0))
        for a0, a1 in self.absent:
            p1 = [r for r in self.rows if r[0] == a1 and r[1] is not None][0][1]
            z, w = self.levels(p1)
            ev.append((a1 + 1e-3, 'Z', z))
            ev.append((a1 + 1e-3, 'W', w))
        ev = [e for e in ev if 0.0 < e[0] < self.t_end]
        ev.sort()
        z0, w0 = self.levels(self.live[0][0][1])
        init = [(0.0, 'Z', z0), (0.0, 'W', w0), (0.0, 'A', 0)]
        out = ev
        return init + out


def fhz(prof, t):
    if t <= prof[0][0]:
        return prof[0][1]
    for (t0, f0), (t1, f1) in zip(prof, prof[1:]):
        if t <= t1:
            return f0 + (f1 - f0) * (t - t0) / (t1 - t0) if t1 > t0 else f1
    return prof[-1][1]
