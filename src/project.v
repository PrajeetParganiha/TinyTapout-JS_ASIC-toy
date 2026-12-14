// project.v - Tiny Tapeout top level for the toy protocol emulator.
//
// The port list is the fixed Tiny Tapeout interface, so this file can drop
// into the Tiny Tapeout template's src/ folder.
//
// Pins:
//   ui_in[0]   WR   - host write strobe (one write per rising edge)
//   ui_in[1]   SEL  - 0: program byte, 1: data byte for the mailbox
//   ui_in[2]   RUN  - 1: engine runs, 0: engine held (load program while 0)
//   ui_in[3]   IN   - protocol input pin (used by WAIT)
//   uio_in     DATA - the byte being written by the host
//   uo_out[3:0]     - the 4 protocol output pins driven by the engine
//   uo_out[4]       - mailbox full (host waits for 0 before writing a data byte)
//
// Loading a program: with RUN=0, write each 16-bit instruction as two
// bytes, low byte first. Addresses auto-increment from 0 after reset.
//
// The real design would use an SPI host port instead of this parallel bus,
// and synchronizers on the inputs. The toy keeps the host side as simple as
// possible so the engine is easy to see.
`default_nettype none
`timescale 1ns / 1ps

module tt_um_prajeetparganiha_toy (
    input  wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input  wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input  wire       ena,
    input  wire       clk,
    input  wire       rst_n
);
  wire wr     = ui_in[0];
  wire sel    = ui_in[1];
  wire run    = ui_in[2];
  wire in_pin = ui_in[3];

  // ---- host interface --------------------------------------------------
  reg       wr_q;
  wire      wr_pulse = wr & ~wr_q;     // one write per strobe
  reg [3:0] waddr;                     // next program address
  reg       hi;                        // 0: expecting low byte, 1: high byte
  reg [7:0] lo_byte;
  reg [7:0] mbox_data;                 // 1-byte mailbox (the toy "FIFO")
  reg       mbox_full;

  // ---- program memory: 16 instructions in flip-flops ---------------------
  reg [15:0] imem [0:15];

  wire [3:0] pc;
  wire [3:0] pins;
  wire       pop;

  always @(posedge clk) begin
    if (!rst_n) begin
      wr_q <= 1'b0; waddr <= 4'd0; hi <= 1'b0; lo_byte <= 8'd0;
      mbox_data <= 8'd0; mbox_full <= 1'b0;
    end else begin
      wr_q <= wr;

      if (wr_pulse && !sel && !run) begin
        if (!hi) begin
          lo_byte <= uio_in; hi <= 1'b1;
        end else begin
          imem[waddr] <= {uio_in, lo_byte};
          waddr <= waddr + 4'd1; hi <= 1'b0;
        end
      end

      if (wr_pulse && sel) begin
        mbox_data <= uio_in; mbox_full <= 1'b1;
      end else if (pop) begin
        mbox_full <= 1'b0;
      end
    end
  end

  toy_engine eng (
      .clk(clk), .rst_n(rst_n), .run(run),
      .instr(imem[pc]),
      .mbox_full(mbox_full), .mbox_data(mbox_data),
      .in_pin(in_pin),
      .pc(pc), .pins(pins), .pop(pop)
  );

  assign uo_out  = {3'b000, mbox_full, pins};
  assign uio_out = 8'h00;
  assign uio_oe  = 8'h00;      // all bidirectional pins are inputs

  // Tell the linter these inputs are unused on purpose.
  wire _unused = &{ena, ui_in[7:4], 1'b0};
endmodule
