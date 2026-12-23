/******************************************************************************
 * xeltek_test48.v - 48-line socket test bitstream for Xeltek SP611S/610P
 *
 * Uses the 48 XC2S50E FT256 balls actually connected to the 48-pin ZIF socket
 * on SP611S (determined live with xeltek_probe.BIN: 48 balls that go high when
 * the fixture BIAS is 3.3 V and low at GND). Banks:
 *   A = first 16 balls, B = next 16, C = last 16 (see xeltek_test48_map.txt).
 *
 * Writable register addresses avoid D14 (USB controller) alias A_i values
 * 12,13,14,16,22 (own_stack writes D14 at runtime and FPGA sees NWE):
 *   0x30000010 (A=8)  W/R OUTA - bank A output value
 *   0x30000012 (A=9)  W/R OEA  - bank A output enable (1=drive)
 *   0x30000016 (A=11) W/R OUTB - bank B output value
 *   0x3000001E (A=15) W/R OEB  - bank B output enable
 *   0x30000022 (A=17) W/R OUTC - bank C output value
 *   0x30000024 (A=18) W/R OEC  - bank C output enable
 *   0x30000026 (A=19) W/R GEN  - bit0 global output enable (0 after config)
 *   0x3000002A (A=21) R   INA  - bank A pad readback
 *   0x3000002E (A=23) R   INB  - bank B pad readback
 *   0x30000030 (A=24) R   INC  - bank C pad readback
 ******************************************************************************/
module xeltek_test48
(
    input      [6:1]  A_i,
    inout      [15:0] D_io,
    input             NRD_i_n,
    input             NWE_i_n,
    input             NCS2_RD_i_n,
    inout      [15:0] LINE_A,
    inout      [15:0] LINE_B,
    inout      [15:0] LINE_C
);

reg [15:0] outa = 16'h0000;
reg [15:0] oea  = 16'h0000;
reg [15:0] outb = 16'h0000;
reg [15:0] oeb  = 16'h0000;
reg [15:0] outc = 16'h0000;
reg [15:0] oec  = 16'h0000;
reg        gen  = 1'b0;

wire [15:0] ina = LINE_A;
wire [15:0] inb = LINE_B;
wire [15:0] inc = LINE_C;

genvar i;
generate
    for (i = 0; i < 16; i = i + 1) begin : BANK_A
        assign LINE_A[i] = (gen && oea[i]) ? outa[i] : 1'bZ;
    end
    for (i = 0; i < 16; i = i + 1) begin : BANK_B
        assign LINE_B[i] = (gen && oeb[i]) ? outb[i] : 1'bZ;
    end
    for (i = 0; i < 16; i = i + 1) begin : BANK_C
        assign LINE_C[i] = (gen && oec[i]) ? outc[i] : 1'bZ;
    end
endgenerate

always @(posedge NWE_i_n)
begin
    case (A_i)
        6'd8:  outa <= D_io;
        6'd9:  oea  <= D_io;
        6'd11: outb <= D_io;
        6'd15: oeb  <= D_io;
        6'd17: outc <= D_io;
        6'd18: oec  <= D_io;
        6'd19: gen  <= D_io[0];
        default: ;
    endcase
end

wire rd_en = !NCS2_RD_i_n && !NRD_i_n;
reg [15:0] rd_data;
always @(*)
begin
    case (A_i)
        6'd8:  rd_data = outa;
        6'd9:  rd_data = oea;
        6'd11: rd_data = outb;
        6'd15: rd_data = oeb;
        6'd17: rd_data = outc;
        6'd18: rd_data = oec;
        6'd19: rd_data = { 15'b0, gen };
        6'd21: rd_data = ina;
        6'd23: rd_data = inb;
        6'd24: rd_data = inc;
        default: rd_data = 16'h0000;
    endcase
end

wire rd_sel = (A_i == 6'd8)  || (A_i == 6'd9)  || (A_i == 6'd11) ||
              (A_i == 6'd15) || (A_i == 6'd17) || (A_i == 6'd18) ||
              (A_i == 6'd19) || (A_i == 6'd21) || (A_i == 6'd23) ||
              (A_i == 6'd24);
assign D_io = (rd_en && rd_sel) ? rd_data : 16'hZZZZ;

endmodule
