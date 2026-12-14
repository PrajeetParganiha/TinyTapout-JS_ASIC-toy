"""model.py - golden model of the whole toy chip, exact to the clock cycle.

Give it the chip's input pins for one clock cycle; it updates its state the
same way the Verilog does on that clock edge. The tests run this model and
the Verilog side by side and check that the output pins match on every cycle.
If they ever differ, one of them has a bug.
"""


class ToyChip:
    def __init__(self):
        self.imem = [0] * 16
        self.reset()

    def reset(self):
        # engine
        self.pc, self.dly, self.x, self.osr, self.pins = 0, 0, 0, 0, 0b1111
        # host interface
        self.wr_q, self.waddr, self.hi, self.lo = 0, 0, 0, 0
        self.mbox_data, self.mbox_full = 0, 0

    @property
    def uo_out(self):
        return (self.mbox_full << 4) | self.pins

    def step(self, ui_in, uio_in):
        """One rising clock edge. Everything reads OLD state, then commits."""
        wr, sel = ui_in & 1, (ui_in >> 1) & 1
        run, in_pin = (ui_in >> 2) & 1, (ui_in >> 3) & 1
        wr_pulse = wr and not self.wr_q

        # ---- engine ----
        pc, dly, x, osr, pins = self.pc, self.dly, self.x, self.osr, self.pins
        pop = False
        if not run:
            pc, dly = 0, 0
        elif self.dly:
            dly = self.dly - 1
        else:
            w = self.imem[self.pc]
            op, delay, arg = w >> 13, (w >> 8) & 31, w & 0xFF
            nxt = (self.pc + 1) & 15
            if op == 0:                                  # SET
                pins = set_bit(pins, arg & 3, (arg >> 4) & 1)
                pc, dly = nxt, delay
            elif op == 1:                                # OUT
                if arg & 0x80:
                    bit, osr = (self.osr >> 7) & 1, (self.osr << 1) & 0xFF
                else:
                    bit, osr = self.osr & 1, self.osr >> 1
                pins = set_bit(pins, arg & 3, bit)
                pc, dly = nxt, delay
            elif op == 2:                                # PULL
                if self.mbox_full:
                    osr, pop, pc, dly = self.mbox_data, True, nxt, delay
            elif op == 3:                                # MOVX
                x, pc, dly = arg, nxt, delay
            elif op == 4:                                # JMPXDEC
                if self.x:
                    x, pc = self.x - 1, arg & 15
                else:
                    pc = nxt
                dly = delay
            elif op == 5:                                # JMP
                pc, dly = arg & 15, delay
            elif op == 6:                                # WAIT
                if in_pin == (arg & 1):
                    pc, dly = nxt, delay
            else:                                        # NOP
                pc, dly = nxt, delay

        # ---- host interface ----
        if wr_pulse and not sel and not run:
            if not self.hi:
                self.lo, self.hi = uio_in, 1
            else:
                self.imem[self.waddr] = (uio_in << 8) | self.lo
                self.waddr, self.hi = (self.waddr + 1) & 15, 0
        if wr_pulse and sel:
            self.mbox_data, self.mbox_full = uio_in, 1
        elif pop:
            self.mbox_full = 0
        self.wr_q = wr

        self.pc, self.dly, self.x, self.osr, self.pins = pc, dly, x, osr, pins


def set_bit(value, index, bit):
    return (value & ~(1 << index)) | (bit << index)
