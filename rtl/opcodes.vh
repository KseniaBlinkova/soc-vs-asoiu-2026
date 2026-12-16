`ifndef SOC_OPCODES_VH
`define SOC_OPCODES_VH

`define OP_NOP   5'h00
`define OP_ADD   5'h01
`define OP_SUB   5'h02
`define OP_AND   5'h03
`define OP_OR    5'h04
`define OP_XOR   5'h05
`define OP_NOT   5'h06
`define OP_SHL   5'h07
`define OP_SHR   5'h08
`define OP_LDI   5'h09
`define OP_LOAD  5'h0A
`define OP_STORE 5'h0B
`define OP_BEQ   5'h0C
`define OP_JUMP  5'h0D
`define OP_LANE_SHIFT 5'h10
`define OP_HALT  5'h1E

`endif
