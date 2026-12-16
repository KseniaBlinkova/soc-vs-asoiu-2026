`timescale 1ns/1ps
`default_nettype none

// Synchronous IF/ID or ID/EX barrier. valid=0 is a bubble: stale payload
// cannot cause register writes, memory requests or control-flow changes.
module pipeline_reg #(parameter WIDTH = 38) (
    input wire clk,
    input wire reset,
    input wire flush,
    input wire enable,
    input wire valid_in,
    input wire [WIDTH-1:0] data_in,
    output reg valid,
    output reg [WIDTH-1:0] data_out
);
    always @(posedge clk) begin
        if (reset) begin
            valid <= 1'b0;
            data_out <= {WIDTH{1'b0}};
        end else if (flush) begin
            valid <= 1'b0;
        end else if (enable) begin
            valid <= valid_in;
            if (valid_in)
                data_out <= data_in;
        end
    end
endmodule

`default_nettype wire
