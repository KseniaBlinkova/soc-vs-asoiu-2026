`timescale 1ns/1ps
`default_nettype none

module soc_top #(
    parameter PROGRAM_FILE = "programs/reverse.bin",
    parameter DATA_FILE = "programs/reverse_ram.bin",
    parameter PIPELINED = 1,
    parameter ROM_LATENCY = 3
) (
    input wire clk,
    input wire reset,
    output wire halted,
    output wire fault,
    input wire [2:0] buttons,
    input wire [15:0] random_seed,
    output wire reaction_led,
    output wire [15:0] reaction_result,
    output wire [63:0] matrix_pixels,
    output wire frame_ready,
    output wire race_over,
    output wire [15:0] race_score
);
    wire instruction_request;
    wire [12:0] instruction_address;
    wire instruction_ready;
    wire instruction_error;
    wire [23:0] instruction_data;
    wire [12:0] execution_address;

    wire rom_request;
    wire [12:0] rom_address;
    wire rom_ready;
    wire rom_error;
    wire [23:0] rom_data;

    wire data_request;
    wire data_write;
    wire [15:0] data_address;
    wire [15:0] data_write_value;
    wire data_ready;
    wire data_error;
    wire [15:0] data_read_value;

    cpu_core #(.PIPELINED(PIPELINED)) cpu (
        .clk(clk), .reset(reset), .halted(halted), .fault(fault), .execution_address(execution_address),
        .instruction_request(instruction_request), .instruction_address(instruction_address),
        .instruction_ready(instruction_ready), .instruction_error(instruction_error),
        .instruction_data(instruction_data),
        .data_request(data_request), .data_write(data_write), .data_address(data_address),
        .data_write_value(data_write_value), .data_ready(data_ready),
        .data_error(data_error), .data_read_value(data_read_value)
    );

    generate
        if (PIPELINED) begin : cached
            instruction_cache cache (
                .clk(clk), .reset(reset), .request(instruction_request), .address(instruction_address),
                .ready(instruction_ready), .error(instruction_error), .data(instruction_data),
                .rom_request(rom_request), .rom_address(rom_address),
                .rom_ready(rom_ready), .rom_error(rom_error), .rom_data(rom_data)
            );
        end else begin : uncached
            assign rom_request = instruction_request;
            assign rom_address = instruction_address;
            assign instruction_ready = rom_ready;
            assign instruction_error = rom_error;
            assign instruction_data = rom_data;
        end
    endgenerate

    memory_top #(
        .PROGRAM_FILE(PROGRAM_FILE), .DATA_FILE(DATA_FILE),
        .ROM_LATENCY(PIPELINED ? ROM_LATENCY : 1)
    ) memory (
        .clk(clk), .reset(reset),
        .instruction_request(rom_request), .instruction_address(rom_address),
        .instruction_ready(rom_ready), .instruction_error(rom_error), .instruction_data(rom_data),
        .data_request(data_request), .data_write(data_write), .data_address(data_address),
        .data_write_value(data_write_value), .data_ready(data_ready),
        .data_error(data_error), .data_read_value(data_read_value),
        .buttons(buttons), .random_seed(random_seed),
        .reaction_led(reaction_led), .reaction_result(reaction_result),
        .matrix_pixels(matrix_pixels), .frame_ready(frame_ready),
        .race_over(race_over), .race_score(race_score)
    );
endmodule

`default_nettype wire
