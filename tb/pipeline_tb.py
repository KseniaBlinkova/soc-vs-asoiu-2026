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
    for _ in range(200):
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
    assert {0, 6, 7, 8} <= misses, "cold fetches did not go to ROM"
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
