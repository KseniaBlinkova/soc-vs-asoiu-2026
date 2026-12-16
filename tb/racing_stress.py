"""Long gameplay with RSS measurement, without waveform writer buffers."""
import resource
import sys

import cocotb
from racing_tb import tick, next_frame, LANES, LEFT, RIGHT


@cocotb.test()
async def plays_2400_frames_with_bounded_memory(dut):
    dut.reset.value = 1
    dut.buttons.value = 0
    dut.random_seed.value = 0xBEEF
    await tick(dut)
    dut.reset.value = 0
    rows, score, over = await next_frame(dut)
    samples = []
    for frame in range(2400):
        car, upcoming = rows[7] & LANES, rows[6] & LANES
        buttons = (LEFT if car != 2 else RIGHT) if upcoming == car else 0
        rows, new_score, over = await next_frame(dut, buttons=buttons)
        assert not over
        assert new_score == score + bool(upcoming)
        score = new_score
        if frame == 239:
            assert score == 78
        if (frame + 1) % 400 == 0:
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            samples.append(peak / (1024 * 1024 if sys.platform == "darwin" else 1024))
    growth = samples[-1] - samples[0]
    dut._log.info("STRESS: 2400 frames, %d points, peak RSS MiB %s, growth after 400-frame warmup %.2f MiB",
                  score, samples, growth)
    # This is an empirical bound for this run, not a proof against every leak.
    assert growth < 8, "peak RSS grew by >=8 MiB after warmup"
