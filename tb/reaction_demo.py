"""Connect a terminal keyboard and display to the simulated SoC."""

from secrets import randbelow

import cocotb
from cocotb.triggers import Timer

from terminal_ui import AMBER, CYAN, GREEN, MUTED, Terminal


BUTTONS = 0xF000
POLL_SECONDS = 0.02


def show_timer(terminal, led_on, result):
    width = min(36, max(24, terminal.columns - 1))
    accent = GREEN if led_on else AMBER
    led = terminal.style("●" if led_on else "○", accent, bold=True)
    status = "ЖМИ ПРОБЕЛ" if led_on else "ЖДИ СИГНАЛА"
    counter = "—" if result is None else str(result)
    lines = [
        f"{led}  " + terminal.style(status, accent, bold=True),
        "",
        terminal.style("ПОСЛЕДНИЙ РЕЗУЛЬТАТ", MUTED),
        terminal.style(counter, CYAN, bold=True) + "  итераций опроса",
        "",
        terminal.style("Пробел  Ответ   Q" if width < 28 else "Пробел  Ответ   Q  Выход",
                       MUTED),
    ]
    terminal.panel("ТАЙМЕР РЕАКЦИИ", lines, width=width, accent=accent)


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

    led_was_on = False
    result = None
    with terminal.screen():
        show_timer(terminal, led_was_on, result)
        while True:
            dut.clk.value = 0
            await Timer(5, unit="ns")
            if (int(dut.data_request.value) and not int(dut.data_write.value)
                    and int(dut.data_address.value) == BUTTONS):
                # Пауза на стороне терминала задаёт темп опроса для человека.
                keys = terminal.read(POLL_SECONDS)
                if keys is None:
                    return
                dut.buttons.value = int(b" " in keys)
            dut.clk.value = 1
            await Timer(5, unit="ns")
            assert not int(dut.fault.value) and not int(dut.halted.value)

            led_on = bool(dut.reaction_led.value)
            if led_on != led_was_on:
                if not led_on:
                    result = int(dut.reaction_result.value)
                show_timer(terminal, led_on, result)
                led_was_on = led_on
