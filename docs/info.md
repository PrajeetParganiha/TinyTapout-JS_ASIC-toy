## How it works

A tiny protocol emulator. One engine runs a program of up to 16 instructions
that wiggles four output pins with exact timing, so a protocol like UART or
SPI is a program you load, not fixed hardware.

Each instruction is 16 bits: `[15:13] opcode | [12:8] delay | [7:0] arg`, and
takes exactly `1 + delay` clock cycles.

| Op | Instruction | Does |
|----|-------------|------|
| 0 | `set pin, v` | drive a pin to 0 or 1 |
| 1 | `out pin[, msb]` | put the next bit of the shift register on a pin |
| 2 | `pull` | load a byte from the host mailbox (waits if empty) |
| 3 | `movx n` | loop counter X = n |
| 4 | `jmpxdec addr` | if X != 0: X = X - 1 and jump |
| 5 | `jmp addr` | jump |
| 6 | `wait v` | wait until the IN pin equals v |
| 7 | `nop` | do nothing |

`sw/asm.py` assembles text programs from `programs/` into instruction words.

## How to test

1. Reset the design. Hold RUN (`ui[2]`) low.
2. Load the program: for each instruction, put the low byte on `uio[7:0]`
   with SEL (`ui[1]`) low and pulse WR (`ui[0]`), then do the same with the
   high byte. Instructions fill addresses 0, 1, 2 ... in order.
3. Set RUN high. The engine starts at address 0.
4. Send data: wait until MBOX_FULL (`uo[4]`) is low, put a byte on `uio[7:0]`
   with SEL high, and pulse WR.

With `programs/uart_tx.asm` loaded, `uo[0]` sends each byte as UART at
8 clock cycles per bit. With `programs/spi_tx.asm`, `uo[0..2]` are MOSI, SCK
and CS (SPI mode 0).

## External hardware

None. A logic analyzer on `uo[0..3]` shows the protocol output.
