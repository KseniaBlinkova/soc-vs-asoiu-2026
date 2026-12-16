"""Step through the grade-3 SoC and display its memory transactions."""

from dataclasses import dataclass
from time import monotonic, sleep
import tkinter as tk
from tkinter import ttk

import cocotb
from cocotb.triggers import Timer

from assembler import OPCODES
from gui_debug import disassemble
from gui_window import INK, MUTED, PAPER, RULE, WHITE


ADDRESSES = range(0x0010, 0x0020)
PAIR_COUNT = len(ADDRESSES) // 2
PHASES = ("Запрос команды", "Приём команды", "Исполнение", "Ответ RAM")
RUN_INTERVAL = 0.10
ROM_INK = "#245480"
ROM_FILL = "#e8f1fb"
CPU_INK = "#533b93"
CPU_FILL = "#efeafa"
RAM_INK = "#276448"
RAM_FILL = "#e6f2e9"
STORE_OPCODE = OPCODES["STORE"][0]


@dataclass(frozen=True)
class RamAccess:
    address: int
    value: int
    write: bool


@dataclass(frozen=True)
class ClockStep:
    phase: str
    pc: int
    next_pc: int
    word: int | None
    message: str
    flow: str = ""
    access: RamAccess | None = None
    register: int | None = None


