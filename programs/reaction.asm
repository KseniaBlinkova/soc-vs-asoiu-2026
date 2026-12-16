; R1 — база MMIO, R2 — единица/маска кнопки, R3 — состояние LFSR.
; R4 — счётчик паузы или реакции, R5 — временное значение, R6 — предел счёта.
.equ IO, 0xF000
.equ BUTTONS, 0
.equ LED, 1
.equ RESULT, 2
.equ SEED, 3
.equ LFSR_TAPS, 0xB400
.equ DELAY_MASK, 0x003F
.equ MIN_DELAY, 32
.equ MAX_SCORE, 0xFFFF

    LDI R1, IO
    LDI R2, 1
    LDI R6, MAX_SCORE
    LOAD R3, [R1 + SEED]
    BEQ R3, R0, seed_zero
    JUMP wait_release
seed_zero:
    ADD R3, R2, R0

wait_release:
    LOAD R5, [R1 + BUTTONS]
    AND R5, R5, R2
    BEQ R5, R2, wait_release

    ; Один шаг 16-битного Galois LFSR. Из ненулевого состояния ноль недостижим.
    AND R5, R3, R2
    SHR R3, R3, R2
    BEQ R5, R0, prepare_delay
    LDI R5, LFSR_TAPS
    XOR R3, R3, R5

prepare_delay:
    LDI R5, DELAY_MASK
    AND R4, R3, R5
    LDI R5, MIN_DELAY
    ADD R4, R4, R5
delay:
    LOAD R5, [R1 + BUTTONS]
    AND R5, R5, R2
    BEQ R5, R2, wait_release
    SUB R4, R4, R2
    BEQ R4, R0, cue
    JUMP delay

cue:
    ADD R4, R0, R0
    STORE R2, [R1 + LED]
measure:
    LOAD R5, [R1 + BUTTONS]
    AND R5, R5, R2
    BEQ R5, R2, publish
    BEQ R4, R6, measure
    ADD R4, R4, R2
    JUMP measure

publish:
    STORE R4, [R1 + RESULT]
    STORE R0, [R1 + LED]
    JUMP wait_release
