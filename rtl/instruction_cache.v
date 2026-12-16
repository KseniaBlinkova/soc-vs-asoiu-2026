`timescale 1ns/1ps
`default_nettype none

module instruction_cache (
    input wire clk,
    input wire reset,
    input wire request,
    input wire [12:0] address,
    output wire ready,
    output wire error,
    output wire [23:0] data,

    output wire rom_request,
    output wire [12:0] rom_address,
    input wire rom_ready,
    input wire rom_error,
    input wire [23:0] rom_data
);
    // Eight direct-mapped lines, one instruction per line.
    reg [7:0] valid;
    reg [9:0] tags [0:7];
    reg [23:0] words [0:7];
    reg miss_pending;
    reg [12:0] miss_address;

    wire [2:0] index = address[2:0];
    wire hit = valid[index] && (tags[index] == address[12:3]);

    assign rom_request = request && !miss_pending && !hit;
    assign rom_address = address;
    assign ready = miss_pending ? rom_ready : (request && hit);
    assign error = miss_pending && rom_ready && rom_error;
    assign data = miss_pending ? rom_data : words[index];

    always @(posedge clk) begin
        if (reset) begin
            valid <= 8'h00;
            miss_pending <= 1'b0;
            miss_address <= 13'h0000;
        end else if (rom_request) begin
            miss_pending <= 1'b1;
            miss_address <= address;
        end else if (miss_pending && rom_ready) begin
            miss_pending <= 1'b0;
            if (!rom_error) begin
                valid[miss_address[2:0]] <= 1'b1;
                tags[miss_address[2:0]] <= miss_address[12:3];
                words[miss_address[2:0]] <= rom_data;
            end
        end
    end
endmodule

`default_nettype wire
