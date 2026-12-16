import cocotb
from cocotb.triggers import Timer


RESTART = 1
LEFT = 2
RIGHT = 4
EDGES = 0x81
LANES = 0x2A


async def tick(dut):
    dut.clk.value = 0
    await Timer(5, unit="ns")
    dut.clk.value = 1
    await Timer(5, unit="ns")
    assert not int(dut.fault.value), "racing firmware raised a fault"
    assert not int(dut.halted.value), "racing firmware stopped"


async def next_frame(dut, *, buttons=0):
    dut.buttons.value = buttons
    previous = int(dut.matrix_pixels.value)
    for _ in range(2500):
        await tick(dut)
        pixels = int(dut.matrix_pixels.value)
        if int(dut.frame_ready.value):
            rows = [(pixels >> (row * 8)) & 0xFF for row in range(8)]
            return rows, int(dut.race_score.value), bool(dut.race_over.value)
        assert pixels == previous, "display changed before frame commit"
    raise AssertionError("firmware did not publish a frame")


@cocotb.test()
async def plays_passes_obstacle_crashes_and_restarts(dut):
    dut.reset.value = 1
    dut.buttons.value = 0
    dut.random_seed.value = 4
    await tick(dut)
    dut.reset.value = 0

    rows, score, over = await next_frame(dut)
    assert rows == [0, 0, EDGES, EDGES, 0, 0, EDGES, EDGES | 8]
    assert (score, over) == (0, False)
    # The fixed seed spawns obstacles in the right, middle, then left lane.
    controls = {1: LEFT, 2: LEFT, 3: LEFT | RIGHT, 4: RIGHT}
    for frame in range(1, 12):
        rows, score, over = await next_frame(dut, buttons=controls.get(frame, 0))
        phase = frame % 8
        road = ((0xCC << phase) | (0xCC >> (8 - phase))) & 0xFF
        assert [row & EDGES for row in rows] == [
            EDGES if road & (1 << y) else 0 for y in range(8)
        ], f"road failed to rotate in frame {frame}"
        assert rows[7] & (2 | 8) == (2 if frame < 4 else 8)
        if frame <= 8:
            assert rows[frame - 1] & LANES & 0x20, "right obstacle did not move down"
        if 4 <= frame < 11:
            assert rows[frame - 4] & LANES & 8, "middle obstacle did not move down"
        assert score == int(frame >= 8)
        assert over == (frame == 11)

    final_pixels = int(dut.matrix_pixels.value)
    dut.buttons.value = RIGHT
    for _ in range(200):
        await tick(dut)
        assert not int(dut.frame_ready.value)
        assert int(dut.matrix_pixels.value) == final_pixels
        assert int(dut.race_over.value) == 1

    rows, score, over = await next_frame(dut, buttons=RESTART)
    assert rows == [0, 0, EDGES, EDGES, 0, 0, EDGES, EDGES | 8]
    assert (score, over) == (0, False)


@cocotb.test()
async def plays_hundreds_of_frames_with_live_controls(dut):
    dut.reset.value = 1
    dut.buttons.value = 0
    dut.random_seed.value = 0xBEEF
    await tick(dut)
    dut.reset.value = 0

    rows, score, over = await next_frame(dut)
    for _ in range(240):
        car = rows[7] & LANES
        upcoming = rows[6] & LANES
        buttons = 0
        if upcoming == car:
            buttons = LEFT if car != 2 else RIGHT
        rows, next_score, over = await next_frame(dut, buttons=buttons)
        assert not over
        assert next_score == score + bool(upcoming)
        score = next_score
    assert score == 78
