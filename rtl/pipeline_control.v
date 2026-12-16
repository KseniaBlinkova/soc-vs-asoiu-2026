`timescale 1ns/1ps
`default_nettype none
`include "opcodes.vh"

module pipeline_control (
    input wire clk,
    input wire reset,
    input wire instruction_ready,
    input wire instruction_error,
    input wire [23:0] instruction_data,
    input wire alu_zero,
    input wire data_ready,
    input wire data_error,
    output wire instruction_request,
    output wire [12:0] instruction_address,
    output reg [23:0] instruction,
    output reg [12:0] execution_address,
    output wire data_request,
    output wire data_write,
    output wire register_write,
    output reg halted,
    output reg fault
);
    reg fetch_pending, discard_response;
    reg [12:0] pending_address;
    reg decode_valid, decode_error;
    reg [12:0] decode_address;
    reg [23:0] decode_instruction;
    reg execute_valid, execute_error;
    reg data_pending;

    wire [4:0] opcode = instruction[23:19];
    wire register_op = (opcode >= `OP_ADD && opcode <= `OP_LDI) ||
                       (opcode == `OP_LANE_SHIFT);
    wire load = (opcode == `OP_LOAD);
    wire store = (opcode == `OP_STORE);
    wire branch = (opcode == `OP_BEQ || opcode == `OP_JUMP);
    wire stop = (opcode == `OP_HALT);
    wire known = register_op || load || store || branch || stop || (opcode == `OP_NOP);
    wire execute = !reset && !halted && execute_valid;
    wire memory_op = load || store;
    wire memory_done = data_pending && data_ready;
    wire fail = execute && (execute_error || !known || (memory_op && memory_done && data_error));
    wire finish = execute && (fail || stop);
    wire redirect = execute && !fail &&
                    (opcode == `OP_JUMP || (opcode == `OP_BEQ && alu_zero));
    wire retire = execute && !finish && (!memory_op || memory_done);
    wire advance_decode = !halted && !finish && !redirect && (!execute_valid || retire);
    wire receive = instruction_ready && (fetch_pending || instruction_request);

    // An outstanding miss owns the available decode slot. A taken branch
    // drains that response and drops it before fetching its target.
    assign instruction_request = !reset && !halted && !finish && !redirect &&
                                 !fetch_pending && (!decode_valid || advance_decode);
    assign data_request = execute && !execute_error && memory_op && !data_pending;
    assign data_write = data_request && store;
    assign register_write = retire && (register_op || load);

    program_counter pc (
        .clk(clk), .reset(reset), .advance(redirect || instruction_request),
        .jump(redirect), .target(instruction[12:0]), .address(instruction_address)
    );

    always @(posedge clk) begin
        if (reset) begin
            halted <= 1'b0;
            fault <= 1'b0;
            fetch_pending <= 1'b0;
            discard_response <= 1'b0;
            pending_address <= 13'h0000;
            decode_valid <= 1'b0;
            decode_error <= 1'b0;
            decode_address <= 13'h0000;
            decode_instruction <= 24'h000000;
            execute_valid <= 1'b0;
            execute_error <= 1'b0;
            execution_address <= 13'h0000;
            instruction <= 24'h000000;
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
                discard_response <= 1'b1;
            end

            if (finish || redirect) begin
                decode_valid <= 1'b0;
                execute_valid <= 1'b0;
            end else begin
                if (advance_decode) begin
                    execute_valid <= decode_valid;
                    if (decode_valid) begin
                        instruction <= decode_instruction;
                        execution_address <= decode_address;
                        execute_error <= decode_error;
                    end
                    decode_valid <= 1'b0;
                end
                if (receive && !discard_response) begin
                    decode_valid <= 1'b1;
                    decode_instruction <= instruction_data;
                    decode_address <= fetch_pending ? pending_address : instruction_address;
                    decode_error <= instruction_error;
                end
            end

            // Keep execute occupied while a LOAD/STORE is in flight.
            // The next instruction reads registers after the older writeback.
            if (data_request)
                data_pending <= 1'b1;
            else if (memory_done)
                data_pending <= 1'b0;
        end
    end
endmodule

`default_nettype wire
