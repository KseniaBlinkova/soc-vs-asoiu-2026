`timescale 1ns/1ps
`default_nettype none

module memory_top #(
    parameter PROGRAM_FILE = "programs/reverse.bin",
    parameter DATA_FILE = "programs/reverse_ram.bin",
    parameter ROM_LATENCY = 3
) (
    input wire clk,
    input wire reset,

    input wire instruction_request,
    input wire [12:0] instruction_address,
    output wire instruction_ready,
    output reg instruction_error,
    output reg [23:0] instruction_data,

    input wire data_request,
    input wire data_write,
    input wire [15:0] data_address,
    input wire [15:0] data_write_value,
    output reg data_ready,
    output reg data_error,
    output wire [15:0] data_read_value,

    input wire [2:0] buttons,
    input wire [15:0] random_seed,
    output wire reaction_led,
    output wire [15:0] reaction_result,
    output wire [63:0] matrix_pixels,
    output wire frame_ready,
    output wire race_over,
    output wire [15:0] race_score
);
    reg [23:0] rom [0:1023];
    reg [15:0] ram [0:1023];
    integer index;

    wire rom_read_enable;
    wire [12:0] rom_read_address;
    wire rom_selected = (rom_read_address[12:10] == 3'b000);
    slow_rom #(.LATENCY(ROM_LATENCY)) instruction_rom (
        .clk(clk), .reset(reset), .request(instruction_request), .address(instruction_address),
        .read_enable(rom_read_enable), .read_address(rom_read_address), .ready(instruction_ready)
    );
    wire ram_selected = (data_address[15:10] == 6'b000000);
    wire mmio_selected = (data_address[15:8] == 8'hF0);
    wire [15:0] mmio_read_value;
    wire mmio_error;
    reg [15:0] ram_read_value;
    reg [15:0] peripheral_read_value;
    reg read_from_ram;

    assign data_read_value = read_from_ram ? ram_read_value : peripheral_read_value;

    mmio_peripherals peripherals (
        .clk(clk), .reset(reset), .request(data_request && mmio_selected),
        .write_enable(data_write), .address(data_address[7:0]),
        .write_value(data_write_value), .read_value(mmio_read_value), .error(mmio_error),
        .buttons(buttons), .random_seed(random_seed),
        .reaction_led(reaction_led), .reaction_result(reaction_result),
        .matrix_pixels(matrix_pixels), .frame_ready(frame_ready),
        .race_over(race_over), .race_score(race_score)
    );

    initial begin
        for (index = 0; index < 1024; index = index + 1) begin
            rom[index] = 24'hF80000; // Undefined opcode for unprogrammed ROM.
            ram[index] = 16'h0000;
        end
        if (PROGRAM_FILE != "")
            $readmemb(PROGRAM_FILE, rom);
        if (DATA_FILE != "")
            $readmemb(DATA_FILE, ram);
    end

    // Keep the RAM's synchronous read port separate from the MMIO mux
    // so synthesis can map the array to FPGA block RAM.
    always @(posedge clk) begin
        if (!reset && data_request && ram_selected) begin
            if (data_write)
                ram[data_address[9:0]] <= data_write_value;
            else
                ram_read_value <= ram[data_address[9:0]];
        end
    end

    always @(posedge clk) begin
        if (reset) begin
            instruction_error <= 1'b0;
            instruction_data <= 24'h000000;
            data_ready <= 1'b0;
            data_error <= 1'b0;
            peripheral_read_value <= 16'h0000;
            read_from_ram <= 1'b0;
        end else begin
            instruction_error <= rom_read_enable && !rom_selected;
            if (rom_read_enable && rom_selected)
                instruction_data <= rom[rom_read_address[9:0]];

            data_ready <= data_request;
            data_error <= data_request && !ram_selected &&
                          (!mmio_selected || mmio_error);
            if (data_request && !data_write) begin
                read_from_ram <= ram_selected;
                if (mmio_selected)
                    peripheral_read_value <= mmio_read_value;
            end
        end
    end
endmodule

`default_nettype wire