class ReverseWindow:
    def __init__(self, original):
        self.original = original
        self.running = True
        self.reset_requested = False
        self.clear_progress()

        self.root = tk.Tk()
        self.root.title("Реверс массива · задание на 3")
        self.root.geometry("1080x600")
        self.root.minsize(840, 565)
        self.root.configure(background=PAPER)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Escape>", self.close)
        self.root.bind("<Right>", self.step)

        body = tk.Frame(self.root, background=PAPER, padx=22, pady=14)
        body.pack(fill="both", expand=True)
        header = tk.Frame(body, background=PAPER)
        header.pack(fill="x")
        tk.Label(header, text="Реверс массива", font=("Helvetica", 27, "bold"),
                 background=PAPER, foreground=INK).pack(side="left")
        self.status = tk.Label(header, font=("Helvetica", 13), background=PAPER, foreground=CPU_INK)
        self.status.pack(side="right")

        toolbar = ttk.Frame(body)
        toolbar.pack(fill="x", pady=(7, 12))
        self.step_button = ttk.Button(toolbar, text="Следующий такт →", command=self.step)
        self.step_button.pack(side="left")
        self.run_button = ttk.Button(toolbar, command=self.toggle_run, width=13)
        self.run_button.pack(side="left", padx=6)
        ttk.Button(toolbar, text="Сначала", command=self.request_reset).pack(side="right")

        self.diagram = self.canvas(body, 163, self.draw_diagram)
        self.message = tk.Label(body, font=("Helvetica", 14), background=PAPER, foreground=INK,
                                anchor="w", justify="left")
        self.message.pack(fill="x", pady=(6, 8))
        self.message.bind("<Configure>", self.wrap_message)
        self.registers = self.canvas(body, 62, self.draw_registers)
        self.board = self.canvas(body, 153, self.draw_array)
        self.board.pack_configure(pady=(9, 0))

    def canvas(self, parent, height, draw):
        canvas = tk.Canvas(parent, background=WHITE, highlightthickness=0, height=height)
        canvas.pack(fill="x")
        canvas.bind("<Configure>", lambda event: draw())
        return canvas

    def wrap_message(self, event):
        if int(self.message.cget("wraplength")) != event.width:
            self.message.config(wraplength=event.width)

    def clear_progress(self):
        self.cycle = self.writes = self.pending_steps = 0
        self.playing = self.stopped = self.fault = False
        self.next_cycle = 0
        self.current = self.original
        self.register_values = (0,) * 6
        self.last_step = None

    def close(self, event=None):
        self.running = False

    def request_reset(self):
        self.reset_requested = True

    def step(self, event=None):
        if not self.stopped and not self.reset_requested:
            self.playing = False
            self.pending_steps += 1
        return "break"

    def toggle_run(self):
        self.playing = not self.playing
        self.pending_steps = 0
        self.next_cycle = 0
        self.render_controls()

    def take_cycle(self):
        if self.stopped:
            return False
        if self.pending_steps:
            self.pending_steps -= 1
            return True
        return self.playing and monotonic() >= self.next_cycle

    def render_controls(self):
        outcome = "Выполнение" if self.playing else "Пауза"
        if self.fault:
            outcome = "Ошибка процессора"
        elif self.stopped:
            outcome = "Готово" if self.current == self.original[::-1] else "Неверный результат"
        self.status.config(text=f"Такт {self.cycle}  ·  {outcome}")
        self.run_button.config(text="Пауза" if self.playing else "Запустить")
        for button in (self.step_button, self.run_button):
            button.state(["disabled"] if self.stopped else ["!disabled"])

    def draw_diagram(self):
        canvas = self.diagram
        canvas.delete("all")
        width = canvas.winfo_width()
        if width < 500:
            return

        step = self.last_step
        flow = step.flow if step else ""
        pc = step.pc if step else 0
        next_pc = step.next_pc if step else 0
        word = step.word if step else None
        command = disassemble(word) if word is not None else "—"
        bits = f"{word:024b}" if word is not None else "—"
        access = step.access if step else None

        gap = 112
        box = (width - 32 - 2 * gap) / 3
        rom_x, cpu_x, ram_x = (16 + column * (box + gap) for column in range(3))
        blocks = (
            (rom_x, "ROM", "Память команд", ROM_FILL, ROM_INK, flow.startswith("rom")),
            (cpu_x, "Процессор", "PC — адрес команды в ROM", CPU_FILL, CPU_INK, step is not None),
            (ram_x, "RAM", "Память данных", RAM_FILL, RAM_INK, access is not None),
        )
        for x, title, subtitle, fill, color, active in blocks:
            canvas.create_rectangle(x, 12, x + box, 151, fill=fill if active else WHITE,
                                    outline=color if active else RULE, width=2 if active else 1)
            canvas.create_text(x + box / 2, 33, text=title, fill=color, font=("Helvetica", 17, "bold"))
            canvas.create_text(x + box / 2, 55, text=subtitle, fill=MUTED, font=("Helvetica", 11))

        pc_text = f"PC 0x{pc:04X}"
        if pc != next_pc:
            pc_text += f" → 0x{next_pc:04X}"
        rows = (
            (rom_x, f"ROM[0x{pc:04X}]", command, bits),
            (cpu_x, pc_text, step.phase if step else "Сброс завершён", ""),
            (ram_x, f"RAM[0x{access.address:04X}]" if access else "Массив из 16 чисел",
             f"{'Запись' if access.write else 'Чтение'} · {access.value}" if access else "0x0010–0x001F", ""),
        )
        for x, address, detail, extra in rows:
            canvas.create_text(x + box / 2, 83, text=address, fill=INK, font=("Menlo", 12))
            canvas.create_text(x + box / 2, 107, text=detail, fill=INK, font=("Helvetica", 13))
            if extra:
                canvas.create_text(x + box / 2, 132, text=extra, fill=MUTED, font=("Menlo", 10))

        arrows = (
            (cpu_x, rom_x + box, 70, "Адрес", "rom_request", ROM_INK),
            (rom_x + box, cpu_x, 122, "Команда", "rom_reply", ROM_INK),
            (cpu_x + box, ram_x, 70, "Адрес и число" if access and access.write else "Адрес",
             "ram_request", RAM_INK),
            (ram_x, cpu_x + box, 122, "Подтверждение" if access and access.write else "Число",
             "ram_reply", RAM_INK),
        )
        for start, end, y, label, signal, color in arrows:
            active = flow == signal
            canvas.create_line(start, y, end, y, arrow=tk.LAST,
                               width=3 if active else 1, fill=color if active else RULE)
            canvas.create_text((start + end) / 2, y - 13, text=label,
                               fill=color if active else MUTED, font=("Helvetica", 11))

    def draw_registers(self):
        canvas = self.registers
        canvas.delete("all")
        width = canvas.winfo_width()
        if width < 500:
            return

        cell = (width - 32) / len(self.register_values)
        written = self.last_step.register if self.last_step else None
        labels = ("Левый адрес", "Правый адрес", "Осталось пар", "Шаг", "Левое число", "Правое число")
        for index, (value, label) in enumerate(zip(self.register_values, labels), start=1):
            x = 16 + (index - 1) * cell
            if index == written:
                canvas.create_rectangle(x, 6, x + cell - 4, 56, fill=CPU_FILL, outline="")
            text = f"0x{value:04X}" if index in (1, 2) else str(value)
            canvas.create_text(x + cell / 2, 21, text=f"R{index} = {text}", fill=INK, font=("Menlo", 12))
            canvas.create_text(x + cell / 2, 42, text=label, fill=MUTED, font=("Helvetica", 11))

    def draw_array(self):
        canvas = self.board
        canvas.delete("all")
        width = canvas.winfo_width()
        if width < 500:
            return

        done = self.writes // 2
        access = self.last_step.access if self.last_step else None
        addressed = access and access.address in ADDRESSES
        canvas.create_text(16, 17, anchor="w", text="RAM · исходный массив", fill=MUTED,
                           font=("Helvetica", 12))
        canvas.create_text(16, 70, anchor="w", text="RAM · сейчас", fill=INK,
                           font=("Helvetica", 13, "bold"))
        canvas.create_text(width - 16, 70, anchor="e", text=f"Обмены: {done} из {PAIR_COUNT}",
                           fill=RAM_INK, font=("Helvetica", 12))
        cell = (width - 32) / len(ADDRESSES)
        for index, (address, before, value) in enumerate(zip(ADDRESSES, self.original, self.current)):
            x = 16 + index * cell
            center = x + (cell - 3) / 2
            fill = RAM_FILL if index < done or index >= len(ADDRESSES) - done else "#f3f3ee"
            outline = ""
            if addressed and address == access.address:
                fill, outline = (RAM_FILL, RAM_INK) if access.write else (ROM_FILL, ROM_INK)
            canvas.create_text(center, 40, text=str(before), fill=MUTED, font=("Menlo", 11))
            canvas.create_rectangle(x, 87, x + cell - 3, 119, fill=fill, outline=outline)
            canvas.create_text(center, 103, text=str(value), fill=INK, font=("Menlo", 12, "bold"))
            canvas.create_text(center, 135, text=f"0x{address:04X}", fill=MUTED, font=("Menlo", 10))

    def render(self):
        self.render_controls()
        initial = "Нажми «Следующий такт», чтобы процессор запросил первую команду из ROM."
        self.message.config(text=self.last_step.message if self.last_step else initial)
        self.draw_diagram()
        self.draw_registers()
        self.draw_array()

    def observe(self, dut, step, cells, registers):
        self.cycle += 1
        if step.flow == "ram_request" and step.access.write:
            self.writes += 1
        self.last_step = step
        self.stopped = bool(dut.halted.value)
        self.fault = bool(dut.fault.value)
        if self.stopped:
            self.playing = False
        self.current = [int(cell.value) for cell in cells]
        self.register_values = tuple(int(register.value) for register in registers)
        self.next_cycle = monotonic() + RUN_INTERVAL
        self.render()


