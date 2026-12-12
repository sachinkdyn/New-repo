"""SG-4 rules, recomputed from a run log (renode_run.py format) and nothing else.

The leaf and the MD-40 are replayed from the recorded EN / DIR / BRK edges with the
MD-40 extract's rates, then every requirement of the change request is checked against
that replay and the rig lines that were sent (I lines). Times in the log are us.

check(log_text, run_s) -> list of failure strings (empty = the run passes).
"""
TRAVEL = 2500.0
V_MAX = 250.0
A_RUN = 250.0 / 1.5
A_COAST = 250.0 / 1.8
A_BRAKE = 250.0 / 0.4
V_STOPPED = 2.0
SETUP_S = 0.200
HEAT_TRIP = 1.5
HEAT_COOL = 0.02
DT = 0.0001

# requirement limits and the allowances stated in the prompt
STOP_S = 0.050 + 0.002        # EN low after a press while running, or after a limit make
START_S = 2.5 + 0.002         # a press that asks for a run
REV_S = 2.0 + 0.002           # safety reversal
STOP_MM = 200.0 + 2.0
AUTO_S, CLEAR_S, AUTO_WIN = 15.0, 5.0, 0.5
TOL = 0.002


def parse(text):
    inj, edges = [], []
    for line in text.splitlines():
        a = line.split()
        if not a:
            continue
        try:
            if a[0] == 'I':
                inj.append((int(a[1]) / 1e6, ' '.join(a[2:])))
            elif a[0] == 'E' and a[2] in ('EN', 'DIR', 'BRK'):
                edges.append((int(a[1]) / 1e6, a[2], int(a[3])))
            elif a[0] == 'TIMEOUT':
                inj.append((-1.0, 'TIMEOUT'))
        except (IndexError, ValueError):
            pass
    return inj, edges


class Leaf:
    """Replay of the leaf and the drive from the pin edges."""

    def __init__(self):
        self.t = 0.0
        self.pos = 0.0
        self.v = 0.0
        self.heat = 0.0
        self.pins = {'EN': 0, 'DIR': 0, 'BRK': 0}
        self.dir_t = 0.0
        self.trip = None
        self.arrivals = []        # (t, 'C' or 'O')
        self.min_track = []       # [t0, pos0, min_pos, open] while a stop is measured

    def _step(self, dt):
        en = self.pins['EN'] and not self.trip
        brk = self.pins['BRK'] and not self.trip
        s = 1.0 if self.pins['DIR'] else -1.0
        sp, sg = abs(self.v), (1.0 if self.v > 0 else (-1.0 if self.v < 0 else 0.0))
        before = self.pos
        if en and not brk and sg in (s, 0.0):
            n = min(V_MAX, sp + A_RUN * dt)
            if n == V_MAX and sp < V_MAX:
                ta = (V_MAX - sp) / A_RUN
                d = (sp + V_MAX) / 2 * ta + V_MAX * (dt - ta)
            else:
                d = (sp + n) / 2 * dt
            self.pos += s * d
            self.v = s * n
        elif sp > 0:
            a = A_BRAKE if brk else A_COAST
            n, tt = sp - a * dt, dt
            if n < 0:
                n, tt = 0.0, sp / a
            self.pos += sg * (sp + n) / 2 * tt
            if brk:
                self.heat += (sp * sp - n * n) / (V_MAX * V_MAX)
            self.v = sg * n
        if self.pos <= 0.0:
            self.pos = 0.0
            self.v = min(self.v, 0.0) if self.v > 0 else 0.0
        if self.pos >= TRAVEL:
            self.pos = TRAVEL
            self.v = 0.0 if self.v > 0 else self.v
        self.heat = max(0.0, self.heat - HEAT_COOL * dt)
        if self.heat > HEAT_TRIP and not self.trip:
            self.trip = (self.t + dt, 'the brake resistor overheated (heat %.2f > 1.5)' % self.heat)
        for e, at in (('C', self.pos <= 0.0), ('O', self.pos >= TRAVEL)):
            was = before <= 0.0 if e == 'C' else before >= TRAVEL
            if at and not was:
                self.arrivals.append((self.t + dt, e))
        for m in self.min_track:
            if m[3]:
                m[2] = min(m[2], self.pos)
                if self.v >= 0.0 and self.t + dt > m[0]:
                    m[3] = False

    def advance(self, t):
        while self.t < t - 1e-12:
            dt = min(DT, t - self.t)
            self._step(dt)
            self.t += dt

    def apply(self, t, pin, level):
        if self.pins[pin] == level:
            return
        if pin == 'DIR':
            if abs(self.v) >= V_STOPPED and not self.trip:
                self.trip = (t, 'DIR changed while the motor turned at %.0f mm/s' % abs(self.v))
            self.dir_t = t
        if pin == 'EN' and level and t - self.dir_t < SETUP_S - 1e-6 and not self.trip:
            self.trip = (t, 'EN rose %.0f ms after a DIR change' % ((t - self.dir_t) * 1000))
        self.pins[pin] = level
        if self.pins['EN'] and self.pins['BRK'] and not self.trip:
            self.trip = (t, 'EN and BRK were high together')


