`timescale 1ns/1ps
`default_nettype none

module register_file (
    input wire clk,
    input wire reset,
    input wire [2:0] read_left,
    input wire [2:0] read_right,
    output wire [15:0] left,
    output wire [15:0] right,
    input wire write_enable,
    input wire [2:0] write_address,
    input wire [15:0] write_data
);
    reg [15:0] registers [1:7];
    integer index;

    assign left = (read_left == 3'd0) ? 16'h0000 : registers[read_left];
    assign right = (read_right == 3'd0) ? 16'h0000 : registers[read_right];

    always @(posedge clk) begin
        if (reset) begin
            for (index = 1; index <= 7; index = index + 1)
                registers[index] <= 16'h0000;
        end else if (write_enable && write_address != 3'd0) begin
            registers[write_address] <= write_data;
        end
    end
endmodule

`default_nettype wire
