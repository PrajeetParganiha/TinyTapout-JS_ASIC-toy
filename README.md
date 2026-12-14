![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg) ![](../../workflows/fpga/badge.svg)

# Toy protocol emulator (Tiny Tapeout, IHP CMOS5L)

A learning-sized protocol emulator: one engine, 8 instructions, 16 words of
program memory. UART and SPI are programs loaded at run time, not hardware.
See [docs/info.md](docs/info.md) for the instruction set and pinout.

## Layout

```
src/          Verilog: project.v (Tiny Tapeout top), toy_engine.v (the engine), config.json
sw/           asm.py (assembler), model.py (cycle-exact golden model)
programs/     uart_tx.asm, spi_tx.asm
test/         cocotb tests (test.py), testbench wrapper (tb.v), Makefile
docs/         info.md, the datasheet page
info.yaml     Tiny Tapeout project settings (tiles, top module, pins)
```

## Run the tests

```
pip install -r test/requirements.txt      # cocotb 2.0.1, plus Icarus Verilog
cd test
make                                      # RTL simulation
gtkwave tb.fst                            # waveforms
```

Assemble a program: `python3 sw/asm.py programs/uart_tx.asm`

## Build the chip layout (GDS)

Push this repo to GitHub. The `gds` action runs synthesis, place and route,
timing and the Tiny Tapeout precheck, then a gate-level test runs `test.py`
against the final netlist (`make GATES=yes`).

## Numbers

Yosys with the IHP CMOS5L typical library: 1,061 cells, about 25,500 um^2,
312 flip-flops (256 of them are program memory). Fits in 2x2 tiles.
