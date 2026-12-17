"""Fill steps.md from steps.md.in with the sweep and grade results."""
import glob, json, os, re, sys
S = "/tmp/claude-0/s/857981155467/scratchpad"
D = os.path.dirname(os.path.abspath(__file__))

def metrics(dirname):
    worst = ext = gmax = 0.0; pmin = 1e9; first = 0; runs = fails = 0
    for f in glob.glob(os.path.join(S, "sw", dirname, "s*.txt")):
        t = open(f).read()
        runs += 1
        if t.count(" PASS") != 14 or "DONE x" not in t:
            fails += 1
        for m in re.finditer(r"worst (-?[\d.]+) us ext ([\d.]+) us pmin ([\d.]+) us gmax ([\d.]+) us first (\d+)", t):
            w, e, p, g, fz = float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)), int(m.group(5))
            worst = max(worst, abs(w)); ext = max(ext, e); pmin = min(pmin, p); gmax = max(gmax, g); first = max(first, fz)
    return dict(worst=worst, ext=ext, pmin=pmin, gmax=gmax, first=first, runs=runs, fails=fails)

gi, gv, bv, cv = metrics("gold.i"), metrics("gold.v"), metrics("alt_b.v"), metrics("alt_c.v")
print("gold icarus", gi); print("gold verilator", gv); print("alt_b", bv); print("alt_c", cv)
g = {k: max(gi[k], gv[k]) for k in ("worst", "ext", "gmax", "first")}
g["pmin"] = min(gi["pmin"], gv["pmin"])
sc = json.load(open(os.path.join(S, "final_scores.json")))
fmt = lambda x: ("%.3f" % x).rstrip("0").rstrip(".") if x not in (0, 1) else ("%.2f" % x)
vals = {L: fmt(sc["naive_" + L]) for L in "abcdefghijklmnopq"}
vals.update(alt_b=fmt(sc["alt_b"]), alt_c=fmt(sc["alt_c"]),
            gold_worst="%.1f" % g["worst"], gold_ext="%.1f" % g["ext"], gold_pmin="%.1f" % g["pmin"],
            gold_gmax="%.1f" % g["gmax"], gold_first=str(g["first"]),
            altb_worst="%.1f" % bv["worst"], altb_ext="%.1f" % bv["ext"], altb_pmin="%.1f" % bv["pmin"],
            altb_gmax="%.1f" % bv["gmax"],
            gold_i_fail="%d" % gi["fails"], gold_v_fail="%d" % gv["fails"],
            altb_v_fail="%d" % bv["fails"], altc_v_fail="%d" % cv["fails"],
            grade_time=str(sc["grade_time"]))
assert gi["runs"] == 200 and gv["runs"] == 200 and bv["runs"] == 200 and cv["runs"] == 200, (gi, gv, bv, cv)
t = open(os.path.join(D, "steps.md.in")).read()
for k, v in vals.items():
    t = t.replace("{%s}" % k, v)
assert "{" not in re.sub(r"\$\(\(.*?\)\)|\$\{?\w+\}?", "", t).replace("{N}", ""), re.findall(r"\{\w+\}", t)
open(os.path.join(D, "steps.md"), "w").write(t)
print("steps.md written")
