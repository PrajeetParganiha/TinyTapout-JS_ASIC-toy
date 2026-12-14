; uart_tx.asm - UART transmitter on pin 0.
; One bit = 8 clock cycles. Frame: start bit (0), 8 data bits LSB first, stop bit (1).
; Timing check: every instruction costs 1 + delay cycles.

.define tx 0

start:
    pull                ; wait for a byte from the host
    movx 7              ; loop counter: 8 data bits
    set  tx, 0 [7]      ; start bit: 1 + 7 = 8 cycles
bit:
    out  tx [6]         ; data bit:  1 + 6 ...
    jmpxdec bit         ;            ... + 1 = 8 cycles per bit
    set  tx, 1 [7]      ; stop bit: at least 8 cycles
    jmp  start
