; spi_tx.asm - SPI controller, mode 0, MSB first.
; Same chip as uart_tx.asm; only the program is different.
; Pins: 0 = MOSI (data), 1 = SCK (clock), 2 = CS (chip select, active low).

.define mosi 0
.define sck  1
.define cs   2

    set  sck, 0         ; clock idles low in mode 0
start:
    pull                ; wait for a byte from the host
    movx 7              ; 8 bits
    set  cs, 0          ; select the device
bit:
    out  mosi, msb [1]  ; put the bit on MOSI before the rising edge
    set  sck, 1 [1]     ; rising edge: device samples MOSI
    set  sck, 0         ; falling edge
    jmpxdec bit
    set  cs, 1 [3]      ; deselect
    jmp  start