def check(text, run_s):
    inj, edges = parse(text)
    fails = []
    if any(s == 'TIMEOUT' for _, s in inj):
        return ['the run did not finish in its wall-clock limit']
    inj = sorted(inj)
    # merge: injections, then edges, in time order (an injection sorts before an edge at the same time)
    ev = [(t, 0, 'I', s, None) for t, s in inj] + [(t, 1, 'E', p, lv) for t, p, lv in edges]
    ev.sort(key=lambda e: (e[0], e[1]))
    leaf = Leaf()
    st = {
        'running': False, 'run_dir': None, 'last_dir': 0, 'end': 'C', 'count': 0, 'shutdown': False,
        'beam': False, 'clear_t': 0.0, 'auto_t': None,
    }
    pend = []          # dict(dir, by, kind, after)
    stops = []         # dict(by, why)  EN must fall by 'by'
    allow_stop = []    # reasons a run may end: times from which an EN fall is allowed
    tracks = []        # (t_break, pos0, track list ref, what)
    done_arr = 0

    def fail(t, why):
        fails.append('%.3f s: %s' % (t, why))

    def at_rest_end():
        if abs(leaf.v) > 0.0:
            return None
        if leaf.pos <= 0.0:
            return 'C'
        if leaf.pos >= TRAVEL:
            return 'O'
        return None

    def due(t):
        """obligations whose time has passed by t"""
        for p in list(pend):
            if t > p['by'] + 1e-9:
                fail(p['by'], 'no %s run by this time (%s)' % ('open' if p['dir'] else 'close', p['kind']))
                pend.remove(p)
        for s in list(stops):
            if t > s['by'] + 1e-9:
                fail(s['by'], 'EN still high (%s)' % s['why'])
                stops.remove(s)
        if st['auto_t'] is not None and not st['running'] and not st['beam']:
            T = max(st['auto_t'] + AUTO_S, st['clear_t'] + CLEAR_S)
            if t > T + AUTO_WIN + TOL:
                fail(T + AUTO_WIN, 'the gate did not close by itself (auto-close due at %.3f s)' % T)
                st['auto_t'] = None

    def arrivals_until(t):
        nonlocal done_arr
        while done_arr < len(leaf.arrivals) and leaf.arrivals[done_arr][0] <= t:
            ta, e = leaf.arrivals[done_arr]
            done_arr += 1
            st['count'] = 0
            st['end'] = e
            if st['running'] and st['run_dir'] == (1 if e == 'O' else 0):
                stops.append({'by': ta + STOP_S, 'why': 'the leaf reached the %s end' % ('open' if e == 'O' else 'closed')})
                allow_stop.append(ta)
            if e == 'O' and not st['shutdown']:
                st['auto_t'] = ta
            for p in list(pend):
                if p['kind'] == 'safety reversal' and e == 'O':
                    pend.remove(p)

    for t, _, kind, what, lv in ev:
        if t < 0:
            continue
        leaf.advance(t)
        arrivals_until(t)
        due(t)
        if leaf.trip and leaf.trip[0] <= t:
            break
        if kind == 'I':
            if what == 'BTN':
                if st['running']:
                    stops.append({'by': t + STOP_S, 'why': 'a button press stopped the run'})
                    allow_stop.append(t)
                    st['auto_t'] = None
                    continue
                end = at_rest_end()
                if st['shutdown']:
                    want = 1
                    st['shutdown'] = False
                elif any(p['kind'] == 'safety reversal' for p in pend):
                    continue                      # already reversing to open
                elif pend:
                    continue
                elif end == 'C':
                    want = 1
                elif end == 'O':
                    want = 0
                else:
                    want = 1 - st['last_dir']
                if want == 0 and st['beam']:
                    continue                      # never begin closing into the beam: ignored
                st['auto_t'] = None
                pend.append({'dir': want, 'by': t + START_S, 'kind': 'button press at %.3f s' % t, 'after': t})
            elif what in ('EYE 1', 'EYE 0'):
                br = what == 'EYE 1'
                if br and not st['beam']:
                    if leaf.v <= -V_STOPPED:
                        st['count'] += 1
                        tr = [t, leaf.pos, leaf.pos, True]
                        leaf.min_track.append(tr)
                        tracks.append((t, tr))
                        allow_stop.append(t)
                        pend[:] = []
                        if st['count'] >= 2:
                            st['shutdown'] = True
                        else:
                            pend.append({'dir': 1, 'by': t + REV_S, 'kind': 'safety reversal', 'after': t})
                        st['auto_t'] = None
                    else:
                        for p in list(pend):
                            if p['dir'] == 0:
                                pend.remove(p)       # never begin closing into the beam
                if not br and st['beam']:
                    st['clear_t'] = t
                st['beam'] = br
        else:
            pin = what
            dir_now = leaf.pins['DIR']
            for t2, _, k2, w2, l2 in ev:          # a DIR edge in the same tick counts with this EN edge
                if k2 == 'E' and w2 == 'DIR' and abs(t2 - t) < 1e-4:
                    dir_now = l2
            leaf.apply(t, pin, lv)
            if leaf.trip and leaf.trip[0] <= t:
                break
            if pin == 'EN' and lv == 1:
                d = dir_now
                if d == 0 and st['beam']:
                    fail(t, 'a close run started while the beam was broken')
                ok = None
                for p in pend:
                    if p['dir'] == d and p['after'] - TOL <= t <= p['by'] + 1e-9:
                        ok = p
                        break
                if ok is None and d == 0 and st['auto_t'] is not None and not st['beam']:
                    T = max(st['auto_t'] + AUTO_S, st['clear_t'] + CLEAR_S)
                    if T - TOL <= t <= T + AUTO_WIN + TOL:
                        ok = 'auto'
                    else:
                        fail(t, 'auto-close run at the wrong time (due %.3f to %.3f s)' % (T, T + AUTO_WIN))
                        ok = 'auto'
                if ok is None:
                    fail(t, 'a %s run started that nothing asked for' % ('open' if d else 'close'))
                elif ok != 'auto':
                    pend.remove(ok)
                pend[:] = [p for p in pend if p['dir'] == d]
                for p in list(pend):
                    pend.remove(p)
                st['running'] = True
                st['run_dir'] = d
                st['last_dir'] = d
                st['auto_t'] = None
            elif pin == 'EN' and lv == 0 and st['running']:
                st['running'] = False
                if stops:
                    stops.pop(0)
                elif not allow_stop and min(leaf.pos, TRAVEL - leaf.pos) > 2.0:
                    fail(t, 'the run stopped with no press, end or beam break to stop it')
                allow_stop[:] = []
    end_t = run_s
    leaf.advance(end_t)
    arrivals_until(end_t)
    due(end_t)
    if leaf.trip:
        fail(leaf.trip[0], 'MD-40 tripped: ' + leaf.trip[1])
    for t0, tr in tracks:
        if tr[1] - tr[2] > STOP_MM + 1e-9:
            fail(t0, 'after the beam broke the leaf ran %.1f mm further toward closed' % (tr[1] - tr[2]))
    return fails
