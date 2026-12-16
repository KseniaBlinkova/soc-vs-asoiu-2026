"""Shared styling and terminal handling for the interactive demos."""

from contextlib import contextmanager
import os
import re
from select import select
import shutil
import sys
import termios
import tty
from unicodedata import east_asian_width


CYAN = 81
GREEN = 120
AMBER = 221
RED = 210
MUTED = 246
BORDER = 60
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def display_width(text):
    return sum(2 if east_asian_width(char) in ("W", "F") else 1
               for char in ANSI.sub("", text))


class Terminal:
    def __init__(self):
        self.fd = sys.stdin.fileno()
        self.fullscreen = sys.stdout.isatty() and os.getenv("TERM") != "dumb"
        self.color = self.fullscreen and "NO_COLOR" not in os.environ

    @property
    def columns(self):
        return shutil.get_terminal_size((80, 24)).columns

    @property
    def lines(self):
        return shutil.get_terminal_size((80, 24)).lines

    @contextmanager
    def screen(self):
        original_mode = termios.tcgetattr(self.fd)
        try:
            tty.setcbreak(self.fd)
            if self.fullscreen:
                print("\x1b[?1049h\x1b[?25l\x1b[2J", end="", flush=True)
            yield
        finally:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, original_mode)
            if self.fullscreen:
                print("\x1b[?25h\x1b[?1049l", end="", flush=True)

    def read(self, timeout):
        if not select([self.fd], [], [], timeout)[0]:
            return b""
        keys = os.read(self.fd, 128).lower()
        return keys if keys and b"q" not in keys else None

    def style(self, text, color, *, bold=False):
        if not self.color:
            return text
        weight = "1;" if bold else ""
        return f"\x1b[{weight}38;5;{color}m{text}\x1b[0m"

    def panel(self, title, lines, *, width, accent):
        title_bar = self.style("╭─ ", BORDER) + self.style(title, accent, bold=True) + " "
        title_bar += self.style("─" * (width - display_width(title) - 5) + "╮", BORDER)
        edge = self.style("│", BORDER)
        body = []
        for line in lines:
            padding = max(0, width - 4 - display_width(line))
            body.append(edge + " " + line + " " * (padding + 1) + edge)
        footer = self.style("╰" + "─" * (width - 2) + "╯", BORDER)
        self.draw([title_bar, *body, footer], width=width)

    def draw(self, lines, *, width):
        indent = " " * max(0, (self.columns - width) // 2)
        screen = "\n".join(indent + line for line in lines)
        if self.fullscreen:
            screen = "\x1b[H" + screen + "\x1b[J"
        print(screen, flush=True)
