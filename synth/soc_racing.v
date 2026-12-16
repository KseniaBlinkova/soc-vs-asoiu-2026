`timescale 1ns/1ps
`default_nettype none

module soc_racing (
    input wire clk,
    input wire reset,
    input wire [2:0] buttons,
    input wire [15:0] random_seed,
    output wire halted,
    output wire fault,
    output wire reaction_led,
    output wire [15:0] reaction_result,
    output wire [63:0] matrix_pixels,
    output wire frame_ready,
    output wire race_over,
    output wire [15:0] race_score
);
    soc_top #(
        .PROGRAM_FILE("/workspace/build/racing.bin"), .DATA_FILE("")
    ) dut (
        .clk(clk), .reset(reset), .buttons(buttons), .random_seed(random_seed),
        .halted(halted), .fault(fault), .reaction_led(reaction_led),
        .reaction_result(reaction_result), .matrix_pixels(matrix_pixels),
        .frame_ready(frame_ready), .race_over(race_over), .race_score(race_score)
    );
endmodule

`default_nettype wire
