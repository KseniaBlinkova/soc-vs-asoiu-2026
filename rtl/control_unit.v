`timescale 1ns/1ps
`default_nettype none
`include "opcodes.vh"

module control_unit (
    input wire clk,
    input wire reset,
    input wire [4:0] opcode,
    input wire alu_zero,
    input wire instruction_ready,
    input wire instruction_error,
    input wire data_ready,
    input wire data_error,
    output reg instruction_request,
    output reg capture_instruction,
    output reg data_request,
    output reg data_write,
    output reg register_write,
    output reg advance_pc,
    output reg jump_pc,
    output wire halted,
    output wire fault
);
    localparam [2:0] FETCH = 3'd0, WAIT_INSTRUCTION = 3'd1,
                     EXECUTE = 3'd2, WAIT_DATA = 3'd3,
                     HALTED = 3'd4, FAULTED = 3'd5;
    reg [2:0] state, next_state;

    assign halted = (state == HALTED || state == FAULTED);
    assign fault = (state == FAULTED);

    always @(posedge clk) begin
        if (reset)
            state <= FETCH;
        else
            state <= next_state;
    end

    always @* begin
        next_state = state;
        instruction_request = 1'b0;
        capture_instruction = 1'b0;
        data_request = 1'b0;
        data_write = 1'b0;
        register_write = 1'b0;
        advance_pc = 1'b0;
        jump_pc = 1'b0;

        if (!reset) begin
            case (state)
                FETCH: begin
                    instruction_request = 1'b1;
                    next_state = WAIT_INSTRUCTION;
                end
                WAIT_INSTRUCTION: begin
                    if (instruction_ready) begin
                        capture_instruction = !instruction_error;
                        next_state = instruction_error ? FAULTED : EXECUTE;
                    end
                end
                EXECUTE: begin
                    case (opcode)
                        `OP_ADD, `OP_SUB, `OP_AND, `OP_OR, `OP_XOR,
                        `OP_NOT, `OP_SHL, `OP_SHR, `OP_LDI, `OP_LANE_SHIFT: begin
                            register_write = 1'b1;
                            advance_pc = 1'b1;
                            next_state = FETCH;
                        end
                        `OP_LOAD, `OP_STORE: begin
                            data_request = 1'b1;
                            data_write = (opcode == `OP_STORE);
                            next_state = WAIT_DATA;
                        end
                        `OP_NOP, `OP_BEQ, `OP_JUMP: begin
                            advance_pc = 1'b1;
                            jump_pc = (opcode == `OP_JUMP) ||
                                      ((opcode == `OP_BEQ) && alu_zero);
                            next_state = FETCH;
                        end
                        `OP_HALT: next_state = HALTED;
                        default: next_state = FAULTED;
                    endcase
                end
                WAIT_DATA: begin
                    if (data_ready) begin
                        if (data_error) begin
                            next_state = FAULTED;
                        end else begin
                            register_write = (opcode == `OP_LOAD);
                            advance_pc = 1'b1;
                            next_state = FETCH;
                        end
                    end
                end
                HALTED, FAULTED: begin end
                default: next_state = FAULTED;
            endcase
        end
    end
endmodule

`default_nettype wire
