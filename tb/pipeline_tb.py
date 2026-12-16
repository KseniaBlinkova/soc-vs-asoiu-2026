import cocotb
from cocotb.triggers import Timer


async def clock(dut):
    dut.clk.value = 0
    await Timer(5, unit="ns")
    dut.clk.value = 1
    await Timer(5, unit="ns")


async def boot(dut, buttons):
    dut.buttons.value = buttons
    dut.random_seed.value = 1
    dut.reset.value = 1
    await clock(dut)
    dut.reset.value = 0


async def run_until_stop(dut):
    hits = set()
    misses = set()
    for _ in range(1000):
        dut.clk.value = 0
        await Timer(5, unit="ns")
        if int(dut.instruction_request.value):
            addresses = misses if int(dut.rom_request.value) else hits
            addresses.add(int(dut.instruction_address.value))
        dut.clk.value = 1
        await Timer(5, unit="ns")
        assert int(dut.reaction_led.value) == 0, "wrong-path store reached MMIO"
        if int(dut.halted.value):
            return hits, misses
    raise AssertionError("firmware did not stop")


@cocotb.test()
async def cache_hits_flush_and_precise_fault(dut):
    await boot(dut, buttons=0)
    hits, misses = await run_until_stop(dut)
    assert {6, 7, 8} <= hits, "loop did not hit in the instruction cache"
    assert {0, 6, 8} <= misses, "cold fetches did not go to ROM"
    assert int(dut.reaction_result.value) == 1
    assert int(dut.fault.value) == 0
    assert int(dut.execution_address.value) == 11
    for _ in range(8):
        await clock(dut)
        assert int(dut.reaction_led.value) == 0

    await boot(dut, buttons=1)
    _, misses = await run_until_stop(dut)
    assert {0, 0x0400} <= misses
    assert int(dut.fault.value) == 1
    assert int(dut.execution_address.value) == 0x0400
    assert int(dut.reaction_result.value) == 0


@cocotb.test()
async def decode_operands_raw_bubbles_and_three_cycle_rom(dut):
    """Observe stage registers and stall/flush timing, not just final results."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from assembler import assemble

    words = assemble('''
        LDI R1, 16
        LDI R2, 0x1234
        STORE R2, [R1]
        LOAD R3, [R1]
        ADD R4, R3, R3
        SUB R5, R4, R2
        STORE R5, [R1 + 1]
        LDI R6, 1
        LDI R7, 6
    loop:
        SUB R7, R7, R6
        BEQ R7, R0, done
        JUMP loop
        STORE R6, [R1 + 2]
    done:
        LDI R0, 0xFFFF
        ADD R2, R0, R6
        LANE_SHIFT R3, R2
        STORE R3, [R1 + 3]
        HALT
        STORE R6, [R1 + 2]
    ''')
    dut.reset.value = 1
    dut.buttons.value = 0
    dut.random_seed.value = 1
    await clock(dut)
    for index, word in enumerate(words):
        dut.memory.rom[index].value = word
    dut.memory.ram[18].value = 0
    dut.reset.value = 0
    control = dut.cpu.pipeline.control
    events = set()
    outstanding = None
    for cycle in range(1000):
        dut.clk.value = 0
        await Timer(5, unit="ns")
        pc = int(dut.instruction_address.value)
        decoded = int(control.decode_instruction.value)
        decoded_valid = int(control.decode_valid.value)
        raw = int(control.data_hazard_stall.value)
        cache_wait = int(control.cache_miss_stall.value)
        flushing = int(control.flush_if_id.value)
        advance = int(control.advance_decode.value) and decoded_valid
        left = int(dut.cpu.register_left.value)
        right = int(dut.cpu.register_right.value)
        bubble = raw and int(control.execute_available.value)
        if raw:
            events.add("RAW")
        if cache_wait:
            events.add("cache stall")
        if flushing:
            events.add("flush")
        if int(dut.instruction_request.value) and decoded_valid and int(control.execute_valid.value):
            events.add("three stages")
        if int(dut.rom_ready.value):
            assert outstanding is not None
            assert cycle - outstanding == 3, "ROM miss latency differs from Lab 7 variant"
            outstanding = None
        if int(dut.rom_request.value):
            assert outstanding is None
            outstanding = cycle
        dut.clk.value = 1
        await Timer(5, unit="ns")
        if (raw or cache_wait) and not flushing:
            assert int(dut.instruction_address.value) == pc, "PC moved during global stall"
            assert int(control.decode_instruction.value) == decoded, "IF/ID changed during stall"
            assert int(control.decode_valid.value) == decoded_valid
        if bubble and not flushing:
            assert not int(control.execute_valid.value), "RAW did not inject ID/EX bubble"
        if advance:
            assert int(control.execute_left.value) == left
            assert int(control.execute_right.value) == right
        if int(dut.halted.value):
            break
    else:
        raise AssertionError("hazard test did not halt")
    assert events == {"RAW", "cache stall", "flush", "three stages"}, events
    assert int(dut.fault.value) == 0
    assert int(dut.memory.ram[16].value) == 0x1234
    assert int(dut.memory.ram[17].value) == 0x1234
    assert int(dut.memory.ram[18].value) == 0, "wrong-path store executed"
    assert int(dut.memory.ram[19].value) == 2
    assert int(dut.cpu.rf.registers[2].value) == 1, "R0 was not constant zero"
