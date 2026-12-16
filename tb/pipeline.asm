; После LOAD следующая инструкция сразу использует загруженное значение.
    LDI R1, 0xF000
    LOAD R2, [R1]
    BEQ R2, R0, prepare
    JUMP 0x0400

prepare:
    LDI R3, 3
    LDI R4, 1
loop:
    SUB R3, R3, R4
    BEQ R3, R0, done
    JUMP loop
    STORE R4, [R1 + 1] ; За взятым JUMP запись не должна исполняться.
done:
    STORE R4, [R1 + 2]
    HALT
    STORE R4, [R1 + 1] ; За HALT побочных эффектов быть не должно.
