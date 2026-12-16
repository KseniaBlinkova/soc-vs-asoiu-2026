`timescale 1ns/1ps
`default_nettype none

module program_counter (
    input wire clk,
    input wire reset,
    input wire advance,
    input wire jump,
    input wire [12:0] target,
    output reg [12:0] address
);
    always @(posedge clk) begin
        if (reset)
            address <= 13'h0000;
        else if (advance)
            address <= jump ? target : address + 13'd1;
    end
endmodule

`default_nettype wire
