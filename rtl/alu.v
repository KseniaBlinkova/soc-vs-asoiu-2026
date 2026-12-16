`timescale 1ns/1ps
`default_nettype none
`include "opcodes.vh"

module alu (
    input wire [4:0] operation,
    input wire [15:0] left,
    input wire [15:0] right,
    output reg [15:0] result,
    output wire zero
);
    always @* begin
        case (operation)
            `OP_ADD: result = left + right;
            `OP_SUB: result = left - right;
            `OP_AND: result = left & right;
            `OP_OR:  result = left | right;
            `OP_XOR: result = left ^ right;
            `OP_NOT: result = ~left;
            `OP_SHL: result = left << right[3:0];
            `OP_SHR: result = left >> right[3:0];
            `OP_LANE_SHIFT: result = {8'h00, left[6:0], left[7]};
            default: result = 16'h0000;
        endcase
    end

    assign zero = (result == 16'h0000);
endmodule

`default_nettype wire
