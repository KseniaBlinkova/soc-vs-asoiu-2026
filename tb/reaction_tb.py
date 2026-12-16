import cocotb
from cocotb.triggers import Timer


BUTTONS = 0xF000
LED = 0xF001
RESULT = 0xF002
SEED = 0xF003
REACTION = 0b001
LEFT = 0b010
RIGHT = 0b100
LIMIT = 2048


async def tick(dut):
    """Sample the bus just before the rising edge that accepts a request."""
    dut.clk.value = 0
    await Timer(5, unit="ns")
    access = None
    if int(dut.reset.value) == 0 and int(dut.data_request.value):
        address = int(dut.data_address.value)
        assert address in (BUTTONS, LED, RESULT, SEED), f"unexpected access to {address:#06x}"
        write = int(dut.data_write.value)
        access = address, int(dut.data_write_value.value) if write else None
    dut.clk.value = 1
    await Timer(5, unit="ns")
    assert int(dut.fault.value) == 0, f"fault at PC={int(dut.execution_address.value):#x}"
    assert int(dut.halted.value) == 0, "reaction firmware stopped"
    return access


async def reset(dut, *, seed, buttons):
    dut.reset.value = 1
    dut.random_seed.value = seed
    dut.buttons.value = buttons
    await tick(dut)
    assert int(dut.reaction_led.value) == 0
    assert int(dut.reaction_result.value) == 0
    dut.reset.value = 0


async def wait_for_cue(dut, expected_reads):
    reads = 0
    for _ in range(LIMIT):
        access = await tick(dut)
        if access == (BUTTONS, None):
            reads += 1
        if int(dut.reaction_led.value):
            assert access == (LED, 1)
            assert reads == expected_reads, f"expected {expected_reads} polls, got {reads}"
            return
    raise AssertionError("LED did not turn on")


async def wait_for_button_reads(dut, count):
    for _ in range(LIMIT):
        if count == 0:
            return
        if await tick(dut) == (BUTTONS, None):
            count -= 1
    raise AssertionError("firmware did not poll the button")


async def finish_round(dut, *, score, other_buttons=0):
    await wait_for_button_reads(dut, score)
    dut.buttons.value = REACTION | other_buttons
    observed_score = None
    for _ in range(LIMIT):
        access = await tick(dut)
        if access is not None and access[0] == RESULT:
            observed_score = access[1]
        if int(dut.reaction_led.value) == 0:
            assert access == (LED, 0)
            assert observed_score == score, f"expected score {score}, got {observed_score}"
            assert int(dut.reaction_result.value) == score
            return
    raise AssertionError("firmware did not publish the result")


async def expect_no_cue(dut, *, score, cycles):
    for _ in range(cycles):
        access = await tick(dut)
        assert access is None or access[0] != RESULT, "unexpected result write"
        assert int(dut.reaction_led.value) == 0, "unexpected cue while the button is held"
        assert int(dut.reaction_result.value) == score


@cocotb.test()
async def measures_two_rounds_and_ignores_racing_buttons(dut):
    await reset(dut, seed=0x003A, buttons=LEFT | RIGHT)
    # One release poll, followed by 32 + 0x1D delay polls.
    await wait_for_cue(dut, 62)
    await finish_round(dut, score=5, other_buttons=LEFT | RIGHT)
    await expect_no_cue(dut, score=5, cycles=LIMIT)

    dut.buttons.value = 0
    # The next LFSR state is 0xB40E, so the delay is 32 + 0x0E polls.
    await wait_for_cue(dut, 47)
    await finish_round(dut, score=0)


@cocotb.test()
async def rejects_early_press_and_rearms_after_release(dut):
    await reset(dut, seed=0, buttons=REACTION)
    await expect_no_cue(dut, score=0, cycles=LIMIT)

    dut.buttons.value = 0
    await wait_for_button_reads(dut, 9)  # Release poll and eight delay polls.
    dut.buttons.value = REACTION
    await expect_no_cue(dut, score=0, cycles=LIMIT)

    dut.buttons.value = 0
    # The zero seed falls back to 1. After the false start the state is 0x5A00.
    await wait_for_cue(dut, 33)
    await finish_round(dut, score=11)
