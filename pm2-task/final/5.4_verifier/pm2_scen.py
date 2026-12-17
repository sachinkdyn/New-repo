"""Hidden PM-2 runs. f: [(s, Hz)] piecewise linear; vrms; vp/vn: H11AA1 switching thresholds on
the positive / negative half (V); phi: lag of the load current (deg, 0 = heater); glitch:
(delay us, length us) of the PC8 pulse a turn-on near a zero causes on the site's line, or None;
drop: (start s, length s, phase jump deg) or None; cmds: [(s, angle)]."""

SCENARIOS = [
    {"name": "heater_207_50", "f": [(0, 50.0)], "vrms": 207, "vp": 36, "vn": 65, "phi": 0,
     "glitch": None, "drop": None, "phase0": 100, "t_end": 0.55,
     "cmds": [(0.005, 90), (0.21, 40), (0.37, 140)]},
    {"name": "heater_253_60", "f": [(0, 60.0)], "vrms": 253, "vp": 64, "vn": 37, "phi": 0,
     "glitch": (2.5, 15.0), "drop": None, "phase0": 10, "t_end": 0.5,
     "cmds": [(0.005, 26), (0.26, 120)]},
    {"name": "generator_drift", "f": [(0, 47.5), (0.15, 47.5), (0.75, 48.7)], "vrms": 228, "vp": 40, "vn": 62,
     "phi": 12, "glitch": None, "drop": None, "phase0": 250, "t_end": 0.75,
     "cmds": [(0.005, 70), (0.3, 110), (0.55, 50)]},
    {"name": "motor_full", "f": [(0, 50.0)], "vrms": 230, "vp": 50, "vn": 55, "phi": 55,
     "glitch": (2.0, 18.0), "drop": None, "phase0": 300, "t_end": 0.5,
     "cmds": [(0.005, 32)]},
    {"name": "motor_steps", "f": [(0, 50.0)], "vrms": 220, "vp": 52, "vn": 49, "phi": 38,
     "glitch": (3.0, 25.0), "drop": None, "phase0": 45, "t_end": 0.7,
     "cmds": [(0.005, 120), (0.2, 35), (0.4, 75), (0.55, 24)]},
    {"name": "motor_60", "f": [(0, 60.0)], "vrms": 240, "vp": 47, "vn": 51, "phi": 62,
     "glitch": (1.5, 12.0), "drop": None, "phase0": 170, "t_end": 0.5,
     "cmds": [(0.005, 48), (0.25, 21)]},
    {"name": "transfer_heater", "f": [(0, 50.0)], "vrms": 232, "vp": 37, "vn": 64, "phi": 0,
     "glitch": None, "drop": (0.27, 0.06, 117), "phase0": 70, "t_end": 0.6,
     "cmds": [(0.005, 60)]},
    {"name": "transfer_motor", "f": [(0, 50.0)], "vrms": 215, "vp": 63, "vn": 38, "phi": 45,
     "glitch": (2.5, 20.0), "drop": (0.233, 0.025, 250), "phase0": 200, "t_end": 0.55,
     "cmds": [(0.005, 40)]},
    {"name": "site_high_power", "f": [(0, 50.0)], "vrms": 245, "vp": 52, "vn": 56, "phi": 8,
     "glitch": (3.5, 28.0), "drop": None, "phase0": 20, "t_end": 0.5,
     "cmds": [(0.005, 25), (0.25, 157)]},
    {"name": "combined_60", "f": [(0, 60.0), (0.3, 60.0), (0.65, 61.0)], "vrms": 210, "vp": 38, "vn": 63,
     "phi": 33, "glitch": (2.0, 22.0), "drop": (0.31, 0.04, 80), "phase0": 120, "t_end": 0.65,
     "cmds": [(0.005, 27), (0.45, 90)]},
]
