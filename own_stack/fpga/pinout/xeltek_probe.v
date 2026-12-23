/******************************************************************************
 * xeltek_probe.v - input-only pinout probe bitstream for Xeltek SP611S/610P
 *
 * All 152 XC2S50E FT256 I/O balls not used by the host CPU bus are configured
 * as plain Hi-Z inputs (no output drivers). Their pad values are readable as
 * 16-bit words at 0x30000010 + 2*k (k = 0..9, A_i = 8..17):
 *   word k = probe[k*16 +: 16] (last word zero-padded).
 * The host bus uses the same A_i[6:1], D_io[15:0], NRD_i_n, NCS2_RD_i_n pins
 * as the original xeltek.v. NWE_i_n (GCK2/B8) is present on the board but unused.
 * (Dedicated GCK T9/T8/C8 are not probed; they need GCLKIOB primitives and are
 * not expected to be socket lines.)
 ******************************************************************************/
module xeltek_probe
(
    input      [6:1]  A_i,
    inout      [15:0] D_io,
    input             NRD_i_n,
    input             NWE_i_n,
    input             NCS2_RD_i_n,
    input      [151:0] probe
);

wire rd_en = !NCS2_RD_i_n && !NRD_i_n;

reg [15:0] rd_data;
always @(*)
begin
    case (A_i)
        6'd8: rd_data = probe[15:0];
        6'd9: rd_data = probe[31:16];
        6'd10: rd_data = probe[47:32];
        6'd11: rd_data = probe[63:48];
        6'd12: rd_data = probe[79:64];
        6'd13: rd_data = probe[95:80];
        6'd14: rd_data = probe[111:96];
        6'd15: rd_data = probe[127:112];
        6'd16: rd_data = probe[143:128];
        6'd17: rd_data = { 8'b0, probe[151:144] };
        default: rd_data = 16'h0000;
    endcase
end

assign D_io = (rd_en && (A_i >= 6'd8 && A_i <= 6'd17)) ? rd_data : 16'hZZZZ;

endmodule
