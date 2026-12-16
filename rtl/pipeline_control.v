`timescale 1ns/1ps
`default_nettype none
`include "opcodes.vh"

module pipeline_control (
    input wire clk,
    input wire reset,
    input wire instruction_ready,
    input wire instruction_error,
    input wire [23:0] instruction_data,
    input wire [15:0] decode_left,
    input wire [15:0] decode_right,
    input wire alu_zero,
    input wire data_ready,
    input wire data_error,
    output wire instruction_request,
    output wire [12:0] instruction_address,
    output wire [23:0] decode_instruction,
    output wire [23:0] instruction,
    output wire [4:0] execute_alu_operation,
    output wire [15:0] execute_left,
    output wire [15:0] execute_right,
    output wire [12:0] execution_address,
    output wire data_request,
    output wire data_write,
    output wire register_write,
    output reg halted,
    output reg fault
);
    reg fetch_pending, discard_response;
    reg [12:0] pending_address;
    wire decode_valid, decode_error;
    wire [12:0] decode_address;
    wire execute_valid, execute_error;
    reg data_pending;

    wire [7:0] decode_control, execute_control;
    wire [4:0] decode_alu_operation;
    wire known, register_op, load, store, branch, stop, jump, beq;
    assign {known, register_op, load, store, branch, stop, jump, beq} = execute_control;
    instruction_decoder decoder (
        .instruction(decode_instruction), .control(decode_control),
        .alu_operation(decode_alu_operation)
    );
    wire execute = !reset && !halted && execute_valid;
    wire memory_op = load || store;
    wire memory_done = data_pending && data_ready;
    wire fail = execute && (execute_error || !known || (memory_op && memory_done && data_error));
    wire finish = execute && (fail || stop);
    wire redirect = execute && !fail &&
                    (jump || (beq && alu_zero));
    wire retire = execute && !finish && (!memory_op || memory_done);
    wire execute_available = !execute_valid || retire;
    wire data_hazard_stall;
    wire cache_miss_stall = (fetch_pending || instruction_request) && !instruction_ready;
    wire global_stall = data_hazard_stall || cache_miss_stall;
    wire advance_decode = !reset && !halted && !finish && !redirect &&
                          execute_available && !global_stall;
    wire receive = instruction_ready && (fetch_pending || instruction_request);
    wire accept_response = receive && !discard_response && !halted;
    wire flush_if_id = finish || redirect;
    wire flush_id_ex = finish || redirect || (data_hazard_stall && execute_available);

    hazard_unit hazards (
        .id_valid(decode_valid && !decode_error), .id_instruction(decode_instruction),
        .ex_write(execute && !execute_error && (register_op || load)),
        .ex_rd(instruction[18:16]), .stall(data_hazard_stall)
    );

    // Hold PC and IF/ID during RAW and cache stalls. The miss response is
    // accepted only once; PC advances on acceptance, not on request issue.
    assign instruction_request = !reset && !halted && !finish && !redirect &&
                                 !fetch_pending && !data_hazard_stall &&
                                 (!decode_valid || execute_available);
    assign data_request = execute && !execute_error && memory_op && !data_pending;
    assign data_write = data_request && store;
    assign register_write = retire && (register_op || load);

    program_counter pc (
        .clk(clk), .reset(reset),
        .advance(redirect || (accept_response && !finish)),
        .jump(redirect), .target(instruction[12:0]), .address(instruction_address)
    );

    // IF/ID: instruction and its PC. The register file is read in Decode.
    pipeline_reg #(.WIDTH(38)) if_id (
        .clk(clk), .reset(reset), .flush(flush_if_id),
        .enable(accept_response || advance_decode), .valid_in(accept_response),
        .data_in({instruction_error, fetch_pending ? pending_address : instruction_address,
                  instruction_data}),
        .valid(decode_valid), .data_out({decode_error, decode_address, decode_instruction})
    );

    // ID/EX: decoded control, instruction, PC and BOTH captured operands.
    // A retiring EX instruction is replaced by a bubble during a RAW stall;
    // it must not execute again while IF/ID is held.
    pipeline_reg #(.WIDTH(83)) id_ex (
        .clk(clk), .reset(reset), .flush(flush_id_ex),
        .enable(!halted && execute_available), .valid_in(advance_decode && decode_valid),
        .data_in({decode_error, decode_address, decode_instruction, decode_left, decode_right,
                  decode_control, decode_alu_operation}),
        .valid(execute_valid),
        .data_out({execute_error, execution_address, instruction, execute_left, execute_right,
                   execute_control, execute_alu_operation})
    );

    always @(posedge clk) begin
        if (reset) begin
            halted <= 1'b0;
            fault <= 1'b0;
            fetch_pending <= 1'b0;
            discard_response <= 1'b0;
            pending_address <= 13'h0000;
            data_pending <= 1'b0;
        end else begin
            if (finish) begin
                halted <= 1'b1;
                fault <= fail;
            end
            if (instruction_request && !instruction_ready) begin
                fetch_pending <= 1'b1;
                pending_address <= instruction_address;
            end
            if (receive) begin
                fetch_pending <= 1'b0;
                discard_response <= 1'b0;
            end else if ((finish || redirect) && fetch_pending) begin
                // Complete and discard a wrong-path refill before reusing fetch.
                discard_response <= 1'b1;
            end
            if (data_request)
                data_pending <= 1'b1;
            else if (memory_done)
                data_pending <= 1'b0;
        end
    end
endmodule

`default_nettype wire
