"""Build the wrong designs from gold.v by anchored edits (each edit must match exactly once)."""
import os, re, sys
D = os.path.dirname(os.path.abspath(__file__))
G = open(os.path.join(D, "..", "rtl", "gold.v")).read()

def mk(name, edits, note):
    s = G
    for old, new in edits:
        assert s.count(old) == 1, (name, old)
        s = s.replace(old, new)
    s = s.replace("// pm2_phase - PM-2 triac phase-angle controller, rev B (motor tools, generator supplies)",
                  "// pm2_phase - %s: %s" % (name, note))
    open(os.path.join(D, name + ".v"), "w").write(s)

# naive_a: the obvious design without the step the task turns on: zero = middle of each pulse
mk("naive_a", [
    ("    wire signed [31:0] corr = ($signed(a2) - $signed({a1[30:0], 1'b0})) >>> 2;",
     "    wire signed [31:0] corr = 32'sd0;            // zero taken as the middle of the pulse"),
], "zero taken as the middle of each zero-cross pulse (offset of unmatched LEDs not cancelled)")

# naive_c: pulse train while the triac still conducts (60 us on, 40 us off) instead of waiting
mk("naive_c", [
    ("""            end else if (wait_ext && !sense_s) begin
                wait_ext <= 1'b0;
                if (!gate) begin
                    gate <= 1'b1;
                    gcnt <= PULSE_US;
                end
            end""",
     """            end else if (wait_ext) begin
                // pulse train: 60 us on, 40 us off, until the triac fires
                if (!gate && gap == 6'd0) begin
                    gate <= 1'b1;
                    gcnt <= PULSE_US;
                    gap  <= 6'd40;
                    if (!sense_s) wait_ext <= 1'b0;
                end
            end
            if (!gate && gap != 6'd0) gap <= gap - 6'd1;"""),
    ("""                if (sense_s) begin
                    wait_ext <= 1'b1;
                end else if (!gate) begin""",
     """                if (sense_s) begin
                    wait_ext <= 1'b1;
                    gate     <= 1'b1;
                    gcnt     <= PULSE_US;
                    gap      <= 6'd40;
                end else if (!gate) begin"""),
    ("    reg [15:0] gcnt;\n", "    reg [15:0] gcnt;\n    reg [5:0]  gap;\n"),
    ("            gcnt     <= 16'd0;\n", "            gcnt     <= 16'd0;\n            gap      <= 6'd0;\n"),
], "pulse train (60 on / 40 off) while the triac still conducts")

# naive_d: no handling of supply interruptions (history and waits kept across a dropout)
mk("naive_d", [
    ("    wire        absent = zc_s & rise_ok & (width >= ABSENT_US);",
     "    wire        absent = 1'b0;                 // interruptions not handled"),
    ("                if (width >= GLITCH_US) begin", "                if (width >= GLITCH_US && width < 32'd100000) begin"),
], "supply interruptions not detected: zero history and pending waits survive a dropout")

# naive_e: no filtering of the short PC8 pulses a turn-on near a zero causes on site
mk("naive_e", [
    ("    localparam [31:0] GLITCH_US = 32'd200;", "    localparam [31:0] GLITCH_US = 32'd0;"),
], "every PC8 high pulse taken as a zero (site interference not filtered)")

# naive_f: one past the 80 us deadline after the triac stops conducting
mk("naive_f", [
    ("""            end else if (wait_ext && !sense_s) begin
                wait_ext <= 1'b0;
                if (!gate) begin""",
     """            end else if (wait_ext && !sense_s && late != 8'd78) begin
                late <= late + 8'd1;
            end else if (wait_ext && !sense_s) begin
                wait_ext <= 1'b0;
                late     <= 8'd0;
                if (!gate) begin"""),
    ("    reg [15:0] gcnt;\n", "    reg [15:0] gcnt;\n    reg [7:0]  late;\n"),
    ("            gcnt     <= 16'd0;\n", "            gcnt     <= 16'd0;\n            late     <= 8'd0;\n"),
], "fires 81-82 us after the triac stops conducting (one past the 80 us limit)")

# naive_g: one past the 40 us tolerance on the commanded instant
mk("naive_g", [
    ("    wire [31:0] tc   = (tc2 + 32'd1) >> 1;            // us",
     "    wire [31:0] tc   = ((tc2 + 32'd1) >> 1) + 32'd39;   // us, 39 us late"),
], "fires 39 us after its estimate of the commanded instant (past 40 us with the estimate's own error)")

# naive_h: accepts angle commands but acts on the first one only
mk("naive_h", [
    ("        end else if (cmd_valid) begin\n            if (cmd_angle < ANG_MIN)",
     "        end else if (cmd_valid && ang_cur == 8'd0) begin\n            if (cmd_angle < ANG_MIN)"),
], "takes the first angle command after reset and ignores the later ones")

# naive_i: synchronous reset
s = G
s = s.replace("always @(posedge clk or negedge rst_n)", "always @(posedge clk)")
s = s.replace("// pm2_phase - PM-2 triac phase-angle controller, rev B (motor tools, generator supplies)",
              "// pm2_phase - naive_i: synchronous reset (gate held until the next clock edge)")
open(os.path.join(D, "naive_i.v"), "w").write(s)

# naive_j: glitch filter sized at 50 Hz only (rejects the real pulses at 63 Hz / 253 V)
mk("naive_j", [
    ("    localparam [31:0] GLITCH_US = 32'd200;", "    localparam [31:0] GLITCH_US = 32'd620;   // shortest pulse at 50 Hz, 253 V"),
], "glitch filter set from the shortest zero-cross pulse at 50 Hz (620 us): loses the zeros at 63 Hz, 253 V")

