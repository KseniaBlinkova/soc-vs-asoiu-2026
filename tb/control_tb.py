"""Check the multicycle FSM and architectural side effects cycle by cycle."""
import sys
from pathlib import Path

import cocotb
from cocotb.triggers import Timer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from assembler import assemble


async def clock(dut):
    dut.clk.value = 0
    await Timer(5, unit="ns")
    dut.clk.value = 1
    await Timer(5, unit="ns")


async def boot(dut, source):
    dut.reset.value = 1
    dut.buttons.value = 0
    dut.random_seed.value = 1
    await clock(dut)
    for index, word in enumerate(assemble(source)):
        dut.memory.rom[index].value = word
    for address in range(16, 20):
        dut.memory.ram[address].value = 0
    dut.reset.value = 0


@cocotb.test()
async def sequential_execution_memory_and_branches(dut):
    await boot(dut, '''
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
    states = set()
    writes = 0
    for _ in range(1000):
        dut.clk.value = 0
        await Timer(5, unit="ns")
        state = int(dut.cpu.control.state.value)
        states.add(state)
        pc = int(dut.execution_address.value)
        ir = int(dut.cpu.instruction.value)
        advance = bool(dut.cpu.advance_pc.value)
        capture = bool(dut.cpu.capture_instruction.value)
        assert bool(dut.instruction_request.value) == (state == 0)
        assert not capture or (state == 1 and bool(dut.instruction_ready.value))
        assert not dut.data_request.value or state == 2
        assert not dut.cpu.register_write.value or state in (2, 3)
        if dut.data_write.value:
            writes += 1
        dut.clk.value = 1
        await Timer(5, unit="ns")
        if not advance:
            assert int(dut.execution_address.value) == pc, "PC changed before instruction completion"
        if not capture:
            assert int(dut.cpu.instruction.value) == ir, "IR changed outside WAIT_INSTRUCTION"
        if dut.halted.value:
            break
    else:
        raise AssertionError("program did not halt")
    assert states == {0, 1, 2, 3}
    assert not dut.fault.value
    assert writes == 3
    assert [int(dut.memory.ram[i].value) for i in range(16, 20)] == [0x1234, 0x1234, 0, 2]
    assert int(dut.cpu.rf.registers[2].value) == 1
    for _ in range(8):
        await clock(dut)
        assert not dut.instruction_request.value
        assert not dut.data_request.value
        assert not dut.cpu.register_write.value


@cocotb.test()
async def precise_fault_and_synchronous_reset(dut):
    await boot(dut, 'JUMP 1024\nSTORE R1, [R0]\nHALT')
    for _ in range(30):
        await clock(dut)
        if dut.halted.value:
            break
    assert dut.fault.value
    assert int(dut.execution_address.value) == 1024
    await boot(dut, 'LDI R1, 42\nHALT')
    assert not dut.halted.value
    assert not dut.fault.value
    for _ in range(20):
        await clock(dut)
        if dut.halted.value:
            break
    assert dut.halted.value and not dut.fault.value
    assert int(dut.cpu.rf.registers[1].value) == 42
