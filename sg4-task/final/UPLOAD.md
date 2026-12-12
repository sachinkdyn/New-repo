# SG-4 task: DOP builder mein kya kahan daalna hai

Task: `task-94a8ab69` (Zephyr on Renode brief). Box settings mat badlo.

| Builder step | Kya karna hai | File |
|---|---|---|
| 3.1 Title | `SG-4 slide gate: controller for the MD-40 drive` | |
| 3.2 Context | khaali chhod do | |
| 3.3 Prompt | poora text paste karo | `4_prompt/PROMPT.md` |
| 4 Files | `environment/data/task/` folder bana kar usme teeno upload karo (model ko `/app/data/task/` mein milti hain) | `3_files/sg4.zip`, `3_files/MD-40_extract.txt`, `3_files/SG-4_mechanics.txt` |
| 4 Hooks | setup hook | `3_hooks/setup.sh` |
| 5.1 Your steps | paste karo | `5.1_steps/steps.md` |
| 5.2 Correct answer | upload karo; answer path: `/app/sg4/` | `5.2_correct_answer/gold.py` |
| 5.3 Common mistakes | teeno upload karo | `5.3_common_mistakes/naive_a.py`, `naive_b.py`, `naive_c.py` |
| 5.4 Verifier | is folder ki **saari 21 files** flat upload karo (koi folder nahi) | `5.4_verifier/*` |
| 6 Verify | dabao; SOUND aana chahiye | |
| 7 Run | sirf tum dabaoge | |

Expected scores (is machine par asli grader se measure kiye):
gold 1.00, naive_a 0.75, naive_b 0.75, naive_c 0.375, starter 0.00. Ek grade ~2 minute.

Verify mein kuch fail ho toh error ka screenshot bhejo.
