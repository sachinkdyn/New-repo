"""Build pm2-rtl/final from dev/: one folder per builder screen."""
import os, shutil
D = os.path.dirname(os.path.abspath(__file__))
F = os.path.join(D, "..", "final")
shutil.rmtree(F, ignore_errors=True)

def w(rel, text):
    p = os.path.join(F, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(text)

def cp(src, rel):
    p = os.path.join(F, rel); os.makedirs(os.path.dirname(p), exist_ok=True); shutil.copy(os.path.join(D, src), p)

def answer(src, doc):
    v = open(os.path.join(D, src)).read()
    assert "'''" not in v
    return '"""%s"""\nopen("/app/data/design.v", "w").write(r\'\'\'%s\'\'\')\n' % (doc, v)

cp("rtl/starter.v", "3_environment/design.v")
for f in ["tb_smoke.v", "Makefile", "PM-2_supply_and_zero_cross.txt", "PM-2_triac_gate_and_load.txt"]:
    cp("data/" + f, "3_environment/" + f)
cp("PROMPT.md", "4_prompt/PROMPT.md")
cp("CONTEXT.md", "4_prompt/CONTEXT.md")
cp("TITLE.txt", "4_prompt/TITLE.txt")
cp("steps.md", "5.1_your_steps/steps.md")
w("5.2_correct_answer/gold.py", answer("rtl/gold.v", "The changed design (reference, rev B)."))
notes = {}
for line in open(os.path.join(D, "ref", "mk.py")):
    pass
for L in "abcdefghijklmnopq":
    src = "ref/naive_%s.v" % L
    first = open(os.path.join(D, src)).readline().strip().lstrip("/ ").strip()
    w("5.3_common_mistakes/naive_%s.py" % L, answer(src, first))
cp("verifier/rtl.json", "5.4_verifier/rtl.json")
cp("verifier/tb_hidden.sv", "5.4_verifier/tb_hidden.sv")
w("5.4_verifier/alt_b.py", answer("rtl/alt_b.v", "Second correct design (alt_b): acts at the far end of every limit."))
w("5.4_verifier/alt_c.py", answer("rtl/alt_c.v", "Third correct design (alt_c): zero from the peaks, sequential divider."))
cp("verifier/report.py", "local_only/report.py")
cp("verifier/report.py", "5.4_template_restore/report.py")
cp("Dockerfile.template", "5.4_template_restore/Dockerfile")
cp("grade.sh", "local_only/grade.sh")
cp("README_upload.md", "README.md")
print("ok")
