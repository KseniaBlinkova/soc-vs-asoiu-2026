`timescale 1ns/1ps
`default_nettype none

module reverse_tb #(
    parameter PROGRAM_FILE = "programs/reverse.bin",
    parameter WAVE_FILE = "build/reverse.vcd",
    parameter PIPELINED = 0
);
    localparam integer ARRAY_START = 16;
    localparam integer ARRAY_LENGTH = 16;
    localparam integer ARRAY_END = ARRAY_START + ARRAY_LENGTH - 1;
    localparam integer MAX_CYCLES = 512;

    reg clk = 1'b0;
    reg reset = 1'b1;
    wire halted;
    wire fault;
    reg [15:0] original [0:ARRAY_LENGTH-1];
    integer index;
    integer cycles = 0;
    integer reads = 0;
    integer writes = 0;

    soc_top #(.PROGRAM_FILE(PROGRAM_FILE), .PIPELINED(PIPELINED)) dut (
        .clk(clk), .reset(reset), .halted(halted), .fault(fault),
        .buttons(3'b000), .random_seed(16'h0001),
        .reaction_led(), .reaction_result(),
        .matrix_pixels(), .frame_ready(), .race_over(), .race_score()
    );

    always #5 clk = ~clk;

    always @(posedge clk) begin
        if (!reset) begin
            cycles <= cycles + 1;
            if (dut.data_request) begin
                if ((dut.data_address >= ARRAY_START &&
                     dut.data_address <= ARRAY_END) !== 1'b1)
                    $fatal(1, "Access outside array at 0x%04h", dut.data_address);
                if (dut.data_write)
                    writes <= writes + 1;
                else
                    reads <= reads + 1;
            end
        end
    end

    initial begin
        $dumpfile(WAVE_FILE);
        $dumpvars(0, reverse_tb);

        // Читаем исходные значения после инициализации памяти, пока ядро в сбросе.
        repeat (2) @(negedge clk);
        if (dut.memory.ram[ARRAY_START-1] !== 16'hAA55 ||
            dut.memory.ram[ARRAY_END+1] !== 16'h55AA)
            $fatal(1, "RAM fixture was not loaded");
        for (index = 0; index < ARRAY_LENGTH; index = index + 1)
            original[index] = dut.memory.ram[ARRAY_START + index];

        reset = 1'b0;
        while (halted !== 1'b1 && cycles < MAX_CYCLES)
            @(negedge clk);
        if (halted !== 1'b1)
            $fatal(1, "Program did not halt within %0d cycles", MAX_CYCLES);
        if (fault !== 1'b0)
            $fatal(1, "CPU fault at PC=0x%04h", dut.execution_address);

        for (index = 0; index < ARRAY_LENGTH; index = index + 1) begin
            if (dut.memory.ram[ARRAY_START + index] !== original[ARRAY_LENGTH - 1 - index])
                $fatal(1, "RAM[0x%04h] = 0x%04h, expected 0x%04h",
                       ARRAY_START + index, dut.memory.ram[ARRAY_START + index],
                       original[ARRAY_LENGTH - 1 - index]);
        end
        if (dut.memory.ram[ARRAY_START-1] !== 16'hAA55 ||
            dut.memory.ram[ARRAY_END+1] !== 16'h55AA)
            $fatal(1, "Guard words changed");
        if (reads != ARRAY_LENGTH || writes != ARRAY_LENGTH)
            $fatal(1, "Expected 16 reads and 16 writes, got %0d/%0d", reads, writes);

        $display("PASS: reversed 16 words in RAM, %0d reads, %0d writes, %0d cycles",
                 reads, writes, cycles);
        $finish;
    end
endmodule

`default_nettype wire
