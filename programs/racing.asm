; R1 — база MMIO, R2 — единица, R3 — маска машины. R4–R7 — временные.
; RAM[0..7] — маски препятствий по строкам, от верхней до нижней.
.equ IO, 0xF000
.equ BUTTONS, 0
.equ SEED, 3
.equ MATRIX, 0x10
.equ FRAME, 0x18
.equ OUTPUT_SCORE, 0x19

.equ ROAD, 8
.equ SPAWN, 9
.equ RNG, 10
.equ SCORE, 11
.equ OVER, 12

.equ LEFT_LANE, 0x02
.equ MIDDLE_LANE, 0x08
.equ RIGHT_LANE, 0x20
.equ LEFT, 2
.equ RIGHT, 4
.equ BOTTOM, 7
.equ ROAD_START, 0xCC
.equ ROAD_EDGES, 0x81
.equ TAPS, 0xB400

    LDI R1, IO
    LDI R2, 1
    LOAD R4, [R1 + SEED]
    BEQ R4, R0, seed_one
    JUMP save_seed
seed_one:
    ADD R4, R2, R0
save_seed:
    STORE R4, [R0 + RNG]

restart:
    LDI R3, MIDDLE_LANE
    LDI R4, BOTTOM
clear_rows:
    STORE R0, [R4]
    BEQ R4, R0, init_state
    SUB R4, R4, R2
    JUMP clear_rows
init_state:
    LDI R4, ROAD_START
    STORE R4, [R0 + ROAD]
    STORE R0, [R0 + SPAWN]
    STORE R0, [R0 + SCORE]
    STORE R0, [R0 + OVER]
    JUMP render

game_loop:
    LOAD R4, [R1 + BUTTONS]
    LDI R5, 6
    AND R4, R4, R5
    LDI R5, LEFT
    BEQ R4, R5, move_left
    LDI R5, RIGHT
    BEQ R4, R5, move_right
    JUMP move_obstacles
move_left:
    LDI R5, LEFT_LANE
    BEQ R3, R5, move_obstacles
    LDI R5, 2
    SHR R3, R3, R5
    JUMP move_obstacles
move_right:
    LDI R5, RIGHT_LANE
    BEQ R3, R5, move_obstacles
    LDI R5, 2
    SHL R3, R3, R5

move_obstacles:
    LDI R4, BOTTOM
shift_rows:
    LOAD R5, [R4 - 1]
    STORE R5, [R4]
    SUB R4, R4, R2
    BEQ R4, R0, spawn
    JUMP shift_rows

spawn:
    LOAD R4, [R0 + SPAWN]
    BEQ R4, R0, new_obstacle
    SUB R4, R4, R2
    STORE R4, [R0 + SPAWN]
    STORE R0, [R0]
    JUMP move_road
new_obstacle:
    LOAD R4, [R0 + RNG]
next_random:
    AND R5, R4, R2
    SHR R4, R4, R2
    BEQ R5, R0, choose_lane
    LDI R5, TAPS
    XOR R4, R4, R5
choose_lane:
    LDI R6, 3
    AND R5, R4, R6
    BEQ R5, R6, next_random
    STORE R4, [R0 + RNG]
    ; Номер полосы 0..2 превращается в номер столбца 1, 3 или 5.
    ADD R5, R5, R5
    ADD R5, R5, R2
    SHL R5, R2, R5
    STORE R5, [R0]
    LDI R4, 2
    STORE R4, [R0 + SPAWN]

move_road:
    LOAD R4, [R0 + ROAD]
    LANE_SHIFT R4, R4
    STORE R4, [R0 + ROAD]

    LOAD R4, [R0 + BOTTOM]
    BEQ R4, R0, render
    AND R5, R4, R3
    BEQ R5, R0, count_pass
    STORE R2, [R0 + OVER]
    JUMP render
count_pass:
    LOAD R4, [R0 + SCORE]
    LDI R5, 0xFFFF
    BEQ R4, R5, render
    ADD R4, R4, R2
    STORE R4, [R0 + SCORE]

render:
    LOAD R4, [R0 + ROAD]
    ADD R5, R0, R0
render_row:
    LOAD R6, [R5]
    AND R7, R4, R2
    BEQ R7, R0, check_bottom
    LDI R7, ROAD_EDGES
    OR R6, R6, R7
check_bottom:
    LDI R7, BOTTOM
    BEQ R5, R7, render_bottom
    ADD R7, R1, R5
    STORE R6, [R7 + MATRIX]
    SHR R4, R4, R2
    ADD R5, R5, R2
    JUMP render_row
render_bottom:
    OR R6, R6, R3
    ADD R7, R1, R5
    STORE R6, [R7 + MATRIX]

    LOAD R4, [R0 + SCORE]
    STORE R4, [R1 + OUTPUT_SCORE]
    LOAD R4, [R0 + OVER]
    STORE R4, [R1 + FRAME]
    BEQ R4, R0, game_loop

wait_release:
    LOAD R4, [R1 + BUTTONS]
    AND R4, R4, R2
    BEQ R4, R2, wait_release
wait_restart:
    LOAD R4, [R1 + BUTTONS]
    AND R4, R4, R2
    BEQ R4, R0, wait_restart
    JUMP restart
