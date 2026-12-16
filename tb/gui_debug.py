"""Inspect the running RTL from the graphical demonstrations."""

from collections import deque
import tkinter as tk
from tkinter import ttk
from time import monotonic

from assembler import OPCODES


INSTRUCTIONS = {opcode: (name, fields) for name, (opcode, fields) in OPCODES.items()}
MMIO = {
    0xF000: "Кнопки",
    0xF001: "Сигнал таймера",
    0xF002: "Результат таймера",
    0xF003: "Начальное значение",
    0xF018: "Публикация кадра",
    0xF019: "Счёт",
}


def disassemble(word):
    name, fields = INSTRUCTIONS.get(word >> 19, ("Неизвестная команда", ()))
    operands = []
    for index, field in enumerate(fields):
        if field == "reg":
            operands.append(f"R{(word >> (16 - index * 3)) & 7}")
        elif field == "mem":
            base = (word >> 13) & 7
            offset = word & 0x1FFF
            if offset >= 0x1000:
                offset -= 0x2000
            operands.append(f"[R{base}{offset:+d}]" if offset else f"[R{base}]")
        elif field == "imm":
            operands.append(f"0x{word & 0xFFFF:04X}")
        else:
            operands.append(f"0x{word & 0x1FFF:04X}")
    return f"{name} {', '.join(operands)}".rstrip()


class DebugWindow:
    def __init__(self, parent, dut):
        self.parent = parent
        self.dut = dut
        self.control = dut.cpu.pipeline.control
        self.registers = dut.cpu.rf.registers
        self.paused = False
        self.steps = 0
        self.cycle = 0
        self.stopped = False
        self.accesses = deque(maxlen=12)
        self.window = None
        self.next_refresh = 0

    def show(self):
        if self.window is not None:
            self.window.lift()
            return

        self.window = tk.Toplevel(self.parent)
        self.window.title("Отладка SoC")
        self.window.minsize(690, 450)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Escape>", lambda event: self.close())
        self.window.bind("<F12>", lambda event: self.close())

        content = ttk.Frame(self.window, padding=18)
        content.pack(fill="both", expand=True)
        content.columnconfigure(1, weight=1)
        content.rowconfigure(2, weight=1)

        toolbar = ttk.Frame(content)
        toolbar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self.pause_button = ttk.Button(toolbar, command=self.toggle_pause)
        self.pause_button.pack(side="left")
        self.step_button = ttk.Button(toolbar, text="+1 такт", command=self.step)
        self.step_button.pack(side="left", padx=(6, 0))
        self.status = ttk.Label(toolbar)
        self.status.pack(side="right")

        cpu = ttk.LabelFrame(content, text="Конвейер", padding=10)
        cpu.grid(row=1, column=0, sticky="nsew", padx=(0, 12), pady=(0, 12))
        self.pipeline = ttk.Label(cpu, width=43, font="TkFixedFont")
        self.pipeline.pack(anchor="w")

        register_box = ttk.LabelFrame(content, text="Регистры", padding=10)
        register_box.grid(row=1, column=1, sticky="nsew", pady=(0, 12))
        self.register_labels = []
        for index in range(8):
            label = ttk.Label(register_box, width=13, font="TkFixedFont")
            label.grid(row=index % 4, column=index // 4, sticky="w", padx=(0, 10))
            self.register_labels.append(label)

        bus = ttk.LabelFrame(content, text="Последние обращения к RAM и MMIO", padding=8)
        bus.grid(row=2, column=0, columnspan=2, sticky="nsew")
        columns = ("cycle", "operation", "address", "value", "device")
        self.trace = ttk.Treeview(bus, columns=columns, show="headings", height=9)
        for column, title, width in zip(columns, ("Такт", "Операция", "Адрес", "Значение", "Область"),
                                        (72, 105, 78, 85, 150)):
            self.trace.heading(column, text=title)
            self.trace.column(column, width=width, stretch=column == "device")
        scrollbar = ttk.Scrollbar(bus, orient="vertical", command=self.trace.yview)
        self.trace.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.trace.pack(side="left", fill="both", expand=True)
        self.refresh()

    def close(self):
        self.paused = False
        self.steps = 0
        self.window.destroy()
        self.window = None

    def toggle_pause(self):
        self.paused = not self.paused
        self.steps = 0
        self.refresh()

    def step(self):
        self.paused = True
        self.steps += 1
        self.refresh()

    def take_step(self):
        if not self.steps:
            return False
        self.steps -= 1
        return True

    def request(self):
        if not int(self.dut.data_request.value):
            return None
        address = int(self.dut.data_address.value)
        write = bool(self.dut.data_write.value)
        value = int(self.dut.data_write_value.value) if write else None
        return address, write, value

    def record_cycle(self, access, *, single_step=False):
        self.cycle += 1
        self.stopped = bool(int(self.dut.halted.value) or int(self.dut.fault.value))
        if access is not None:
            address, write, value = access
            if int(self.dut.data_error.value):
                value = "Ошибка"
            elif write:
                value = f"0x{value:04X}"
            else:
                value = f"0x{int(self.dut.data_read_value.value):04X}"
            area = MMIO.get(address, "RAM" if address < 0x0400 else "MMIO")
            if 0xF010 <= address <= 0xF017:
                area = f"Строка LED {address - 0xF010}"
            self.accesses.append((self.cycle, "Запись" if write else "Чтение",
                                  f"0x{address:04X}", value, area))
        if self.window is not None and (single_step or self.stopped or monotonic() >= self.next_refresh):
            self.refresh()

    def refresh(self):
        if self.window is None:
            return
        self.next_refresh = monotonic() + 0.08
        state = "Пауза" if self.paused else "Выполнение"
        if self.stopped:
            state = "Ошибка SoC" if int(self.dut.fault.value) else "Остановлено"
        self.status.config(text=f"{state}   ·   Такт {self.cycle:,}".replace(",", " "))
        self.pause_button.config(text="Продолжить" if self.paused else "Пауза")
        for button in (self.pause_button, self.step_button):
            button.state(["disabled"] if self.stopped else ["!disabled"])

        waiting = bool(self.control.fetch_pending.value)
        fetch_address = int(self.control.pending_address.value if waiting
                            else self.dut.instruction_address.value)
        fetch_state = "подкачка блока ROM" if waiting else ""
        decoded = "—"
        if int(self.control.decode_valid.value):
            address = int(self.control.decode_address.value)
            decoded = f"{address:04X}  {disassemble(int(self.control.decode_instruction.value))}"
        executing = "—"
        if int(self.control.execute_valid.value) or self.stopped:
            address = int(self.dut.execution_address.value)
            word = int(self.dut.cpu.instruction.value)
            executing = f"{address:04X}  {disassemble(word)}\n  Код 0x{word:06X}"
        self.pipeline.config(text=f"Выборка      {fetch_address:04X}  {fetch_state}\n"
                                  f"Декодир.     {decoded}\nИсполнение   {executing}\n"
                                  f"Stall RAW={int(self.control.data_hazard_stall.value)}  "
                                  f"Cache={int(self.control.cache_miss_stall.value)}")
        for index, label in enumerate(self.register_labels):
            value = int(self.registers[index].value) if index else 0
            label.config(text=f"R{index}  0x{value:04X}")

        children = self.trace.get_children()
        if children:
            self.trace.delete(*children)
        for access in reversed(self.accesses):
            self.trace.insert("", "end", values=access)