async def reset(dut):
    dut.reset.value = 1
    dut.clk.value = 0
    await Timer(5, unit="ns")
    dut.clk.value = 1
    await Timer(5, unit="ns")
    dut.reset.value = 0


async def tick(dut):
    dut.clk.value = 0
    await Timer(5, unit="ns")

    core = dut.cpu
    phase = int(core.multicycle.control.state.value)
    pc = int(dut.execution_address.value)
    request_rom = bool(dut.instruction_request.value)
    capture = bool(core.multicycle.capture_instruction.value)
    request_ram = bool(dut.data_request.value)
    reply_ram = phase == 3 and bool(dut.data_ready.value) and not bool(dut.data_error.value)
    jump = bool(core.multicycle.jump_pc.value)
    register = int(core.reg_a.value) if core.register_write.value else None
    word = None if request_rom else int(core.instruction.value)
    if request_ram or reply_ram:
        address = int(dut.data_address.value)
        write = word >> 19 == STORE_OPCODE
        if write:
            value = int(dut.data_write_value.value)

    dut.clk.value = 1
    await Timer(5, unit="ns")
    next_pc = int(dut.execution_address.value)
    flow, access = "", None

    if bool(dut.fault.value):
        message = f"Процессор остановился с ошибкой на команде по адресу 0x{pc:04X}."
    elif request_rom:
        word = int(dut.instruction_data.value)
        flow = "rom_request"
        message = f"Процессор отправил адрес 0x{pc:04X}. ROM выставила команду на выход."
    elif capture:
        word = int(core.instruction.value)
        flow = "rom_reply"
        message = f"Процессор принял из ROM команду {disassemble(word)}."
    elif request_ram:
        flow = "ram_request"
        if write:
            message = f"Процессор записал {value} в RAM[0x{address:04X}]."
        else:
            value = int(dut.data_read_value.value)
            message = f"Процессор запросил RAM[0x{address:04X}]. RAM выставила число {value} на выход."
        access = RamAccess(address, value, write)
    elif reply_ram:
        flow = "ram_reply"
        if write:
            message = "RAM подтвердила запись. Процессор перешёл к следующей команде."
        else:
            value = int(dut.data_read_value.value) if register == 0 else int(core.rf.registers[register].value)
            message = f"Процессор принял из RAM число {value} и сохранил его в R{register}."
        access = RamAccess(address, value, write)
    elif bool(dut.halted.value):
        message = "Процессор выполнил HALT. Перевёрнутый массив находится в RAM."
    elif register:
        value = int(core.rf.registers[register].value)
        text = f"0x{value:04X}" if register in (1, 2) else str(value)
        message = f"Процессор выполнил {disassemble(word)}. Теперь R{register} = {text}."
    elif jump:
        message = f"Процессор выполнил {disassemble(word)} и перешёл к ROM[0x{next_pc:04X}]."
    else:
        message = f"Процессор выполнил {disassemble(word)}. Следующая команда в ROM[0x{next_pc:04X}]."

    return ClockStep(PHASES[phase], pc, next_pc, word, message, flow, access, register)


@cocotb.test()
async def play(dut):
    dut.buttons.value = 0
    dut.random_seed.value = 1
    await reset(dut)
    cells = [dut.memory.ram[address] for address in ADDRESSES]
    registers = [dut.cpu.rf.registers[index] for index in range(1, 7)]
    original = [int(cell.value) for cell in cells]
    window = ReverseWindow(original)
    try:
        window.render()
        while window.running:
            window.root.update()
            if not window.running:
                break
            if window.reset_requested:
                for cell, value in zip(cells, original):
                    cell.value = value
                await reset(dut)
                window.reset_requested = False
                window.clear_progress()
                window.render()
            elif window.take_cycle():
                window.observe(dut, await tick(dut), cells, registers)
            else:
                sleep(0.008)
    finally:
        window.root.destroy()
