"""Draw the racing firmware's 8×8 frame as a terminal scene."""

from itertools import groupby

from terminal_ui import AMBER, CYAN, MUTED, RED


LANES = (1, 3, 5)

# Each character is one half-height pixel. Spaces leave the asphalt visible.
CAR = ("   lll   ", "  cgggc  ", " tccbcct ", "  rcccr  ")
OBSTACLE = ("         ", "  ydydy  ", "  dydyd  ", "  sssss  ")
CRASH = (" x  y  x ", "  yxyxy  ", " yxxlxx y", " x yxy x ")
PALETTE = {
    "l": 231, "c": 45, "g": 24, "b": 39, "t": 240, "r": 210,
    "y": 220, "d": 166, "s": 94, "x": 202,
}


def scanline(upper, lower):
    """Pack two pixel rows into one line using ANSI foreground and background."""
    parts = []
    for (top, bottom), run in groupby(zip(upper, lower)):
        count = sum(1 for _ in run)
        if top == bottom:
            parts.append(f"\x1b[48;5;{top}m" + " " * count)
        else:
            parts.append(f"\x1b[38;5;{top};48;5;{bottom}m" + "▀" * count)
    return "".join(parts) + "\x1b[0m"


def draw_road(rows, width):
    scene = []
    for depth, (marked, objects) in enumerate(rows):
        for y in range(4):
            # Widen the track towards the player's end of the screen.
            lane_width = 9 + (4 * depth + y) // 5
            road_width = lane_width * 3
            shoulder = (width - road_width) // 2
            ground = 233 if depth % 2 == 0 else 234
            line = [ground] * width
            asphalt = 236 if depth < 4 else 237
            line[shoulder:shoulder + road_width] = [asphalt] * road_width
            for edge in (shoulder - 1, shoulder + road_width):
                line[edge] = 250 if marked else 239
            if marked:
                for divider in (shoulder + lane_width, shoulder + 2 * lane_width):
                    line[divider] = 245

            for lane, sprite in enumerate(objects):
                if sprite is not None:
                    start = shoulder + lane * lane_width + (lane_width - len(sprite[y])) // 2
                    for x, pixel in enumerate(sprite[y], start=start):
                        if pixel != " ":
                            line[x] = PALETTE[pixel]
            scene.append(line)
    # Leave a strip of track behind the car at the bottom of the viewport.
    trailing = line.copy()
    trailing[shoulder:shoulder + road_width] = [asphalt] * road_width
    scene.extend([trailing, trailing])
    return [scanline(upper, lower) for upper, lower in zip(scene[::2], scene[1::2])]


def draw_compact_road(rows, lane_width):
    """Keep the three lanes readable in small or monochrome terminals."""
    glyphs = {None: "", CAR: "/^\\", OBSTACLE: "[=]", CRASH: ">X<"}
    lines = []
    for marked, objects in rows:
        divider = ":" if marked else " "
        lanes = divider.join(glyphs[sprite].center(lane_width) for sprite in objects)
        lines.append("|" + lanes + "|")
    return lines


def show_race(terminal, pixels, previous_pixels, score, over):
    rows = []
    # The previous frame's penultimate row identifies an obstacle beside the car.
    incoming = previous_pixels >> 48
    for depth in range(8):
        row = pixels >> (depth * 8)
        objects = []
        for col in LANES:
            bit = 1 << col
            sprite = None
            if row & bit:
                if depth < 7:
                    sprite = OBSTACLE
                elif over:
                    sprite = CRASH
                elif incoming & bit:
                    sprite = OBSTACLE
                else:
                    sprite = CAR
            objects.append(sprite)
        rows.append((bool(row & 1), objects))

    if terminal.color and terminal.columns >= 52 and terminal.lines >= 22:
        width = 51
        road = draw_road(rows, width)
    else:
        lane_width = 9 if terminal.columns >= 32 else 5
        width = lane_width * 3 + 4
        road = draw_compact_road(rows, lane_width)

    title = "Гонка"
    if over:
        title = "Столкновение" if width > 19 else "Авария"
    counter = f"Счёт {score}"
    header = terminal.style(title, RED if over else CYAN, bold=True)
    header += " " * (width - len(title) - len(counter))
    header += terminal.style(counter, AMBER, bold=True)
    rule = terminal.style("─" * width, MUTED)
    controls = "Пробел — заново" if over else "←/→  A/D"
    quit_hint = "Q — выход" if width > 19 else "Q"
    footer = controls + " " * (width - len(controls) - len(quit_hint)) + quit_hint
    terminal.draw([header, rule, *road, rule, terminal.style(footer, MUTED)], width=width)
