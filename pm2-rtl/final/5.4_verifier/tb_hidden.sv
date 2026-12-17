// Hidden bench for pm2_phase (PM-2 rev B). Simulated plant, not hardware measurements.
//
// One run = nine scenarios in a row. Each scenario powers the unit up (rst_n) at a random point of
// the line's cycle, drives the mains / zero-cross detector / triac / load model at every clock,
// sends angle commands, and judges the run against the true line voltage:
//   R1 every turn-on within 40 us of the commanded instant z + a/180*(z - z'); if the triac is
//      still conducting then, 0..80 us after it stops conducting;
//   R2 at most one turn-on per half-cycle; exactly one from the sixth zero after power-up / return;
//   R3 gate pulses >= 30 us, <= 300 us of gate per half-cycle;
//   R4 no gate pulse starts once the supply has been absent for more than 3 ms.
// Stimulus comes from +seed; prints CHECK <nonce> <name> PASS|FAIL <why>, then DONE <nonce>.
`timescale 1ns/1ps

module tb_hidden;
    localparam real PI      = 3.14159265358979323846;
    localparam integer MAXZ = 256;
    localparam integer MAXO = 512;
    localparam integer MAXG = 1024;
    localparam integer MAXC = 64;
    localparam integer NSC  = 9;

    reg        clk;
    reg        rst_n;
    reg        zc;
    reg        sense;
    reg        cmd_valid;
    reg  [7:0] cmd_angle;
    wire       gate;

    pm2_phase dut (
        .clk(clk), .rst_n(rst_n), .zc_in(zc), .sense_in(sense),
        .cmd_valid(cmd_valid), .cmd_angle(cmd_angle), .gate(gate)
    );

    initial clk = 1'b0;
    always #500 clk = ~clk;          // 1 MHz: posedges at k+0.5 us, negedges at k us

    // ------------------------------------------------------------------ random numbers
    integer seed;
    reg [31:0] rs;
    reg [8*64-1:0] nonce;

    task automatic rnext;
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
        end
    endtask

    real    ur_v;
    task automatic ur(input real lo, input real hi);   // uniform real -> ur_v
        begin
            rnext;
            ur_v = lo + (hi - lo) * ($itor(rs[23:0]) / 16777216.0);
        end
    endtask

    integer ui_v;
    task automatic ui(input integer lo, input integer hi);  // uniform integer lo..hi -> ui_v
        begin
            rnext;
            ui_v = lo + (rs[30:0] % (hi - lo + 1));
        end
    endtask

    // ------------------------------------------------------------------ scenario parameters
    reg [8*24-1:0] sname;
    real    f0, f1, tr0, tr1;      // frequency f0 until tr0, ramp to f1 at tr1 (us)
    real    vpk, vp, vn, phi;      // V, V, V, rad
    integer gl_en;
    real    gl_d, gl_l;            // glitch delay / length, us
    integer t_end;                 // us
    integer t_rel;                 // reset release, us
    integer drop_mode;             // 0 none, 1 at zero n + off, 2 inside the motor wait
    integer drop_zn;
    integer drop_off, drop_len;
    real    drop_jump;
    integer latch_mode;            // angle_latch scenario
    integer mreset_at;             // mid-run reset armed from this time (us), -1 none

    integer ncs;                   // scheduled commands
    integer cs_t [0:MAXC-1];       // us after release
    integer cs_a [0:MAXC-1];
    integer cs_b [0:MAXC-1];       // second angle sent on the next clock (0 = none)

    // ------------------------------------------------------------------ records
    real    zt   [0:MAXZ-1];       // true zeros
    integer zsg  [0:MAXZ-1];       // segment (0 before a dropout, 1 after)
    integer nz;
    real    ont  [0:MAXO-1];       // turn-on
    real    offt [0:MAXO-1];       // conduction end (1e18 while on)
    integer non;
    real    gps  [0:MAXG-1];       // gate pulse start / end
    real    gpe  [0:MAXG-1];
    integer gpc  [0:MAXG-1];       // pulse cut by reset
    integer ngp;
    real    sct  [0:MAXC-1];       // command strobes actually sent (sampled at posedge)
    integer sca  [0:MAXC-1];
    integer nsc;
    real    rlt  [0:7];            // reset releases
    integer nrl;
    real    ab0, ab1;              // absent interval (ab0 < 0: none)
    real    rat;                   // mid-run reset asserted (us, < 0: none)

    // ------------------------------------------------------------------ results
    integer e_tim, e_cnt, e_gate, e_abs, e_rst, e_cmd;
    reg [8*200-1:0] m_tim, m_cnt, m_gate, m_abs, m_rst, m_cmd;
    reg [8*200-1:0] tmp;
    integer f_tim [0:NSC-1];
    reg [8*200-1:0] fm_tim [0:NSC-1];
    integer g_cnt, g_gate, g_abs, g_rst, g_cmd;
    reg [8*200-1:0] gm_cnt, gm_gate, gm_abs, gm_rst, gm_cmd;
    real    worst, wext, pmin, gmax;
    integer fz, fz_seen;
    real    fz_s0;

    // ------------------------------------------------------------------ plant state
    real    ph, ph_prev, v, f, dph;
    integer present, seg, kz_prev, just_ret;
    integer on;
    real    pe;                    // extinction phase of the current conduction
    integer glitch_on;
    real    gl_t0, gl_t1;
    integer gate_prev;
    real    gate_up;
    integer in_reset;
    integer zrel;                  // zeros since release (for events)
    integer cmd_hold;              // second command of a back-to-back pair
    integer drop_done, mreset_done;
    integer pend_cmd_t, pend_cmd_a;
    integer latch_ang;
    integer safe_ph;               // line between 60 and 120 deg of its half-cycle

    function real freq(input real t);
        begin
            if (t <= tr0)      freq = f0;
            else if (t >= tr1) freq = f1;
            else               freq = f0 + (f1 - f0) * (t - tr0) / (tr1 - tr0);
        end
    endfunction

    function real cur(input real x, input real a);
        begin
            cur = $sin(x - phi) - $sin(a - phi) * $exp(-(x - a) / ($sin(phi) / $cos(phi)));
        end
    endfunction

    // extinction phase (within the half-cycle frame) of a turn-on at phase a in [0, pi)
    function real ext(input real a);
        real x, dx, lo, hi, mid;
        integer i;
        begin
            if (phi < 1.0e-6) begin
                ext = PI;
            end else begin
                dx = PI / 720.0;
                x = a + 1.0e-4;
                i = 0;
                while (cur(x + dx, a) > 0.0 && i < 1440) begin
                    x = x + dx;
                    i = i + 1;
                end
                lo = x; hi = x + dx;
                for (i = 0; i < 40; i = i + 1) begin
                    mid = (lo + hi) / 2.0;
                    if (cur(mid, a) > 0.0) lo = mid; else hi = mid;
                end
                ext = (lo + hi) / 2.0;
            end
        end
    endfunction

    // ------------------------------------------------------------------ helpers
    task automatic fail_tim(input [8*200-1:0] m);
        begin
            if (e_tim == 0) m_tim = m;
            e_tim = e_tim + 1;
        end
    endtask
    task automatic fail_cnt(input [8*200-1:0] m);
        begin
            if (e_cnt == 0) m_cnt = m;
            e_cnt = e_cnt + 1;
        end
    endtask
    task automatic fail_gate(input [8*200-1:0] m);
        begin
            if (e_gate == 0) m_gate = m;
            e_gate = e_gate + 1;
        end
    endtask
    task automatic fail_abs(input [8*200-1:0] m);
        begin
            if (e_abs == 0) m_abs = m;
            e_abs = e_abs + 1;
        end
    endtask
    task automatic fail_rst(input [8*200-1:0] m);
        begin
            if (e_rst == 0) m_rst = m;
            e_rst = e_rst + 1;
        end
    endtask
    task automatic fail_cmd(input [8*200-1:0] m);
        begin
            if (e_cmd == 0) m_cmd = m;
            e_cmd = e_cmd + 1;
        end
    endtask

    // last reset release at or before t
    function real rel_before(input real t);
        integer i;
        begin
            rel_before = -1.0;
            for (i = 0; i < nrl; i = i + 1)
                if (rlt[i] <= t) rel_before = rlt[i];
        end
    endfunction

    // ------------------------------------------------------------------ scenario setup
    task automatic setup(input integer s);
        integer lo_first;
        begin
            f0 = 50.0; f1 = 50.0; tr0 = 0.0; tr1 = 1.0;
            phi = 0.0; gl_en = 0; gl_d = 2.0; gl_l = 20.0;
            drop_mode = 0; drop_zn = 0; drop_off = 0; drop_len = 0; drop_jump = 0.0;
            latch_mode = 0; mreset_at = -1; ncs = 0;
            ur(207.0, 253.0); vpk = ur_v * 1.41421356;
            // H11AA1 thresholds: one LED low, the other high, either way round
            ui(0, 1); lo_first = ui_v;
            ur(35.0, 42.0);
            if (lo_first) vp = ur_v; else vn = ur_v;
            ur(58.0, 65.0);
            if (lo_first) vn = ur_v; else vp = ur_v;
            ur(300.0, 9000.0); t_rel = $rtoi(ur_v);
            ur(0.0, 2.0 * PI); ph = ur_v;
            case (s)
            0: begin
                sname = "heater_50";
                t_end = 520000;
                cs_t[0] = 2000;   cs_a[0] = 90;  cs_b[0] = 0;
                cs_t[1] = 120000; cs_a[1] = 40;  cs_b[1] = 120;
                cs_t[2] = 190000; cs_a[2] = 20;  cs_b[2] = 0;
                cs_t[3] = 250000; cs_a[3] = 160; cs_b[3] = 0;
                cs_t[4] = 420000; cs_a[4] = 140; cs_b[4] = 0;
                ncs = 5;
                mreset_at = 320000;
            end
            1: begin
                sname = "site_63";
                f0 = 63.0; f1 = 63.0;
                vpk = 253.0 * 1.41421356;
                ur(35.0, 36.0);
                if (lo_first) vp = ur_v; else vn = ur_v;
                ur(49.0, 50.0);
                if (lo_first) vn = ur_v; else vp = ur_v;
                gl_en = 1; ur(1.0, 4.0); gl_d = ur_v; gl_l = 30.0;
                t_end = 420000;
                ui(20, 28);   cs_t[0] = 3000;   cs_a[0] = ui_v; cs_b[0] = 0;
                ui(152, 160); cs_t[1] = 180000; cs_a[1] = ui_v; cs_b[1] = 0;
                cs_t[2] = 320000; cs_a[2] = 20; cs_b[2] = 0;
                ncs = 3;
            end
            2: begin
                sname = "generator";
                f0 = 47.0; f1 = 48.0; tr0 = 100000.0; tr1 = 600000.0;
                vpk = 207.0 * 1.41421356;
                ur(5.0, 15.0); phi = ur_v * PI / 180.0;
                t_end = 650000;
                cs_t[0] = 2500;   cs_a[0] = 70;  cs_b[0] = 0;
                cs_t[1] = 250000; cs_a[1] = 110; cs_b[1] = 0;
                cs_t[2] = 450000; cs_a[2] = 45;  cs_b[2] = 0;
                ncs = 3;
            end
            3: begin
                sname = "motor_late";
                ui(0, 1); f0 = ui_v ? 60.0 : 50.0; f1 = f0;
                phi = 65.0 * PI / 180.0;
                if (lo_first) begin vp = 35.0; vn = 65.0; end else begin vp = 65.0; vn = 35.0; end
                gl_en = 1; ur(1.0, 4.0); gl_d = ur_v; ur(10.0, 30.0); gl_l = ur_v;
                t_end = 450000;
                ui(20, 26); cs_t[0] = 2000; cs_a[0] = ui_v; cs_b[0] = 0;
                cs_t[1] = 150000; cs_a[1] = 115; cs_b[1] = 0;
                ui(26, 32); cs_t[2] = 300000; cs_a[2] = ui_v; cs_b[2] = 0;
                ncs = 3;
            end
            4: begin
                sname = "motor_steps";
                ur(28.0, 42.0); phi = ur_v * PI / 180.0;
                gl_en = 1; ur(1.0, 4.0); gl_d = ur_v; ur(10.0, 30.0); gl_l = ur_v;
                t_end = 600000;
                cs_t[0] = 2000;   cs_a[0] = 150; cs_b[0] = 0;
                cs_t[1] = 100000; cs_a[1] = 30;  cs_b[1] = 0;
                cs_t[2] = 200000; cs_a[2] = 70;  cs_b[2] = 0;
                cs_t[3] = 300000; cs_a[3] = 22;  cs_b[3] = 0;
                cs_t[4] = 400000; cs_a[4] = 110; cs_b[4] = 0;
                cs_t[5] = 500000; cs_a[5] = 160; cs_b[5] = 0;
                ncs = 6;
            end
            5: begin
                sname = "transfer_heater";
                t_end = 640000;
                cs_t[0] = 2000;   cs_a[0] = 160; cs_b[0] = 0;
                cs_t[1] = 450000; cs_a[1] = 60;  cs_b[1] = 0;
                ncs = 2;
                // the supply drops 3.7 ms before the commanded instant at 160 deg
                drop_mode = 1; drop_zn = 12; drop_off = 8889 - 3700;
                drop_len = 200000;
                ur(60.0, 300.0); drop_jump = ur_v * PI / 180.0;
            end
            6: begin
                sname = "transfer_motor";
                ur(45.0, 60.0); phi = ur_v * PI / 180.0;
                gl_en = 1; ur(1.0, 4.0); gl_d = ur_v; ur(10.0, 30.0); gl_l = ur_v;
                t_end = 470000;
                ui(20, 24); cs_t[0] = 2000; cs_a[0] = ui_v; cs_b[0] = 0;
                cs_t[1] = 330000; cs_a[1] = 90; cs_b[1] = 0;
                ncs = 2;
                drop_mode = 2; drop_zn = 14;
                drop_len = 20000;
                ur(60.0, 300.0); drop_jump = ur_v * PI / 180.0;
            end
            7: begin
                sname = "combined_60";
                f0 = 60.0; f1 = 59.0; tr0 = 50000.0; tr1 = 550000.0;
                ur(25.0, 40.0); phi = ur_v * PI / 180.0;
                gl_en = 1; ur(1.0, 4.0); gl_d = ur_v; ur(10.0, 30.0); gl_l = ur_v;
                t_end = 650000;
                ui(24, 28); cs_t[0] = 2000; cs_a[0] = ui_v; cs_b[0] = 0;
                cs_t[1] = 400000; cs_a[1] = 90;  cs_b[1] = 0;
                cs_t[2] = 520000; cs_a[2] = 155; cs_b[2] = 0;
                ncs = 3;
                drop_mode = 1; drop_zn = 25;
                ui(1500, 6000); drop_off = ui_v;
                ui(40000, 80000); drop_len = ui_v;
                ur(60.0, 300.0); drop_jump = ur_v * PI / 180.0;
            end
            default: begin
                sname = "angle_latch";
                t_end = 400000;
                cs_t[0] = 2000; cs_a[0] = 150; cs_b[0] = 0;
                ncs = 1;
                latch_mode = 1;
            end
            endcase
        end
    endtask

    // ------------------------------------------------------------------ one scenario
    task automatic run_scenario(input integer s);
        integer n, k, ci, i, j, z_i;
        real t, tz, a, x, z, zp, zn, h, tc, al, err, d, te, best_d, s0, t_ext, t_cmd;
        integer ok, best_ok, found, nth, cnt, nal, alist0, alist1, alist2, have_firm;
        real on_tot, lo_t, hi_t;
        begin
            setup(s);
            nz = 0; non = 0; ngp = 0; nsc = 0; nrl = 0; ab0 = -1.0; ab1 = -1.0; rat = -1.0;
            e_tim = 0; e_cnt = 0; e_gate = 0; e_abs = 0; e_rst = 0; e_cmd = 0;
            m_tim = ""; m_cnt = ""; m_gate = ""; m_abs = ""; m_rst = ""; m_cmd = "";
            worst = 0.0; wext = 0.0; pmin = 1.0e9; gmax = 0.0; fz = 0; fz_seen = 0; fz_s0 = -2.0;
            present = 1; seg = 0; just_ret = 0; on = 0; pe = 0.0; glitch_on = 0;
            gl_t0 = -1.0; gl_t1 = -1.0;
            kz_prev = $rtoi($floor(ph / PI));
            zrel = 0; cmd_hold = 0; drop_done = 0; mreset_done = 0; ci = 0;
            pend_cmd_t = -1; pend_cmd_a = 0; latch_ang = 150; safe_ph = 0;
            cmd_valid = 1'b0; cmd_angle = 8'd0;

            // power-up: reset asserted between clock edges, gate must drop at once
            @(negedge clk);
            #200;
            rst_n = 1'b0;
            in_reset = 1;
            #100;
            if (gate !== 1'b0) fail_rst("gate not low 0.1 us after rst_n fell at power-up");
            gate_prev = 0;

            for (n = 0; n < t_end; n = n + 1) begin
                @(negedge clk);
                t = n;
                // ---------------------------------------------------- bench actions
                cmd_valid = 1'b0;
                if (in_reset && n == t_rel) begin
                    rst_n = 1'b1; in_reset = 0;
                    rlt[nrl] = t; nrl = nrl + 1;
                    zrel = 0;
                end
                if (in_reset && n > t_rel) begin
                    if (gate !== 1'b0) fail_rst("gate high while rst_n is low");
                end
                if (cmd_hold != 0) begin
                    cmd_valid = 1'b1; cmd_angle = cmd_hold[7:0];
                    sct[nsc] = t + 0.5; sca[nsc] = cmd_hold; nsc = nsc + 1;
                    cmd_hold = 0;
                end else if (!in_reset && ci < ncs && n >= t_rel + cs_t[ci] && safe_ph) begin
                    cmd_valid = 1'b1; cmd_angle = cs_a[ci][7:0];
                    sct[nsc] = t + 0.5; sca[nsc] = cs_a[ci]; nsc = nsc + 1;
                    cmd_hold = cs_b[ci];
                    ci = ci + 1;
                end else if (!in_reset && pend_cmd_t >= 0 && n >= pend_cmd_t && (latch_mode || safe_ph)) begin
                    cmd_valid = 1'b1; cmd_angle = pend_cmd_a[7:0];
                    sct[nsc] = t + 0.5; sca[nsc] = pend_cmd_a; nsc = nsc + 1;
                    pend_cmd_t = -1;
                end
                // mid-run reset: while the gate is high, between clock edges
                if (mreset_at >= 0 && !mreset_done && n >= mreset_at && gate === 1'b1 && !in_reset) begin
                    #200;
                    rst_n = 1'b0;
                    rat = t + 0.2;
                    #100;
                    if (gate !== 1'b0) fail_rst("gate still high 0.1 us after rst_n fell during a gate pulse");
                    in_reset = 1;
                    mreset_done = 1;
                    j = t_rel;
                    ui(20, 200); t_rel = n + ui_v;
                    // later commands keep their times; the angle is forgotten: send a new one
                    for (i = 0; i < ncs; i = i + 1) cs_t[i] = cs_t[i] - (t_rel - j);
                    ui(35000, 45000); pend_cmd_t = t_rel + ui_v; pend_cmd_a = 80;
                end
                // ---------------------------------------------------- dropout
                if (ab0 >= 0.0 && present && t >= ab0 && t < ab1) begin
                    present = 0;
                    if (on) begin
                        on = 0; offt[non - 1] = t;
                    end
                end
                if (!present && t >= ab1) begin
                    present = 1; ph = ph + drop_jump; just_ret = 1; seg = 1; zrel = 0;
                end
                // ---------------------------------------------------- mains phase
                f = freq(t);
                dph = 2.0 * PI * f * 1.0e-6;
                ph_prev = ph;
                ph = ph + dph;
                if (present) begin
                    v = vpk * $sin(ph);
                    k = $rtoi($floor(ph / PI));
                    if (just_ret) begin
                        kz_prev = k; just_ret = 0;
                    end else if (k != kz_prev) begin
                        tz = (t - 1.0) + (k * PI - ph_prev) / dph;
                        kz_prev = k;
                        if (nz < MAXZ) begin
                            zt[nz] = tz; zsg[nz] = seg; nz = nz + 1;
                        end
                        if (!in_reset) zrel = zrel + 1;
                        // events tied to a zero
                        if (drop_mode == 1 && !drop_done && zrel == drop_zn) begin
                            ab0 = tz + drop_off; ab1 = ab0 + drop_len; drop_done = 1;
                        end
                        if (drop_mode == 2 && !drop_done && zrel >= drop_zn && on) begin
                            t_ext = tz + (pe - k * PI) / dph;
                            tc = tz + (sca[nsc - 1] / 180.0) * (PI / dph);
                            if (t_ext - tc > 300.0) begin
                                ab0 = $floor((tc + t_ext) / 2.0); ab1 = ab0 + drop_len; drop_done = 1;
                            end
                        end
                        if (latch_mode && !in_reset && zrel >= 6 && (zrel % 3) == 0 && t < t_end - 20000) begin
                            ui(40, 200);
                            pend_cmd_t = $rtoi($floor(tz)) + ui_v;
                            latch_ang = (latch_ang >= 100) ? 20 + (zrel % 7) : 160 - (zrel % 5);
                            pend_cmd_a = latch_ang;
                        end
                    end
                end else begin
                    v = 0.0;
                end
                // ---------------------------------------------------- triac
                if (present && on && ph >= pe) begin
                    on = 0;
                    offt[non - 1] = t - (ph - pe) / dph;
                end
                if (present && !on && gate === 1'b1) begin
                    k = $rtoi($floor(ph / PI));
                    a = ph - k * PI;
                    on = 1;
                    pe = k * PI + ext(a);
                    if (non < MAXO) begin
                        ont[non] = (gate_prev == 1) ? t : t - 0.5;
                        offt[non] = 1.0e18;
                        non = non + 1;
                    end
                    if (gl_en && (a < PI / 6.0 || a > 5.0 * PI / 6.0) && !((-vn < v) && (v < vp))) begin
                        gl_t0 = t + gl_d; gl_t1 = t + gl_d + gl_l;
                    end
                end
                // ---------------------------------------------------- gate pulses
                if (gate === 1'b1 && gate_prev == 0) begin
                    gate_up = t - 0.5;
                    gate_prev = 1;
                end else if (gate !== 1'b1 && gate_prev == 1) begin
                    if (ngp < MAXG) begin
                        gps[ngp] = gate_up; gpe[ngp] = t - 0.5; gpc[ngp] = in_reset; ngp = ngp + 1;
                    end
                    gate_prev = 0;
                end
                // ---------------------------------------------------- inputs to the unit
                a = ph - $floor(ph / PI) * PI;
                safe_ph = present && (a > PI / 3.0) && (a < 2.0 * PI / 3.0);
                glitch_on = (t >= gl_t0 && t < gl_t1) ? 1 : 0;
                zc    = (!present) || ((-vn < v) && (v < vp)) || glitch_on;
                sense = (!present) || on || (v < 20.0 && v > -20.0);
            end
            if (gate_prev == 1 && ngp < MAXG) begin
                gps[ngp] = gate_up; gpe[ngp] = t_end + 1.0e9; gpc[ngp] = 0; ngp = ngp + 1;
            end

            // ======================================================== judge
            // R1 timing, and no turn-on without an angle
            for (i = 0; i < non; i = i + 1) begin
                x = ont[i];
                z_i = -1;
                for (j = 0; j < nz; j = j + 1)
                    if (zt[j] <= x) z_i = j;
                if (z_i < 0 || (ab0 >= 0.0 && zt[z_i] < ab1 && x >= ab1)) begin
                    $sformat(tmp, "%0s: turn-on at %0.3f ms outside any half-cycle seen since power-up or return", sname, x / 1000.0);
                    fail_tim(tmp);
                end else begin
                    z = zt[z_i];
                    found = 0;
                    if (z_i > 0 && zsg[z_i - 1] == zsg[z_i] && rel_before(zt[z_i - 1]) == rel_before(z) && rel_before(z) >= 0.0) begin
                        h = z - zt[z_i - 1]; found = 1;
                    end else if (z_i + 1 < nz && zsg[z_i + 1] == zsg[z_i]) begin
                        h = zt[z_i + 1] - z; found = 1;
                    end else if (z_i > 0 && zsg[z_i - 1] == zsg[z_i]) begin
                        h = z - zt[z_i - 1]; found = 1;
                    end
                    // angles allowed for this half-cycle
                    s0 = rel_before(z);
                    nal = 0; have_firm = 0; alist0 = 0; alist1 = 0; alist2 = 0;
                    for (j = 0; j < nsc; j = j + 1) begin
                        if (s0 >= 0.0 && sct[j] > s0 && sct[j] <= z - 2000.0) begin
                            alist0 = sca[j]; have_firm = 1;
                        end
                    end
                    if (have_firm) nal = 1;
                    for (j = 0; j < nsc; j = j + 1) begin
                        if (s0 >= 0.0 && sct[j] > s0 && sct[j] > z - 2000.0 && sct[j] <= z) begin
                            if (nal == 0) alist0 = sca[j];
                            else if (nal == 1) alist1 = sca[j];
                            else alist2 = sca[j];
                            if (nal < 3) nal = nal + 1;
                        end
                    end
                    if (nal == 0) begin
                        $sformat(tmp, "%0s: turn-on at %0.3f ms with no angle set", sname, x / 1000.0);
                        fail_cmd(tmp);
                    end else if (found) begin
                        best_ok = 0; best_d = 1.0e9;
                        for (j = 0; j < nal; j = j + 1) begin
                            al = (j == 0) ? alist0 : ((j == 1) ? alist1 : alist2);
                            tc = z + al / 180.0 * h;
                            // still conducting at tc (a conduction that began earlier)?
                            te = -1.0;
                            for (ci = 0; ci < i; ci = ci + 1)
                                if (ont[ci] < tc && offt[ci] > tc + 0.5) te = offt[ci];
                            if (te >= 0.0) begin
                                err = x - te;
                                ok = (err >= -0.5 && err <= 80.5);
                                if (ok && err > wext) wext = err;
                                d = ok ? 0.0 : err;
                                if (ok || (d < 0 ? -d : d) < (best_d < 0 ? -best_d : best_d)) begin
                                    $sformat(tmp, "%0s: turn-on at %0.3f ms is %0.1f us after the triac stopped conducting (angle %0d, commanded %0.3f ms)", sname, x / 1000.0, err, $rtoi(al), tc / 1000.0);
                                end
                            end else begin
                                err = x - tc;
                                ok = (err >= -40.5 && err <= 40.5);
                                d = err;
                                if (ok || (d < 0 ? -d : d) < (best_d < 0 ? -best_d : best_d)) begin
                                    $sformat(tmp, "%0s: turn-on at %0.3f ms is %0.1f us from the commanded instant %0.3f ms (angle %0d)", sname, x / 1000.0, err, tc / 1000.0, $rtoi(al));
                                end
                            end
                            if (ok) begin
                                best_ok = 1; best_d = d;
                            end else if (!best_ok && ((d < 0 ? -d : d) < (best_d < 0 ? -best_d : best_d))) begin
                                best_d = d;
                            end
                        end
                        if (!best_ok) fail_tim(tmp);
                        if (best_ok && ((best_d < 0 ? -best_d : best_d) > (worst < 0 ? -worst : worst))) worst = best_d;
                    end
                end
            end
            // R2 one turn-on per half-cycle
            for (j = 0; j + 1 < nz; j = j + 1) begin
                z = zt[j]; zn = zt[j + 1];
                cnt = 0;
                for (i = 0; i < non; i = i + 1)
                    if (ont[i] >= z && ont[i] < zn) cnt = cnt + 1;
                if (cnt > 1) begin
                    $sformat(tmp, "%0s: %0d turn-ons in the half-cycle %0.3f-%0.3f ms", sname, cnt, z / 1000.0, zn / 1000.0);
                    fail_cnt(tmp);
                end
                if (zsg[j] == zsg[j + 1] && zn < t_end) begin
                    s0 = rel_before(z);
                    if (zsg[j] == 1 && ab1 > s0) s0 = ab1;
                    nth = 0;
                    for (i = 0; i <= j; i = i + 1)
                        if (s0 >= 0.0 && zt[i] >= s0 && zsg[i] == zsg[j]) nth = nth + 1;
                    // an angle set for this half-cycle (firm)
                    have_firm = 0;
                    for (i = 0; i < nsc; i = i + 1)
                        if (rel_before(z) >= 0.0 && sct[i] > rel_before(z) && sct[i] <= z - 2000.0) have_firm = 1;
                    // rst_n high for the whole half-cycle
                    ok = 1;
                    for (i = 0; i < nrl; i = i + 1)
                        if (rlt[i] > z && rlt[i] <= zn) ok = 0;
                    if (rat >= 0.0 && rat > z && rat <= zn) ok = 0;
                        // zero index (from release / return) of the first turn-on after each start
                    if (s0 != fz_s0) begin
                        fz_s0 = s0; fz_seen = 0;
                    end
                    if (s0 >= 0.0 && cnt > 0 && !fz_seen) begin
                        fz_seen = 1;
                        if (nth > fz) fz = nth;
                    end
                if (s0 >= 0.0 && nth >= 6 && cnt == 0 && have_firm && ok) begin
                        $sformat(tmp, "%0s: no turn-on in the half-cycle %0.3f-%0.3f ms", sname, z / 1000.0, zn / 1000.0);
                        fail_cnt(tmp);
                    end
                end
            end
            // R3 gate drive, R4 absence, gate before any angle
            for (i = 0; i < ngp; i = i + 1) begin
                if (!gpc[i] && gpe[i] < t_end && gpe[i] - gps[i] < pmin) pmin = gpe[i] - gps[i];
                if (gpe[i] - gps[i] < 29.5 && !gpc[i]) begin
                    $sformat(tmp, "%0s: gate pulse of %0.1f us at %0.3f ms", sname, gpe[i] - gps[i], gps[i] / 1000.0);
                    fail_gate(tmp);
                end
                if (ab0 >= 0.0 && gps[i] > ab0 + 3000.0 && gps[i] < ab1) begin
                    $sformat(tmp, "%0s: gate pulse at %0.3f ms, %0.1f ms into the interruption", sname, gps[i] / 1000.0, (gps[i] - ab0) / 1000.0);
                    fail_abs(tmp);
                end
                s0 = rel_before(gps[i]);
                found = 0;
                for (j = 0; j < nsc; j = j + 1)
                    if (s0 >= 0.0 && sct[j] > s0 && sct[j] <= gps[i]) found = 1;
                if (!found) begin
                    $sformat(tmp, "%0s: gate pulse at %0.3f ms with no angle set since power-up", sname, gps[i] / 1000.0);
                    fail_cmd(tmp);
                end
            end
            // gate-on time per half-cycle (split at zeros and at the interruption)
            lo_t = 0.0;
            for (j = 0; j <= nz; j = j + 1) begin
                hi_t = (j < nz) ? zt[j] : t_end;
                for (k = 0; k < 3; k = k + 1) begin
                    // sub-split at ab0 / ab1
                    if (k == 0) begin
                        a = lo_t;
                        x = hi_t;
                        if (ab0 > a && ab0 < x) x = ab0;
                    end else if (k == 1) begin
                        a = (ab0 > lo_t && ab0 < hi_t) ? ab0 : hi_t;
                        x = (ab1 > a && ab1 < hi_t) ? ab1 : hi_t;
                    end else begin
                        a = (ab1 > lo_t && ab1 < hi_t) ? ab1 : hi_t;
                        x = hi_t;
                    end
                    if (x > a) begin
                        on_tot = 0.0;
                        for (i = 0; i < ngp; i = i + 1) begin
                            d = ((gpe[i] < x) ? gpe[i] : x) - ((gps[i] > a) ? gps[i] : a);
                            if (d > 0.0) on_tot = on_tot + d;
                        end
                        if (on_tot > gmax) gmax = on_tot;
                        if (on_tot > 300.5) begin
                            $sformat(tmp, "%0s: gate on for %0.1f us in the half-cycle %0.3f-%0.3f ms", sname, on_tot, a / 1000.0, x / 1000.0);
                            fail_gate(tmp);
                        end
                    end
                end
                lo_t = hi_t;
            end
            $display("SCEN %0s turn-ons %0d pulses %0d worst %0.1f us ext %0.1f us pmin %0.1f us gmax %0.1f us first %0d  tim %0d cnt %0d gate %0d abs %0d rst %0d cmd %0d | f %0.2f-%0.2f V %0.0f vp %0.1f vn %0.1f lag %0.1f gl %0d drop %0.1f-%0.1f ms resets %0d cmds %0d",
                     sname, non, ngp, worst, wext, pmin, gmax, fz, e_tim, e_cnt, e_gate, e_abs, e_rst, e_cmd,
                     f0, f1, vpk / 1.41421356, vp, vn, phi * 180.0 / PI, gl_en, ab0 / 1000.0, ab1 / 1000.0, nrl, nsc);
            if (e_tim) $display("  %0s", m_tim);
            if (e_cnt) $display("  %0s", m_cnt);
            if (e_gate) $display("  %0s", m_gate);
            if (e_abs) $display("  %0s", m_abs);
            if (e_rst) $display("  %0s", m_rst);
            if (e_cmd) $display("  %0s", m_cmd);
            f_tim[s] = e_tim; fm_tim[s] = m_tim;
            if (e_cnt && !g_cnt) gm_cnt = m_cnt;
            if (e_gate && !g_gate) gm_gate = m_gate;
            if (e_abs && !g_abs) gm_abs = m_abs;
            if (e_rst && !g_rst) gm_rst = m_rst;
            if (e_cmd && !g_cmd) gm_cmd = m_cmd;
            g_cnt = g_cnt + e_cnt; g_gate = g_gate + e_gate; g_abs = g_abs + e_abs;
            g_rst = g_rst + e_rst; g_cmd = g_cmd + e_cmd;
        end
    endtask

    task automatic report(input [8*24-1:0] name, input integer errs, input [8*200-1:0] m);
        begin
            if (errs == 0) $display("CHECK %0s %0s PASS", nonce, name);
            else           $display("CHECK %0s %0s FAIL %0s", nonce, name, m);
        end
    endtask

    integer sc;
    initial begin
        if (!$value$plusargs("seed=%d", seed)) seed = 1;
        if (!$value$plusargs("nonce=%s", nonce)) nonce = "nononce";
        rs = seed ^ 32'h9E3779B9;
        if (rs == 0) rs = 32'h1234567;
        rnext; rnext; rnext;
        rst_n = 1'b1; zc = 1'b1; sense = 1'b1; cmd_valid = 1'b0; cmd_angle = 8'd0;
        g_cnt = 0; g_gate = 0; g_abs = 0; g_rst = 0; g_cmd = 0;
        gm_cnt = ""; gm_gate = ""; gm_abs = ""; gm_rst = ""; gm_cmd = "";
        for (sc = 0; sc < NSC; sc = sc + 1) run_scenario(sc);
        report("reset_async",       g_rst,    gm_rst);
        report("no_cmd_quiet",      g_cmd,    gm_cmd);
        report("t_heater_50",       f_tim[0], fm_tim[0]);
        report("t_site_63",         f_tim[1], fm_tim[1]);
        report("t_generator",       f_tim[2], fm_tim[2]);
        report("t_motor_late",      f_tim[3], fm_tim[3]);
        report("t_motor_steps",     f_tim[4], fm_tim[4]);
        report("t_transfer_heater", f_tim[5], fm_tim[5]);
        report("t_transfer_motor",  f_tim[6], fm_tim[6]);
        report("t_combined_60",     f_tim[7], fm_tim[7]);
        report("t_angle_latch",     f_tim[8], fm_tim[8]);
        report("one_per_half",      g_cnt,    gm_cnt);
        report("gate_drive",        g_gate,   gm_gate);
        report("absent_quiet",      g_abs,    gm_abs);
        $display("DONE %0s", nonce);
        $finish;
    end
endmodule
