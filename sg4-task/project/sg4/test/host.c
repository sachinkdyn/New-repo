/* Fast host run of gate.c with the bench rig, no Renode and no CPU-time effects.
   usage: host <scenario.txt> [run_s]   (same scenario format as renode_run.py)
   Prints the same log format as renode_run.py: I / E lines, times in us. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include "../src/gate.h"
#include "../src/rig.h"

#define MAXR 4096
static struct { long t; char s[24]; } row[MAXR];

int main(int argc, char **argv)
{
	FILE *f = fopen(argv[1], "r");
	char buf[128];
	int n = 0, k = 0, level = 0, fault_seen = 0;
	struct gate_in in = {0};
	const char *pn[3] = {"EN", "DIR", "BRK"};

	if (!f) return 1;
	while (fgets(buf, sizeof buf, f) && n < MAXR) {
		char *h = strchr(buf, '#');
		long t;
		int off;

		if (h) *h = 0;
		if (sscanf(buf, "%ld %n", &t, &off) < 1) continue;
		row[n].t = t;
		snprintf(row[n].s, sizeof row[n].s, "%s", buf + off);
		row[n].s[strcspn(row[n].s, "\r\n")] = 0;
		n++;
	}
	long end = argc > 2 ? (long)(atof(argv[2]) * 1000) : (n ? row[n - 1].t : 0) + 30000;

	rig_init();
	gate_init();
	for (long now = 1; now <= end; now++) {
		rig_advance((uint32_t)now);
		in.btn = 0;
		while (k < n && row[k].t <= now - 1) {      /* a line sent in the last ms is read now */
			printf("I %ld %s\n", row[k].t * 1000, row[k].s);
			if (!strcmp(row[k].s, "BTN")) in.btn = 1;
			else if (!strcmp(row[k].s, "EYE 1")) in.beam_broken = 1;
			else if (!strcmp(row[k].s, "EYE 0")) in.beam_broken = 0;
			k++;
		}
		in.closed_lim = (uint8_t)rig_closed_lim();
		in.open_lim = (uint8_t)rig_open_lim();
		in.drive_fault = (uint8_t)rig_fault();
		int v = gate_tick((uint32_t)now, &in) & 7;

		for (int i = 0; i < 3; i++)
			if ((level ^ v) & (1 << i) && !(v & (1 << i))) printf("E %ld %s 0\n", now * 1000, pn[i]);
		for (int i = 0; i < 3; i++)
			if ((level ^ v) & (1 << i) && (v & (1 << i))) printf("E %ld %s 1\n", now * 1000, pn[i]);
		level = v;
		rig_apply((uint32_t)now, v);
		if (rig_fault() && !fault_seen) {
			fault_seen = 1;
			printf("M %ld MD-40 FAULT\n", now * 1000);
		}
	}
	return 0;
}
