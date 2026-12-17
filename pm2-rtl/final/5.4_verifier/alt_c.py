"""Third correct design (alt_c): zero from the peaks, sequential divider."""
open("/app/data/design.v", "w").write(r'''// pm2_phase - alt_c (correct): zero from the peaks between pulses, sequential divider, countdown
`timescale 1ns/1ps
`default_nettype none

module pm2_phase (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       zc_in,
    input  wire       sense_in,
    input  wire       cmd_valid,
    input  wire [7:0] cmd_angle,
    output reg        gate
);
    localparam [15:0] PULSE_US  = 16'd100;
    localparam [31:0] MINW_US   = 32'd300;
    localparam [31:0] ABSENT_US = 32'd1800;

    reg [2:0] zs;
    reg [1:0] ss;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            zs <= 3'b111;
            ss <= 2'b11;
        end else begin
            zs <= {zs[1:0], zc_in};
            ss <= {ss[0], sense_in};
        end
    end
    wire zhi = zs[1];
    wire zr  = zs[1] & ~zs[2];
    wire zf  = ~zs[1] & zs[2];
    wire shi = ss[1];

    reg [31:0] tnow;
    always @(posedge clk or negedge rst_n)
        if (!rst_n) tnow <= 32'd0; else tnow <= tnow + 32'd1;

    reg [7:0] ang, ang_l;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) ang <= 8'd0;
        else if (cmd_valid) ang <= (cmd_angle < 8'd20) ? 8'd20 : ((cmd_angle > 8'd160) ? 8'd160 : cmd_angle);
    end

    // rises and falls of the last real pulses; the line peaks midway between a fall and the next rise
    reg        up;
    reg [31:0] tr;
    reg [31:0] r0, r1, f0, f1, f2;
    reg [1:0]  np;
    reg        go;
    wire [31:0] w   = tnow - tr;
    wire        gone = zhi & up & (w >= ABSENT_US);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            up <= 1'b0; tr <= 32'd0; r0 <= 32'd0; r1 <= 32'd0;
            f0 <= 32'd0; f1 <= 32'd0; f2 <= 32'd0; np <= 2'd0; go <= 1'b0; ang_l <= 8'd0;
        end else begin
            go <= 1'b0;
            if (zr) begin
                up <= 1'b1; tr <= tnow; ang_l <= ang;
            end else if (gone) begin
                up <= 1'b0; np <= 2'd0;
            end else if (zf && up) begin
                up <= 1'b0;
                if (w >= MINW_US) begin
                    r1 <= r0; r0 <= tr;
                    f2 <= f1; f1 <= f0; f0 <= tnow;
                    np <= (np == 2'd3) ? 2'd3 : np + 2'd1;
                    go <= (np >= 2'd2);
                end
            end
        end
    end

    wire [31:0] p0x2 = f1 + r0;            // 2 x peak before the current zero
    wire [31:0] p1x2 = f2 + r1;            // 2 x the peak before that
    wire [31:0] hx2  = p0x2 - p1x2;        // 2 x half-cycle
    wire [31:0] zx2  = p0x2 + (hx2 >> 1);  // 2 x current zero

    // tcx2 = zx2 + ang * hx2 / 180, divider one bit per clock
    localparam D_IDLE = 2'd0, D_RUN = 2'd1, D_END = 2'd2;
    reg [1:0]  ds;
    reg [31:0] num, q, base;
    reg [8:0]  rem;
    reg [4:0]  bi;
    reg        tc_ok;
    reg [31:0] tcx2;
    wire [8:0] rs = {rem[7:0], num[bi]};
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ds <= D_IDLE; num <= 32'd0; q <= 32'd0; base <= 32'd0; rem <= 9'd0; bi <= 5'd0;
            tc_ok <= 1'b0; tcx2 <= 32'd0;
        end else begin
            tc_ok <= 1'b0;
            case (ds)
            D_IDLE: if (go && ang_l != 8'd0) begin
                num <= hx2 * {24'd0, ang_l}; q <= 32'd0; rem <= 9'd0; bi <= 5'd31; base <= zx2; ds <= D_RUN;
            end
            D_RUN: begin
                if (rs >= 9'd180) begin rem <= rs - 9'd180; q <= {q[30:0], 1'b1}; end
                else              begin rem <= rs;          q <= {q[30:0], 1'b0}; end
                if (bi == 5'd0) ds <= D_END; else bi <= bi - 5'd1;
            end
            default: begin
                tcx2 <= base + q; tc_ok <= 1'b1; ds <= D_IDLE;
            end
            endcase
        end
    end

    reg        cnting, waiting;
    reg [31:0] cnt;
    reg [15:0] pc;
    wire [31:0] lead = ((tcx2 + 32'd1) >> 1) - tnow;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnting <= 1'b0; waiting <= 1'b0; cnt <= 32'd0; gate <= 1'b0; pc <= 16'd0;
        end else begin
            if (gate) begin
                if (pc == 16'd1) gate <= 1'b0;
                pc <= pc - 16'd1;
            end
            if (gone) begin
                cnting <= 1'b0; waiting <= 1'b0;
            end else if (zr) begin
                waiting <= 1'b0;
            end else if (tc_ok && np != 2'd0) begin
                cnting <= 1'b1;
                cnt    <= lead[31] ? 32'd0 : lead;
            end else if (cnting) begin
                if (cnt <= 32'd1) begin
                    cnting <= 1'b0;
                    if (shi) waiting <= 1'b1;
                    else if (!gate) begin gate <= 1'b1; pc <= PULSE_US; end
                end else begin
                    cnt <= cnt - 32'd1;
                end
            end else if (waiting && !shi) begin
                waiting <= 1'b0;
                if (!gate) begin gate <= 1'b1; pc <= PULSE_US; end
            end
        end
    end
endmodule
`default_nettype wire
''')
