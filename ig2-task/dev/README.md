Development sources (not uploaded): the reference and wrong-answer firmware as plain files
(`ref/`, the same code that gold.py / naive_*.py write), and the scripts used to measure them:
- `try.py <elf> [runs]`: runs the hidden scenarios on one image and prints the judge's verdicts;
- `grade_all.sh <variants>`: grades variants in parallel, pinned to 2 CPUs (DOP-like load);
- `e2e.sh`: runs gold.py / naive_*.py and then report.py exactly as the grader box does.
They expect a local toolchain under /opt/zt (Zephyr 4.4.2, SDK 1.0.1, Renode 1.17.0).
Mapping to the uploaded wrong answers: naive_a = naive_a_prj.conf, naive_b = naive_b_ign.c,
naive_c = naive_c_ign.c, naive_d = naive_e_ign.c, naive_e = naive_f_ign.c (naive_d_ign.c is not used).
