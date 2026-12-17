// Smoke test for pm2_phase (run: make -s). A quick check that the design builds and fires.
// It is NOT the acceptance test: one heater on a stiff 230 V / 50 Hz line with matched
// zero-cross thresholds (50 V / 50 V), angle 90, for 200 ms. It checks only that the gate fires
// once in each half-cycle from the 6th zero on, within 300 us of 90 deg. Simulated line model.
`timescale 1ns/1ps
module tb_smoke;
    reg clk, rst_n, zc, sense, cmd_valid;
    reg [7:0] cmd_angle;
    wire gate;
    pm2_phase dut (.clk(clk), .rst_n(rst_n), .zc_in(zc), .sense_in(sense),
                   .cmd_valid(cmd_valid), .cmd_angle(cmd_angle), .gate(gate));
    initial clk = 1'b0;
    always #500 clk = ~clk;

    real ph, v, zlast;
    integer n, k, kprev, nzero, fired, errs, on, gprev, half_fires;
    initial begin
        rst_n = 1'b1; zc = 1'b1; sense = 1'b1; cmd_valid = 1'b0; cmd_angle = 8'd0;
        ph = 1.0; kprev = 0; nzero = 0; errs = 0; on = 0; gprev = 0; half_fires = 0; zlast = 0.0;
        #300 rst_n = 1'b0;
        #5000 rst_n = 1'b1;
        for (n = 0; n < 200000; n = n + 1) begin
            @(negedge clk);
            cmd_valid = (n == 1000);
            cmd_angle = 8'd90;
            ph = ph + 2.0 * 3.14159265358979 * 50.0e-6;
            v = 325.0 * $sin(ph);
            k = $rtoi($floor(ph / 3.14159265358979));
            if (k != kprev) begin
                if (nzero >= 6 && half_fires != 1) begin
                    $display("smoke: %0d gate pulses in the half-cycle before %0.3f ms", half_fires, n / 1000.0);
                    errs = errs + 1;
                end
                kprev = k; nzero = nzero + 1; half_fires = 0; zlast = n; on = 0;
            end
            if (gate === 1'b1 && gprev == 0) begin
                half_fires = half_fires + 1;
                if (nzero >= 6 && (n - zlast < 4700.0 || n - zlast > 5300.0)) begin
                    $display("smoke: gate at %0.0f us after the zero, expected about 5000", n - zlast);
                    errs = errs + 1;
                end
                on = 1;
            end
            gprev = (gate === 1'b1);
            zc = (v > -50.0) && (v < 50.0);
            sense = on || (v > -20.0 && v < 20.0);
        end
        if (errs == 0) $display("SMOKE PASS");
        else           $display("SMOKE FAIL (%0d)", errs);
        $finish;
    end
endmodule
