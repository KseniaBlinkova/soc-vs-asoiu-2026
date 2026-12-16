`timescale 1ns/1ps
`default_nettype none

// Lab 7 variant: 16 direct-mapped lines, two 24-bit words per line.
// A miss fetches the entire aligned block; the line becomes valid only
// after both reads succeed. An error never leaves a partially valid line.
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
    reg [15:0] valid;
    reg [7:0] tags [0:15];
    reg [23:0] words [0:31];
    reg miss_pending, word_pending, refill_word;
    reg [12:0] miss_address;
    wire [3:0] index = address[4:1];
    wire hit = valid[index] && tags[index] == address[12:5];
    wire complete = miss_pending && rom_ready && (rom_error || refill_word);

    assign rom_request = !reset && ((!miss_pending && request && !hit) ||
                                   (miss_pending && !word_pending));
    assign rom_address = miss_pending ? {miss_address[12:1], refill_word} :
                                       {address[12:1], 1'b0};
    assign ready = miss_pending ? complete : request && hit;
    assign error = miss_pending && rom_ready && rom_error;
    assign data = miss_pending ? (miss_address[0] ? rom_data : words[{miss_address[4:1], 1'b0}]) :
                                words[address[4:0]];

    always @(posedge clk) begin
        if (reset) begin
            valid <= 16'h0000;
            miss_pending <= 1'b0;
            word_pending <= 1'b0;
            refill_word <= 1'b0;
            miss_address <= 13'h0000;
        end else if (!miss_pending) begin
            if (rom_request) begin
                miss_pending <= 1'b1;
                word_pending <= 1'b1;
                refill_word <= 1'b0;
                miss_address <= address;
                valid[index] <= 1'b0;
            end
        end else if (rom_ready) begin
            word_pending <= 1'b0;
            if (rom_error) begin
                miss_pending <= 1'b0;
            end else begin
                words[{miss_address[4:1], refill_word}] <= rom_data;
                if (refill_word) begin
                    valid[miss_address[4:1]] <= 1'b1;
                    tags[miss_address[4:1]] <= miss_address[12:5];
                    miss_pending <= 1'b0;
                end else begin
                    refill_word <= 1'b1;
                end
            end
        end else if (rom_request) begin
            word_pending <= 1'b1;
        end
    end
endmodule

`default_nettype wire
