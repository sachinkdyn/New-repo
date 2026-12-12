#ifndef RIG_H
#define RIG_H
#include <stdint.h>

/* Bench rig: a model of the SG-4 gate leaf and the MD-40 drive, so the unit can run on the
   bench without the real gate. It produces the limit-switch and FAULT inputs. On the real
   unit these come from the switches and the drive; the model follows /app/data/task/MD-40_extract.txt
   and /app/data/task/SG-4_mechanics.txt. */

void rig_init(void);
/* Advance the rig to now_ms with the outputs that have been applied since the last call. */
void rig_advance(uint32_t now_ms);
/* The outputs main.c has just applied at now_ms (GATE_EN / GATE_DIR / GATE_BRK bits). */
void rig_apply(uint32_t now_ms, int out);
int rig_closed_lim(void);
int rig_open_lim(void);
int rig_fault(void);

#endif
