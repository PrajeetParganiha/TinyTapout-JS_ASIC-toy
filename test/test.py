"""test.py - cocotb tests for the toy protocol emulator (Tiny Tapeout template).

Three layers of checking:
  1. Lockstep: the chip and the Python golden model run side by side, and
     their output pins must match on every clock cycle.
  2. Protocol decoders: independent Python code reads the pin waveforms and
     checks that real UART / SPI bytes come out.
  3. Random programs: random instruction words and random inputs, still in
     lockstep, to find bugs nobody thought to write a test for.

The same file runs in two modes:
  make             RTL simulation (your Verilog)
  make GATES=yes   gate-level simulation (the netlist after synthesis and
                   place-and-route). Internal signals like eng.pc do not
                   exist there, so only the output pins are compared.
"""
import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from asm import assemble
from model import ToyChip

HERE = os.path.dirname(__file__)
GATE_LEVEL = os.environ.get("GATES") == "yes"
WR, SEL, RUN, IN = 1, 2, 4, 8          # ui_in bit masks


class Harness:
    """A fake host. Drives the chip and the model together, compares every cycle."""

    def __init__(self, dut):
        self.dut, self.model = dut, ToyChip()
        self.ui, self.uio = 0, 0
        self.trace = []                    # uo_out value after each cycle

    async def start(self):
        cocotb.start_soon(Clock(self.dut.clk, 20, unit="ns").start())   # 50 MHz
        self.dut.ena.value = 1
        self.dut.ui_in.value = 0
        self.dut.uio_in.value = 0
        self.dut.rst_n.value = 0
        for _ in range(3):
            await FallingEdge(self.dut.clk)
        self.dut.rst_n.value = 1
        self.model.reset()

    async def cycle(self):
        """Apply inputs, let one rising edge happen, then compare."""
        self.dut.ui_in.value = self.ui
        self.dut.uio_in.value = self.uio
        self.model.step(self.ui, self.uio)
        await FallingEdge(self.dut.clk)
        got, want = int(self.dut.uo_out.value), self.model.uo_out
        assert got == want, f"cycle {len(self.trace)}: chip {got:08b} != model {want:08b}"
        if not GATE_LEVEL:
            pc = int(self.dut.user_project.eng.pc.value)
            assert pc == self.model.pc, f"cycle {len(self.trace)}: pc {pc} != model {self.model.pc}"
        self.trace.append(got)

    async def write(self, sel, byte):
        self.uio = byte
        self.ui = (self.ui & ~(WR | SEL)) | (SEL if sel else 0) | WR
        await self.cycle()
        self.ui &= ~WR
        await self.cycle()

    async def load(self, words):
        self.ui &= ~RUN
        await self.cycle()
        for w in (words + [0xE000] * 16)[:16]:     # pad with NOPs
            await self.write(0, w & 0xFF)
            await self.write(0, w >> 8)

    async def send(self, byte, max_wait=400):
        """Wait for the mailbox to be empty, then give the engine a byte."""
        for _ in range(max_wait):
            if not (self.trace[-1] >> 4) & 1:
                break
            await self.cycle()
        await self.write(1, byte)


def program(name):
    with open(os.path.join(HERE, "..", "programs", name)) as f:
        return assemble(f.read())


def pin(trace, n):
    return [(v >> n) & 1 for v in trace]


def decode_uart(tx, bit_time):
    """Find each start bit, then sample every bit in its middle."""
    out, i = [], 0
    while i < len(tx) - 1:
        if tx[i] == 1 and tx[i + 1] == 0:
            start = i + 1
            if start + bit_time * 10 > len(tx):
                break
            mid = start + bit_time // 2
            assert tx[mid] == 0, "bad start bit"
            byte = sum(tx[mid + bit_time * (k + 1)] << k for k in range(8))
            assert tx[mid + bit_time * 9] == 1, "bad stop bit"
            out.append(byte)
            i = start + bit_time * 9
        else:
            i += 1
    return out


def decode_spi(mosi, sck, cs):
    """Sample MOSI on each rising SCK edge while CS is low, MSB first."""
    out, bits = [], []
    for i in range(1, len(sck)):
        if cs[i - 1] == 1 and cs[i] == 0:
            bits = []
        if cs[i] == 0 and sck[i - 1] == 0 and sck[i] == 1:
            bits.append(mosi[i])
            if len(bits) == 8:
                out.append(sum(b << (7 - k) for k, b in enumerate(bits)))
                bits = []
    return out


@cocotb.test()
async def test_uart_tx(dut):
    bit_time = 8                                  # must match programs/uart_tx.asm
    h = Harness(dut)
    await h.start()
    await h.load(program("uart_tx.asm"))
    h.ui |= RUN
    data = [0x55, 0xA5, 0x00, 0xFF] + [random.randrange(256) for _ in range(6)]
    for b in data:
        await h.send(b)
    for _ in range(25 * bit_time):                # time for the last two frames
        await h.cycle()
    got = decode_uart(pin(h.trace, 0), bit_time)
    assert got == data, f"UART sent {got}, expected {data}"


@cocotb.test()
async def test_spi_tx(dut):
    h = Harness(dut)
    await h.start()
    await h.load(program("spi_tx.asm"))           # same chip, different program
    h.ui |= RUN
    data = [0xA5, 0x3C] + [random.randrange(256) for _ in range(6)]
    for b in data:
        await h.send(b)
    for _ in range(150):
        await h.cycle()
    got = decode_spi(pin(h.trace, 0), pin(h.trace, 1), pin(h.trace, 2))
    assert got == data, f"SPI sent {got}, expected {data}"


@cocotb.test()
async def test_random_programs(dut):
    """Random programs + random inputs. Only checks chip == model, every cycle."""
    rng = random.Random(1234)
    h = Harness(dut)
    await h.start()
    for _ in range(20):
        await h.load([rng.randrange(1 << 16) for _ in range(16)])
        h.ui |= RUN
        for _ in range(300):
            if rng.random() < 0.05:
                await h.write(1, rng.randrange(256))   # host pushes data
            h.ui = (h.ui & ~IN) | (IN if rng.random() < 0.5 else 0)
            await h.cycle()
