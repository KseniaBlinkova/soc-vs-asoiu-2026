`timescale 1ns/1ps
`default_nettype none

module mmio_peripherals (
    input wire clk,
    input wire reset,
    input wire request,
    input wire write_enable,
    input wire [7:0] address,
    input wire [15:0] write_value,
    output reg [15:0] read_value,
    output reg error,

    input wire [2:0] buttons,
    input wire [15:0] random_seed,
    output reg reaction_led,
    output reg [15:0] reaction_result,
    output reg [63:0] matrix_pixels,
    output reg frame_ready,
    output reg race_over,
    output reg [15:0] race_score
);
    localparam [7:0] BUTTONS = 8'h00, LED = 8'h01, RESULT = 8'h02, SEED = 8'h03;
    localparam [7:0] FRAME = 8'h18, SCORE = 8'h19;
    wire matrix_row = (address[7:3] == 5'h02);
    wire [5:0] row_start = {address[2:0], 3'b000};
    reg [63:0] next_pixels;
    reg [15:0] next_score;

    always @* begin
        read_value = 16'h0000;
        error = 1'b0;
        case (address)
            BUTTONS: begin
                read_value = {13'b0, buttons};
                error = write_enable;
            end
            LED: read_value = {15'b0, reaction_led};
            RESULT: read_value = reaction_result;
            SEED: begin
                read_value = random_seed;
                error = write_enable;
            end
            FRAME: read_value = {15'b0, race_over};
            SCORE: read_value = next_score;
            default: begin
                if (matrix_row)
                    read_value = {8'h00, next_pixels[row_start +: 8]};
                else
                    error = 1'b1;
            end
        endcase
    end

    always @(posedge clk) begin
        if (reset) begin
            reaction_led <= 1'b0;
            reaction_result <= 16'h0000;
            matrix_pixels <= 64'h0;
            next_pixels <= 64'h0;
            race_score <= 16'h0;
            next_score <= 16'h0;
            race_over <= 1'b0;
            frame_ready <= 1'b0;
        end else begin
            frame_ready <= 1'b0;
            if (request && write_enable) begin
                case (address)
                    LED: reaction_led <= write_value[0];
                    RESULT: reaction_result <= write_value;
                    SCORE: next_score <= write_value;
                    FRAME: begin
                        matrix_pixels <= next_pixels;
                        race_score <= next_score;
                        race_over <= write_value[0];
                        frame_ready <= 1'b1;
                    end
                    default: begin
                        if (matrix_row)
                            next_pixels[row_start +: 8] <= write_value[7:0];
                    end
                endcase
            end
        end
    end
endmodule

`default_nettype wire
