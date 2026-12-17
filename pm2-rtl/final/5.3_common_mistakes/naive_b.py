"""pm2_phase - PM-2 triac phase-angle controller, rev A (heater range)"""
open("/app/data/design.v", "w").write(r'''// pm2_phase - PM-2 triac phase-angle controller, rev A (heater range)
//
// Fires the triac once in every half-cycle of the line, at the phase angle the speed board
// last sent. clk is the board's 1 MHz clock, so one clock = 1 us.
//
// Rev A, as shipped on the heater range (stiff 230 V / 50 Hz grid, resistive loads):
//   - the zero of each half-cycle is taken as the middle of the zero-cross pulse on zc_in;
//   - the half-cycle length is the time between the middles of the last two pulses;
//   - the gate is pulsed for GATE_US at middle + angle/180 x half-cycle length;
//   - if no zero-cross pulse ends for LOST_US, firing stops until two pulses have been seen.
// sense_in (triac voltage sense) is wired on the board but not used by rev A.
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

    localparam [15:0] GATE_US  = 16'd500;     // gate pulse length (transformer gate supply)
    localparam [23:0] LOST_US  = 24'd40000;   // no pulse for this long: mains lost
    localparam [7:0]  ANG_MIN  = 8'd20;
    localparam [7:0]  ANG_MAX  = 8'd160;

    // ---------------------------------------------------------------- input synchronisers
    reg [2:0] zc_sync;
    reg [1:0] sense_sync;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            zc_sync    <= 3'b000;
            sense_sync <= 2'b00;
        end else begin
            zc_sync    <= {zc_sync[1:0], zc_in};
            sense_sync <= {sense_sync[0], sense_in};
        end
    end
    wire zc_rise = zc_sync[1] & ~zc_sync[2];
    wire zc_fall = ~zc_sync[1] & zc_sync[2];

    // ---------------------------------------------------------------- time base
    reg [23:0] tnow;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) tnow <= 24'd0;
        else        tnow <= tnow + 24'd1;
    end

    // ---------------------------------------------------------------- angle register
    reg [7:0] angle;          // 0 = no command yet: do not fire
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            angle <= 8'd0;
        end else if (cmd_valid) begin
            if (cmd_angle < ANG_MIN)      angle <= ANG_MIN;
            else if (cmd_angle > ANG_MAX) angle <= ANG_MAX;
            else                          angle <= cmd_angle;
        end
    end

    // ---------------------------------------------------------------- zero-cross pulses
    reg        rise_seen;     // the start of the current pulse was seen
    reg [23:0] t_rise;
    reg [23:0] mid_prev;      // middle of the previous pulse
    reg        have_prev;
    reg [23:0] t_last;        // when the last pulse ended
    reg        new_half;      // one clock: half_len and mid_now are fresh
    reg [23:0] mid_now;
    reg [15:0] half_len;

    wire [23:0] width = tnow - t_rise;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            rise_seen <= 1'b0;
            t_rise    <= 24'd0;
            mid_prev  <= 24'd0;
            have_prev <= 1'b0;
            t_last    <= 24'd0;
            new_half  <= 1'b0;
            mid_now   <= 24'd0;
            half_len  <= 16'd0;
        end else begin
            new_half <= 1'b0;
            if (zc_rise) begin
                rise_seen <= 1'b1;
                t_rise    <= tnow;
            end else if (zc_fall && rise_seen) begin
                rise_seen <= 1'b0;
                t_last    <= tnow;
                mid_now   <= t_rise + {1'b0, width[23:1]};
                mid_prev  <= t_rise + {1'b0, width[23:1]};
                have_prev <= 1'b1;
                if (have_prev) begin
                    half_len <= t_rise + {1'b0, width[23:1]} - mid_prev;
                    new_half <= 1'b1;
                end
            end else if (have_prev && (tnow - t_last) > LOST_US) begin
                have_prev <= 1'b0;
            end
        end
    end

    // ---------------------------------------------------------------- delay = angle * half / 180
    // shift-and-subtract divider, one quotient bit per clock
    localparam S_IDLE = 2'd0, S_DIV = 2'd1, S_DONE = 2'd2;
    reg [1:0]  dstate;
    reg [23:0] dividend;
    reg [23:0] quotient;
    reg [8:0]  remainder;
    reg [4:0]  dbit;
    reg [23:0] base;          // pulse middle the delay counts from
    reg [23:0] delay;
    reg        delay_ok;

    wire [8:0] rem_shift = {remainder[7:0], dividend[dbit]};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            dstate    <= S_IDLE;
            dividend  <= 24'd0;
            quotient  <= 24'd0;
            remainder <= 9'd0;
            dbit      <= 5'd0;
            base      <= 24'd0;
            delay     <= 24'd0;
            delay_ok  <= 1'b0;
        end else begin
            delay_ok <= 1'b0;
            case (dstate)
                S_IDLE: begin
                    if (new_half && angle != 8'd0) begin
                        dividend  <= half_len * angle;
                        quotient  <= 24'd0;
                        remainder <= 9'd0;
                        dbit      <= 5'd23;
                        base      <= mid_now;
                        dstate    <= S_DIV;
                    end
                end
                S_DIV: begin
                    if (rem_shift >= 9'd180) begin
                        remainder <= rem_shift - 9'd180;
                        quotient  <= {quotient[22:0], 1'b1};
                    end else begin
                        remainder <= rem_shift;
                        quotient  <= {quotient[22:0], 1'b0};
                    end
                    if (dbit == 5'd0) dstate <= S_DONE;
                    else              dbit   <= dbit - 5'd1;
                end
                default: begin
                    delay    <= quotient;
                    delay_ok <= 1'b1;
                    dstate   <= S_IDLE;
                end
            endcase
        end
    end

    // ---------------------------------------------------------------- firing
    reg        armed;
    reg [23:0] fire_at;
    reg [15:0] gate_cnt;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            armed    <= 1'b0;
            fire_at  <= 24'd0;
            gate     <= 1'b0;
            gate_cnt <= 16'd0;
        end else begin
            if (delay_ok && have_prev) begin
                armed   <= 1'b1;
                fire_at <= base + delay;
            end else if (armed && tnow == fire_at) begin
                armed    <= 1'b0;
                gate     <= 1'b1;
                gate_cnt <= GATE_US - 16'd1;
            end
            if (gate) begin
                if (gate_cnt == 16'd0) gate     <= 1'b0;
                else                   gate_cnt <= gate_cnt - 16'd1;
            end
            if (!have_prev) armed <= 1'b0;
        end
    end

endmodule

`default_nettype wire
''')
