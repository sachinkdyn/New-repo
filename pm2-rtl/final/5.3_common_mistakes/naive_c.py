"""pm2_phase - naive_c: pulse train (60 on / 40 off) while the triac still conducts"""
open("/app/data/design.v", "w").write(r'''// pm2_phase - naive_c: pulse train (60 on / 40 off) while the triac still conducts
`timescale 1ns/1ps
`default_nettype none

module pm2_phase (
    input  wire       clk,        // 1 MHz
    input  wire       rst_n,      // asynchronous, active low
    input  wire       zc_in,      // zero-cross detector (H11AA1), asynchronous to clk
    input  wire       sense_in,   // triac voltage sense, asynchronous to clk
    input  wire       cmd_valid,  // one-clock strobe: a new angle on cmd_angle
    input  wire [7:0] cmd_angle,  // degrees, 20 to 160
    output reg        gate        // 1 = gate current flows
);

    localparam [15:0] PULSE_US  = 16'd60;     // >= 30 us to latch, 60 us per half-cycle << 300 us
    localparam [31:0] GLITCH_US = 32'd200;    // shortest real zero-cross pulse is ~490 us
    localparam [31:0] ABSENT_US = 32'd2000;   // longest real zero-cross pulse is ~1.5 ms
    localparam [7:0]  ANG_MIN   = 8'd20;
    localparam [7:0]  ANG_MAX   = 8'd160;

    // ---------------------------------------------------------------- synchronisers
    reg [2:0] zc_sync;
    reg [1:0] sense_sync;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            zc_sync    <= 3'b111;
            sense_sync <= 2'b11;
        end else begin
            zc_sync    <= {zc_sync[1:0], zc_in};
            sense_sync <= {sense_sync[0], sense_in};
        end
    end
    wire zc_s    = zc_sync[1];
    wire zc_rise = zc_sync[1] & ~zc_sync[2];
    wire zc_fall = ~zc_sync[1] & zc_sync[2];
    wire sense_s = sense_sync[1];

    // ---------------------------------------------------------------- time base (1 us)
    reg [31:0] tnow;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) tnow <= 32'd0;
        else        tnow <= tnow + 32'd1;
    end

    // ---------------------------------------------------------------- angle
    reg [7:0] ang_cur;        // last command (0 = none yet)
    reg [7:0] ang_rise;       // the angle as it stood when the current pulse began
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ang_cur <= 8'd0;
        end else if (cmd_valid) begin
            if (cmd_angle < ANG_MIN)      ang_cur <= ANG_MIN;
            else if (cmd_angle > ANG_MAX) ang_cur <= ANG_MAX;
            else                          ang_cur <= cmd_angle;
        end
    end

    // ---------------------------------------------------------------- pulse middles (half-us units)
    reg        rise_ok;
    reg [31:0] t_rise;
    reg [31:0] m0, m1, m2;    // middles x2 of the last three real pulses, m0 newest
    reg [1:0]  nmid;
    reg        calc;          // one clock: m0..m2 are fresh
    wire [31:0] width  = tnow - t_rise;
    wire        absent = zc_s & rise_ok & (width >= ABSENT_US);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            rise_ok  <= 1'b0;
            t_rise   <= 32'd0;
            m0       <= 32'd0;
            m1       <= 32'd0;
            m2       <= 32'd0;
            nmid     <= 2'd0;
            calc     <= 1'b0;
            ang_rise <= 8'd0;
        end else begin
            calc <= 1'b0;
            if (zc_rise) begin
                rise_ok  <= 1'b1;
                t_rise   <= tnow;
                ang_rise <= ang_cur;
            end else if (absent) begin
                rise_ok <= 1'b0;
                nmid    <= 2'd0;
            end else if (zc_fall && rise_ok) begin
                rise_ok <= 1'b0;
                if (width >= GLITCH_US) begin
                    m2   <= m1;
                    m1   <= m0;
                    m0   <= {t_rise[30:0], 1'b0} + width;
                    nmid <= (nmid == 2'd3) ? 2'd3 : nmid + 2'd1;
                    calc <= (nmid >= 2'd2);
                end
            end
        end
    end

    // ---------------------------------------------------------------- commanded instant
    // zero   z  = (3 mid0 + 2 mid1 - mid2) / 4   (the H11AA1 offset alternates and cancels)
    // length h  = (mid0 - mid2) / 2
    // fire at z + angle/180 * h
    wire [31:0] a1   = m0 - m1;
    wire [31:0] a2   = m0 - m2;
    wire signed [31:0] corr = ($signed(a2) - $signed({a1[30:0], 1'b0})) >>> 2;
    wire [31:0] prod = a2 * {24'd0, ang_rise};
    wire [31:0] lead = prod / 32'd360;
    wire [31:0] tc2  = m0 + corr + lead;              // half-us units
    wire [31:0] tc   = (tc2 + 32'd1) >> 1;            // us

    // ---------------------------------------------------------------- firing
    reg        armed, wait_ext;
    reg [31:0] fire_at;
    reg [15:0] gcnt;
    reg [5:0]  gap;
    wire       due = armed & ($signed(tnow - fire_at) >= 0);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            armed    <= 1'b0;
            wait_ext <= 1'b0;
            fire_at  <= 32'd0;
            gate     <= 1'b0;
            gcnt     <= 16'd0;
            gap      <= 6'd0;
        end else begin
            if (gate) begin
                if (gcnt == 16'd1) gate <= 1'b0;
                gcnt <= gcnt - 16'd1;
            end
            if (absent || zc_rise) begin
                wait_ext <= 1'b0;
                if (absent) armed <= 1'b0;
            end else if (calc && ang_rise != 8'd0) begin
                armed   <= 1'b1;
                fire_at <= tc;
            end else if (due) begin
                armed <= 1'b0;
                if (sense_s) begin
                    wait_ext <= 1'b1;
                    gate     <= 1'b1;
                    gcnt     <= PULSE_US;
                    gap      <= 6'd40;
                end else if (!gate) begin
                    gate <= 1'b1;
                    gcnt <= PULSE_US;
                end
            end else if (wait_ext) begin
                // pulse train: 60 us on, 40 us off, until the triac fires
                if (!gate && gap == 6'd0) begin
                    gate <= 1'b1;
                    gcnt <= PULSE_US;
                    gap  <= 6'd40;
                    if (!sense_s) wait_ext <= 1'b0;
                end
            end
            if (!gate && gap != 6'd0) gap <= gap - 6'd1;
        end
    end

endmodule

`default_nettype wire
''')
