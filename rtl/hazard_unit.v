`timescale 1ns/1ps
`default_nettype none
`include "opcodes.vh"

// Lab 6 variant: stall on RAW; no forwarding. Only true source registers
// participate, so immediates, ignored fields and writes to R0 do not stall.
module hazard_unit (
    input wire id_valid,
    input wire [23:0] id_instruction,
    input wire ex_write,
    input wire [2:0] ex_rd,
    output wire stall
);
    wire [4:0] op = id_instruction[23:19];
    wire binary_op = (op >= `OP_ADD && op <= `OP_XOR) ||
                     op == `OP_SHL || op == `OP_SHR;
    wire use_b = binary_op || op == `OP_NOT || op == `OP_LANE_SHIFT ||
                 op == `OP_LOAD || op == `OP_STORE || op == `OP_BEQ;
    wire use_a = op == `OP_STORE || op == `OP_BEQ;
    wire [2:0] rs1 = id_instruction[15:13];
    wire [2:0] rs2 = use_a ? id_instruction[18:16] : id_instruction[12:10];
    assign stall = id_valid && ex_write && ex_rd != 3'd0 &&
                   ((use_b && rs1 == ex_rd) || ((binary_op || use_a) && rs2 == ex_rd));
endmodule

`default_nettype wire
