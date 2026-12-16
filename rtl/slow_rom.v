`timescale 1ns/1ps
`default_nettype none

// Request/response controller for the instruction ROM in memory_top.
// LATENCY=3: request at edge N, synchronous ROM data and ready at N+2.
// A new request is accepted only when no older read is outstanding.
module slow_rom #(parameter LATENCY = 3) (
    input wire clk,
    input wire reset,
    input wire request,
    input wire [12:0] address,
    output wire read_enable,
    output wire [12:0] read_address,
    output reg ready
);
    reg busy;
    reg [12:0] saved_address;
    reg [31:0] remaining;
    assign read_enable = !reset && ((LATENCY == 1 && request && !busy) ||
                                   (busy && remaining == 1));
    assign read_address = busy ? saved_address : address;
    always @(posedge clk) begin
        if (reset) begin
            busy <= 1'b0;
            saved_address <= 13'h0000;
            remaining <= 0;
            ready <= 1'b0;
        end else begin
            ready <= read_enable;
            if (!busy && request && LATENCY > 1) begin
                busy <= 1'b1;
                saved_address <= address;
                remaining <= LATENCY - 1;
            end else if (busy) begin
                if (remaining == 1)
                    busy <= 1'b0;
                else
                    remaining <= remaining - 1;
            end
        end
    end
endmodule

`default_nettype wire
