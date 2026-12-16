"""Tk interface for the frames and buttons exposed by the SoC."""

from random import Random
from time import monotonic, sleep
import tkinter as tk


WIDTH, HEIGHT = 1000, 680
PAPER = "#f5f3ee"
WHITE = "#fffefa"
INK = "#192521"
MUTED = "#52635c"
RULE = "#dedfd5"
GREEN = "#c5f36a"
ROAD = "#252c2a"
KEYS = {"space": 1, "left": 2, "a": 2, "right": 4, "d": 4}


class DemoWindow:
    def __init__(self, racing):
        self.racing = racing
        self.running = True
        self.started = False
        self.over = False
        self.buttons = 0
        self.pixels = 0
        self.incoming = 0
        self.score = 0
        self.led = False
        self.result = None
        self.early_press = False
        self.debug = None
        self.frame_shown = False

        self.root = tk.Tk()
        self.root.title("Гонка с препятствиями" if racing else "Таймер реакции")
        self.root.geometry(f"{WIDTH}x{HEIGHT}")
        self.root.minsize(680, 460)
        self.canvas = tk.Canvas(self.root, background=PAPER, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<KeyPress>", self.key)
        self.root.bind("<F12>", self.show_debug)
        self.canvas.bind("<Configure>", self.redraw)
        self.canvas.tag_bind("action", "<Button-1>", lambda event: self.press(1))
        self.canvas.tag_bind("action", "<Enter>", lambda event: self.canvas.config(cursor="hand2"))
        self.canvas.tag_bind("action", "<Leave>", lambda event: self.canvas.config(cursor=""))
        self.canvas.tag_bind("debug", "<Button-1>", self.show_debug)
        self.canvas.focus_set()
        self.root.update()

    def close(self):
        self.running = False

    def destroy(self):
        self.root.destroy()

    def show_debug(self, event=None):
        if self.debug is not None:
            self.debug.show()
        return "break"

    def key(self, event):
        name = event.keysym.lower()
        if name in ("escape", "q"):
            self.close()
        elif name in KEYS:
            self.press(KEYS[name])

    def press(self, button):
        if self.racing and not self.started:
            if button == 1:
                self.started = True
                self.redraw()
        else:
            self.buttons |= button

    def wait_for_cycle(self, delay, stopped):
        deadline = monotonic() + delay
        while self.running:
            self.root.update()
            if not self.running:
                return False
            if not stopped and self.debug.take_step():
                return True
            awaiting_start = self.racing and self.frame_shown and not self.started
            if not stopped and not self.debug.paused and not awaiting_start:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    return True
                sleep(min(0.008, remaining))
            else:
                sleep(0.008)
        return False

    def take_buttons(self):
        buttons, self.buttons = self.buttons, 0
        if not self.racing and buttons & 1 and not self.led and not self.early_press:
            self.early_press = True
            self.redraw()
        return buttons

    def race_frame(self, pixels, score, over):
        self.incoming = 0 if self.over else (self.pixels >> 48) & 0x2A
        self.pixels, self.score, self.over = pixels, score, over
        self.frame_shown = True
        self.redraw()

    def reaction_frame(self, led, result):
        if led != self.led:
            if not led:
                self.result = result
            self.led = led
            self.early_press = False
            self.redraw()

    def redraw(self, event=None):
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        self.scale = min(width / WIDTH, height / HEIGHT)
        self.offset = ((width - WIDTH * self.scale) / 2, (height - HEIGHT * self.scale) / 2)
        self.canvas.delete("all")
        self.canvas.config(cursor="")
        if self.racing:
            self.draw_race()
        else:
            self.draw_reaction()
        self.rect(806, 35, 960, 77, WHITE, tags="debug")
        self.text(883, 56, "Отладка  ·  F12", 15, bold=True, anchor="center", tags="debug")

    def points(self, coords):
        return [round(value * self.scale + self.offset[index % 2])
                for index, value in enumerate(coords)]

    def rect(self, x1, y1, x2, y2, fill, **kwargs):
        self.canvas.create_rectangle(*self.points((x1, y1, x2, y2)), fill=fill,
                                     outline="", **kwargs)

    def oval(self, x1, y1, x2, y2, fill):
        self.canvas.create_oval(*self.points((x1, y1, x2, y2)), fill=fill, outline="")

    def polygon(self, coords, fill):
        self.canvas.create_polygon(*self.points(coords), fill=fill, outline="")

    def text(self, x, y, text, size, color=INK, *, bold=False, anchor="nw", **kwargs):
        weight = "bold" if bold else "normal"
        font = ("Helvetica", -max(1, round(size * self.scale)), weight)
        self.canvas.create_text(*self.points((x, y)), text=text, fill=color, anchor=anchor,
                                font=font, **kwargs)

    def button(self, x, y, width, label, fill=GREEN):
        self.rect(x, y, x + width, y + 54, fill, tags="action")
        self.text(x + width / 2, y + 27, label, 16, bold=True, anchor="center", tags="action")

    def draw_race(self):
        self.text(40, 27, "Гонка с препятствиями", 36, bold=True)
        self.text(42, 75, "Объезжай барьеры и набирай очки", 16, MUTED)
        self.draw_track()

        self.rect(717, 117, 960, 641, WHITE)
        self.text(743, 145, "Счёт", 16, MUTED)
        self.text(739, 171, str(self.score), 74, bold=True)
        self.rect(743, 268, 934, 269, RULE)
        self.text(743, 291, "Смена полосы", 15, MUTED)
        for x, key in ((743, "←"), (790, "→")):
            self.rect(x, 317, x + 39, 357, PAPER)
            self.text(x + 20, 337, key, 21, bold=True, anchor="center")
        self.text(846, 326, "или A / D", 15, MUTED)
        self.text(743, 380, "Esc или Q — выход", 15, MUTED)
        if not self.started or self.over:
            self.rect(743, 421, 934, 422, RULE)
            self.text(743, 447, "Столкновение" if self.over else "К старту", 22, bold=True)
            self.button(743, 504, 191, "Заново" if self.over else "Начать заезд")
            self.text(743, 575, "Или нажми пробел", 15, MUTED)

    def draw_track(self):
        self.rect(40, 117, 693, 641, "#1f4033")
        self.rect(126, 117, 607, 641, "#101d18")
        self.rect(138, 117, 595, 641, ROAD)
        self.rect(289, 117, 290, 641, "#313a36")
        self.rect(443, 117, 444, 641, "#313a36")
        rng = Random(12)
        for _ in range(150):
            x, y = rng.randrange(142, 590), rng.randrange(121, 638)
            self.rect(x, y, x + 2, y + 1, "#343c37")
        for y in (161, 253, 344, 436, 529, 611):
            for x in (81, 654):
                self.oval(x - 19, y - 18, x + 22, y + 23, "#172f27")
                self.oval(x - 19, y - 22, x + 17, y + 14, "#355e46")
                self.oval(x - 15, y - 19, x + 9, y + 5, "#477755")

        for row_index in range(8):
            row = (self.pixels >> (8 * row_index)) & 0xFF
            y = 127 + 63 * row_index
            for x, marker in ((126, 1), (595, 0x80)):
                paint = "#f1e5cf" if row & marker else "#c97852"
                self.rect(x, y, x + 12, y + 63, paint)
            if row & 1:
                for x in (289, 443):
                    self.rect(x - 1, y + 14, x + 2, y + 46, "#b6c3a8")

            for lane, x in enumerate((214, 366, 518)):
                bit = 1 << (2 * lane + 1)
                if not row & bit:
                    continue
                if row_index < 7 or (self.incoming & bit and not self.over):
                    self.draw_barrier(x, y + 31)
                elif self.over:
                    self.oval(x - 31, y + 3, x + 31, y + 59, "#6d392b")
                    self.draw_car(x, y + 31, "#f29167")
                    self.rect(x - 31, y + 28, x - 22, y + 32, "#ffdc87")
                    self.rect(x + 23, y + 15, x + 33, y + 19, "#ffdc87")
                else:
                    self.draw_car(x, y + 31, GREEN)

    def draw_barrier(self, x, y):
        self.rect(x - 28, y - 8, x + 28, y + 14, "#111a16")
        self.rect(x - 27, y - 13, x + 27, y + 8, "#edb35d")
        for dx in (-18, 0, 18):
            self.polygon((x + dx - 9, y + 8, x + dx - 3, y + 8,
                          x + dx + 7, y - 13, x + dx + 1, y - 13), "#694b31")

    def draw_car(self, x, y, paint):
        self.oval(x - 27, y - 25, x + 28, y + 31, "#141c18")
        for side in (-1, 1):
            wheel = x + side * 18
            self.rect(wheel - 5, y - 18, wheel + 5, y - 6, "#0f1713")
            self.rect(wheel - 5, y + 11, wheel + 5, y + 24, "#0f1713")
        self.polygon((x - 8, y - 27, x + 8, y - 27, x + 16, y - 15,
                      x + 15, y + 25, x - 15, y + 25, x - 16, y - 15), paint)
        self.polygon((x - 10, y - 10, x + 10, y - 10,
                      x + 12, y + 7, x - 12, y + 7), "#263f39")
        self.rect(x - 9, y - 11, x + 9, y - 8, "#a8c9a9")
        self.rect(x - 19, y + 18, x + 19, y + 23, "#536344")
        for side in (-1, 1):
            light = x + side * 10
            self.rect(light - 3, y + 23, light + 3, y + 26, "#f06e55")

    def draw_reaction(self):
        self.text(40, 27, "Таймер реакции", 36, bold=True)
        if self.led:
            background, foreground, detail = "#b9ed7e", "#182813", "#28451f"
            title, instruction = "ЖМИ ПРОБЕЛ", "Можно и кликнуть по этому полю"
        elif self.early_press:
            background, foreground, detail = "#f5e5e1", "#612d26", "#733f37"
            title, instruction = "Слишком рано", "Отпусти пробел и дождись нового сигнала"
        else:
            background, foreground, detail = "#292b30", "#f7f7f9", "#d4d6df"
            title, instruction = "Жди сигнала", "Нажми пробел, когда поле станет зелёным"

        action = {"tags": "action"} if self.led else {}
        self.rect(40, 110, 960, 437, background, **action)
        self.text(500, 251, title, 63, foreground, bold=True, anchor="center", **action)
        self.text(500, 320, instruction, 23, detail, anchor="center", **action)

        self.rect(40, 461, 960, 641, WHITE)
        self.text(68, 486, "Последний результат", 17, MUTED, bold=True)
        if self.result is None:
            self.text(68, 550, "Появится после первого ответа на сигнал.", 23)
        else:
            self.text(68, 520, str(self.result), 62, bold=True)
            self.text(285, 527, "Проверок кнопки до нажатия", 24, bold=True)
            self.text(285, 565, "Столько раз после сигнала кнопка была отпущена.", 19, MUTED)
            self.text(285, 595, "Меньше проверок — быстрее реакция.", 19, MUTED)
