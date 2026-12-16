`timescale 1ns/1ps
`default_nettype none
`include "opcodes.vh"

module cpu_core #(
    parameter PIPELINED = 1
) (
    input wire clk,
    input wire reset,
    output wire halted,
    output wire fault,
    output wire [12:0] execution_address,

    output wire instruction_request,
    output wire [12:0] instruction_address,
    input wire instruction_ready,
    input wire instruction_error,
    input wire [23:0] instruction_data,

    output wire data_request,
    output wire data_write,
    output wire [15:0] data_address,
    output wire [15:0] data_write_value,
    input wire data_ready,
    input wire data_error,
    input wire [15:0] data_read_value
);
    wire [23:0] instruction;
    wire [4:0] opcode = instruction[23:19];
    wire [2:0] reg_a = instruction[18:16];
    wire [2:0] reg_b = instruction[15:13];
    wire [2:0] reg_c = instruction[12:10];
    wire [15:0] offset = {{3{instruction[12]}}, instruction[12:0]};

    wire register_write;
    wire [15:0] operand_b;
    wire [15:0] operand_a_or_c;
    wire [15:0] alu_result;
    wire alu_zero;

    wire is_memory = (opcode == `OP_LOAD || opcode == `OP_STORE);
    wire reads_a = (opcode == `OP_BEQ || opcode == `OP_STORE);
    wire [4:0] alu_operation = is_memory ? `OP_ADD :
                               (opcode == `OP_BEQ ? `OP_SUB : opcode);

    assign data_address = alu_result;
    assign data_write_value = operand_a_or_c;

    generate
        if (PIPELINED) begin : pipeline
            pipeline_control control (
                .clk(clk), .reset(reset), .alu_zero(alu_zero),
                .instruction_ready(instruction_ready), .instruction_error(instruction_error),
                .instruction_data(instruction_data), .instruction_request(instruction_request),
                .instruction_address(instruction_address), .instruction(instruction),
                .execution_address(execution_address),
                .data_ready(data_ready), .data_error(data_error),
                .data_request(data_request), .data_write(data_write), .register_write(register_write),
                .halted(halted), .fault(fault)
            );
        end else begin : multicycle
            reg [23:0] instruction_register;
            wire capture_instruction;
            wire advance_pc;
            wire jump_pc;

            assign instruction = instruction_register;
            assign execution_address = instruction_address;

            always @(posedge clk) begin
                if (reset)
                    instruction_register <= 24'h000000;
                else if (capture_instruction)
                    instruction_register <= instruction_data;
            end

            program_counter pc (
                .clk(clk), .reset(reset), .advance(advance_pc), .jump(jump_pc),
                .target(instruction[12:0]), .address(instruction_address)
            );

            control_unit control (
                .clk(clk), .reset(reset), .opcode(opcode), .alu_zero(alu_zero),
                .instruction_ready(instruction_ready), .instruction_error(instruction_error),
                .data_ready(data_ready), .data_error(data_error),
                .instruction_request(instruction_request), .capture_instruction(capture_instruction),
                .data_request(data_request), .data_write(data_write),
                .register_write(register_write), .advance_pc(advance_pc), .jump_pc(jump_pc),
                .halted(halted), .fault(fault)
            );
        end
    endgenerate

    register_file rf (
        .clk(clk), .reset(reset),
        .read_left(reg_b), .read_right(reads_a ? reg_a : reg_c),
        .left(operand_b), .right(operand_a_or_c),
        .write_enable(register_write), .write_address(reg_a),
        .write_data(opcode == `OP_LOAD ? data_read_value :
                    (opcode == `OP_LDI ? instruction[15:0] : alu_result))
    );

    // BEQ uses the zero output of Rb - Ra. Loads and stores reuse the adder.
    alu datapath (
        .operation(alu_operation), .left(operand_b),
        .right(is_memory ? offset : operand_a_or_c),
        .result(alu_result), .zero(alu_zero)
    );
endmodule

`default_nettype wire
