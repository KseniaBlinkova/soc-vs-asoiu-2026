"""Display the simulated 8×8 LED matrix and feed it terminal input."""

from secrets import randbelow
from time import monotonic

import cocotb
from cocotb.triggers import Timer

from racing_display import show_race
from terminal_ui import Terminal

BUTTONS = 0xF000


def read_buttons(terminal, interval):
    deadline = monotonic() + interval
    keys = bytearray()
    while (remaining := deadline - monotonic()) > 0:
        chunk = terminal.read(remaining)
        if chunk is None:
            return None
        if not chunk:
            break
        keys.extend(chunk)
    keys = keys.replace(b"\x1b[d", b"a").replace(b"\x1b[c", b"d")
    keys = keys.replace(b"\x1bod", b"a").replace(b"\x1boc", b"d")
    return int(b" " in keys) | (int(b"a" in keys) << 1) | (int(b"d" in keys) << 2)


@cocotb.test()
async def play(dut):
    terminal = Terminal()
    dut.reset.value = 1
    dut.buttons.value = 0
    dut.random_seed.value = 1 + randbelow(65535)
    dut.clk.value = 0
    await Timer(5, unit="ns")
    dut.clk.value = 1
    await Timer(5, unit="ns")
    dut.reset.value = 0

    previous_pixels = 0
    with terminal.screen():
        while True:
            dut.clk.value = 0
            await Timer(5, unit="ns")
            if (int(dut.race_over.value) and int(dut.data_request.value)
                    and not int(dut.data_write.value) and int(dut.data_address.value) == BUTTONS):
                buttons = read_buttons(terminal, 0.03)
                if buttons is None:
                    return
                dut.buttons.value = buttons

            dut.clk.value = 1
            await Timer(5, unit="ns")
            assert not int(dut.fault.value) and not int(dut.halted.value)
            if int(dut.frame_ready.value):
                pixels = int(dut.matrix_pixels.value)
                over = bool(dut.race_over.value)
                show_race(terminal, pixels, previous_pixels, int(dut.race_score.value), over)
                if over:
                    previous_pixels = 0
                else:
                    previous_pixels = pixels
                    buttons = read_buttons(terminal, 0.32)
                    if buttons is None:
                        return
                    dut.buttons.value = buttons
