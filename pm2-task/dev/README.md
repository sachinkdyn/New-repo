# PM-2 dev files
- ref/: firmware sources (gold_pm.c, naive_*_pm.c, starter_pm.c and their prj.conf).
- mk.sh <name> <pm.c> <prj.conf>: build one variant with the project's fixed files.
- try.py <elf> [runs]: run the hidden scenarios on one image and print the judge's result.
- grade_all.sh <variants>: grade variants through the kit report.py -> grade.py.
Paths in these scripts point at the local toolchain (/opt/zt); the final/ folder is what gets uploaded.
