"""asm.py - assembler for the toy protocol emulator.

Turns a text program into 16-bit instruction words.

Syntax (one instruction per line, ';' starts a comment):
    .define name value      give a pin or number a name
    label:                  mark a jump target
    set  pin, 0|1  [d]      drive a pin
    out  pin [, msb] [d]    shift next OSR bit onto a pin
    pull           [d]      take a byte from the host mailbox
    movx n         [d]      X = n
    jmpxdec label  [d]      if X != 0: X -= 1, jump
    jmp  label     [d]      jump
    wait 0|1       [d]      wait for the input pin
    nop            [d]
'[d]' is an optional delay in square brackets, e.g.  set 0, 1 [7]

Usage:  python3 asm.py program.asm      (prints hex words)
"""
import re
import sys

OPCODES = {"set": 0, "out": 1, "pull": 2, "movx": 3,
           "jmpxdec": 4, "jmp": 5, "wait": 6, "nop": 7}


def assemble(text):
    defines, labels, lines = {}, {}, []

    # Pass 1: collect defines, labels, and instruction lines.
    for raw in text.splitlines():
        line = raw.split(";")[0].strip()
        if not line:
            continue
        if line.startswith(".define"):
            _, name, value = line.split()
            defines[name] = int(value, 0)
            continue
        if line.endswith(":"):
            labels[line[:-1]] = len(lines)
            continue
        lines.append(line)

    def value(tok):
        tok = tok.strip()
        if tok in defines:
            return defines[tok]
        if tok in labels:
            return labels[tok]
        return int(tok, 0)

    # Pass 2: encode each instruction.
    words = []
    for line in lines:
        delay = 0
        m = re.search(r"\[(\d+)\]\s*$", line)
        if m:
            delay = int(m.group(1))
            line = line[:m.start()].strip()
        if not 0 <= delay <= 31:
            raise ValueError(f"delay out of range: {line}")

        parts = line.split(None, 1)
        name = parts[0].lower()
        args = [a.strip() for a in parts[1].split(",")] if len(parts) > 1 else []
        if name not in OPCODES:
            raise ValueError(f"unknown instruction: {line}")

        if name == "set":
            arg = (value(args[0]) & 3) | ((value(args[1]) & 1) << 4)
        elif name == "out":
            msb = len(args) > 1 and args[1].lower() == "msb"
            arg = (value(args[0]) & 3) | (0x80 if msb else 0)
        elif name in ("movx", "jmpxdec", "jmp", "wait"):
            arg = value(args[0]) & 0xFF
        else:  # pull, nop
            arg = 0

        words.append((OPCODES[name] << 13) | (delay << 8) | arg)

    if len(words) > 16:
        raise ValueError(f"program has {len(words)} instructions; max is 16")
    return words


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        for i, w in enumerate(assemble(f.read())):
            print(f"{i:2d}: {w:04x}")
