`timescale 1ns/1ps
`default_nettype none
`include "opcodes.vh"

// Combinational Decode-stage control; all outputs are captured in ID/EX.
module instruction_decoder (
    input wire [23:0] instruction,
    output wire [7:0] control,
    output wire [4:0] alu_operation
);
    wire [4:0] opcode = instruction[23:19];
    wire register_op = (opcode >= `OP_ADD && opcode <= `OP_LDI) ||
                       opcode == `OP_LANE_SHIFT;
    wire load = opcode == `OP_LOAD;
    wire store = opcode == `OP_STORE;
    wire jump = opcode == `OP_JUMP;
    wire beq = opcode == `OP_BEQ;
    wire branch = jump || beq;
    wire stop = opcode == `OP_HALT;
    wire known = register_op || load || store || branch || stop || opcode == `OP_NOP;
    assign control = {known, register_op, load, store, branch, stop, jump, beq};
    assign alu_operation = (load || store) ? `OP_ADD : (beq ? `OP_SUB : opcode);
endmodule

`default_nettype wire