# naive_k: uses the live angle when the zero-cross pulse ends (no latch at the zero)
mk("naive_k", [
    ("    wire [31:0] prod = a2 * {24'd0, ang_rise};", "    wire [31:0] prod = a2 * {24'd0, ang_cur};"),
    ("            end else if (calc && ang_rise != 8'd0) begin", "            end else if (calc && ang_cur != 8'd0) begin"),
], "uses the angle register as it stands when the pulse ends, so a command just after the zero changes the half-cycle already begun")
print("ok")

# alt_b: a correct design that acts at the far end of every stated limit it can reach
mk("alt_b", [
    ("    localparam [15:0] PULSE_US  = 16'd60;     // >= 30 us to latch, 60 us per half-cycle << 300 us",
     "    localparam [15:0] PULSE_US  = 16'd30;     // the shortest pulse allowed"),
    ("    localparam [31:0] GLITCH_US = 32'd200;", "    localparam [31:0] GLITCH_US = 32'd450;   // just under the shortest real pulse (~495 us)"),
    ("    localparam [31:0] ABSENT_US = 32'd2000;", "    localparam [31:0] ABSENT_US = 32'd2900;  // just under the 3 ms limit"),
    ("    wire [31:0] tc   = (tc2 + 32'd1) >> 1;            // us",
     "    wire [31:0] tc   = ((tc2 + 32'd1) >> 1) + 32'd30;   // us, 30 us late on purpose"),
    ("""            end else if (wait_ext && !sense_s) begin
                wait_ext <= 1'b0;
                if (!gate) begin""",
     """            end else if (wait_ext && !sense_s && late != 8'd76) begin
                late <= late + 8'd1;
            end else if (wait_ext && !sense_s) begin
                wait_ext <= 1'b0;
                late     <= 8'd0;
                if (!gate) begin"""),
    ("    reg [15:0] gcnt;\n", "    reg [15:0] gcnt;\n    reg [7:0]  late;\n"),
    ("            gcnt     <= 16'd0;\n", "            gcnt     <= 16'd0;\n            late     <= 8'd0;\n"),
], "alt_b (correct): 30 us pulses, fires 30 us late on zero-timed and ~79 us after extinction, absence at 2.9 ms")

# naive_l: the angle register has no reset (an old angle survives rst_n)
mk("naive_l", [
    ("""    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ang_cur <= 8'd0;
        end else if (cmd_valid) begin""",
     """    always @(posedge clk) begin
        if (cmd_valid) begin"""),
], "the angle register is not reset, so the last angle survives rst_n")

# naive_m: waits for seven good zero-cross pulses before the first turn-on
mk("naive_m", [
    ("    reg [1:0]  nmid;", "    reg [2:0]  nmid;"),
    ("            nmid     <= 2'd0;\n            calc", "            nmid     <= 3'd0;\n            calc"),
    ("                nmid    <= 2'd0;", "                nmid    <= 3'd0;"),
    ("""                    nmid <= (nmid == 2'd3) ? 2'd3 : nmid + 2'd1;
                    calc <= (nmid >= 2'd2);""",
     """                    nmid <= (nmid == 3'd7) ? 3'd7 : nmid + 3'd1;
                    calc <= (nmid >= 3'd6);   // seven pulses seen before trusting the line"""),
], "waits for seven good zero-cross pulses after reset or a return before it fires")

# naive_n: gate pulse shorter than the triac needs to latch
mk("naive_n", [
    ("    localparam [15:0] PULSE_US  = 16'd60;     // >= 30 us to latch, 60 us per half-cycle << 300 us",
     "    localparam [15:0] PULSE_US  = 16'd25;     // short pulse to save the gate supply"),
], "25 us gate pulses (under the 30 us the triac needs to latch)")

# naive_o: fires at the commanded instant whatever sense_in shows (and again at extinction),
#          and calls the supply absent only after 3.5 ms
mk("naive_o", [
    ("    localparam [31:0] ABSENT_US = 32'd2000;", "    localparam [31:0] ABSENT_US = 32'd4000;"),
    ("""                if (sense_s) begin
                    wait_ext <= 1'b1;
                end else if (!gate) begin
                    gate <= 1'b1;
                    gcnt <= PULSE_US;
                end""",
     """                // pulse now; if the triac was still conducting, pulse again when it stops
                wait_ext <= sense_s;
                if (!gate) begin
                    gate <= 1'b1;
                    gcnt <= PULSE_US;
                end"""),
    ("            end else if (wait_ext && !sense_s) begin", "            end else if (wait_ext && !sense_s && !gate) begin"),
], "pulses at the commanded instant whatever sense_in shows (again at extinction if needed); supply absent after 4 ms")

# naive_p: the heater design on a motor: fires at the commanded instant, does not wait for extinction
mk("naive_p", [
    ("""                if (sense_s) begin
                    wait_ext <= 1'b1;
                end else if (!gate) begin""",
     """                if (!gate) begin"""),
], "fires at the commanded instant even when the triac still conducts (no wait for extinction)")

# naive_q: a strobe on the clock right after another is dropped
mk("naive_q", [
    ("""        end else if (cmd_valid) begin
            if (cmd_angle < ANG_MIN)""",
     """        end else if (cmd_valid && !cmd_last) begin
            if (cmd_angle < ANG_MIN)"""),
    ("""    reg [7:0] ang_cur;        // last command (0 = none yet)""",
     """    reg [7:0] ang_cur;        // last command (0 = none yet)
    reg       cmd_last;
    always @(posedge clk or negedge rst_n)
        if (!rst_n) cmd_last <= 1'b0; else cmd_last <= cmd_valid;"""),
], "drops a strobe that comes on the clock right after another")
