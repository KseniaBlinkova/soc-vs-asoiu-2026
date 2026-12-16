; Эквивалент вручную закодированного reverse.bin.
LDI R1, 0x0010
LDI R2, 0x001F
LDI R3, 8
LDI R4, 1

swap:
    LOAD R5, [R1]
    LOAD R6, [R2]
    STORE R6, [R1]
    STORE R5, [R2]
    ADD R1, R1, R4
    SUB R2, R2, R4
    SUB R3, R3, R4
    BEQ R3, R0, done
    JUMP swap
done:
    HALT
