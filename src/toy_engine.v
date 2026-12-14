// toy_engine.v - the "CPU" of the toy protocol emulator.
//
// One engine, 8 instructions, 4 output pins, 1 input pin.
// Every instruction takes exactly (1 + delay) clock cycles, so pin timing
// is exact. That is the whole trick behind a protocol emulator.
//
// Instruction word (16 bits):
//   [15:13] opcode
//   [12:8]  delay  (0..31 extra cycles after the instruction)
//   [7:0]   arg
//
//   op  name      what it does
//   0   SET       pins[arg[1:0]] <= arg[4]
//   1   OUT       pins[arg[1:0]] <= next bit of OSR (LSB first, or MSB first if arg[7])
//   2   PULL      OSR <= byte from host mailbox (waits if mailbox empty)
//   3   MOVX      X <= arg
//   4   JMPXDEC   if X != 0 { X <= X-1; pc <= arg } else pc <= pc+1
//   5   JMP       pc <= arg
//   6   WAIT      wait until input pin == arg[0]
//   7   NOP       do nothing
`default_nettype none
`timescale 1ns / 1ps

module toy_engine (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        run,        // 0 = held at pc 0
    input  wire [15:0] instr,      // instruction at current pc (from program memory)
    input  wire        mbox_full,  // host mailbox has a byte
    input  wire [7:0]  mbox_data,
    input  wire        in_pin,
    output reg  [3:0]  pc,
    output reg  [3:0]  pins,
    output wire        pop         // engine took the mailbox byte this cycle
);
  localparam SET = 3'd0, OUT = 3'd1, PULL = 3'd2, MOVX = 3'd3,
             JMPXDEC = 3'd4, JMP = 3'd5, WAIT = 3'd6;  // 7 = NOP (default)

  wire [2:0] op    = instr[15:13];
  wire [4:0] delay = instr[12:8];
  wire [7:0] arg   = instr[7:0];

  reg [4:0] dly;   // remaining delay cycles
  reg [7:0] x;     // loop counter
  reg [7:0] osr;   // output shift register

  wire executing = run && (dly == 5'd0);
  assign pop = executing && (op == PULL) && mbox_full;

  always @(posedge clk) begin
    if (!rst_n) begin
      // ASIC rule: flops do not start at 0, so reset everything explicitly.
      pc   <= 4'd0;
      dly  <= 5'd0;
      x    <= 8'd0;
      osr  <= 8'd0;
      pins <= 4'b1111;             // idle high (UART idle, SPI CS inactive)
    end else if (!run) begin
      pc  <= 4'd0;
      dly <= 5'd0;
    end else if (dly != 5'd0) begin
      dly <= dly - 5'd1;           // burning delay cycles
    end else begin
      case (op)
        SET: begin
          pins[arg[1:0]] <= arg[4];
          pc <= pc + 4'd1; dly <= delay;
        end
        OUT: begin
          if (arg[7]) begin pins[arg[1:0]] <= osr[7]; osr <= {osr[6:0], 1'b0}; end
          else        begin pins[arg[1:0]] <= osr[0]; osr <= {1'b0, osr[7:1]}; end
          pc <= pc + 4'd1; dly <= delay;
        end
        PULL: begin
          if (mbox_full) begin osr <= mbox_data; pc <= pc + 4'd1; dly <= delay; end
          // else: stall on this instruction
        end
        MOVX: begin
          x <= arg; pc <= pc + 4'd1; dly <= delay;
        end
        JMPXDEC: begin
          if (x != 8'd0) begin x <= x - 8'd1; pc <= arg[3:0]; end
          else           pc <= pc + 4'd1;
          dly <= delay;
        end
        JMP: begin
          pc <= arg[3:0]; dly <= delay;
        end
        WAIT: begin
          if (in_pin == arg[0]) begin pc <= pc + 4'd1; dly <= delay; end
          // else: stall
        end
        default: begin  // NOP
          pc <= pc + 4'd1; dly <= delay;
        end
      endcase
    end
  end
endmodule
