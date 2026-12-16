"""Clock the simulated SoC and connect its MMIO to the graphical demos."""

import os
from secrets import randbelow

import cocotb
from cocotb.triggers import Timer

from gui_debug import DebugWindow
from gui_window import DemoWindow


BUTTONS = 0xF000


@cocotb.test()
async def play(dut):
    racing = os.environ["SOC_GUI_PROGRAM"] == "racing"
    window = DemoWindow(racing)
    try:
        dut.reset.value = 1
        dut.buttons.value = 0
        dut.random_seed.value = 1 + randbelow(65535)
        dut.clk.value = 0
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.reset.value = 0

        debug = DebugWindow(window.root, dut)
        window.debug = debug
        delay = 0
        while window.running:
            dut.clk.value = 0
            await Timer(5, unit="ns")
            polls_input = (int(dut.data_request.value) and not int(dut.data_write.value)
                           and int(dut.data_address.value) == BUTTONS)
            if polls_input and (not racing or window.over):
                delay = max(delay, 0.02)
            if not window.wait_for_cycle(delay, debug.stopped):
                break
            delay = 0
            if polls_input:
                dut.buttons.value = window.take_buttons()

            access = debug.request()
            dut.clk.value = 1
            await Timer(5, unit="ns")
            debug.record_cycle(access, single_step=debug.paused)
            if debug.stopped:
                debug.show()

            if racing and int(dut.frame_ready.value):
                window.race_frame(int(dut.matrix_pixels.value), int(dut.race_score.value),
                                  bool(dut.race_over.value))
                if not window.over:
                    delay = 0.32
            elif not racing:
                window.reaction_frame(bool(dut.reaction_led.value), int(dut.reaction_result.value))
    finally:
        window.destroy()
    assert not int(dut.fault.value), "SoC fault"
