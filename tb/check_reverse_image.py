"""Compare the generated ROM image with the manually encoded reference."""

from pathlib import Path
import sys


def read_image(path):
    image = {}
    address = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        token = line.split("//", 1)[0].strip()
        if token.startswith("@"):
            address = int(token[1:], 16)
        elif token:
            if len(token) != 24 or set(token) - {"0", "1"}:
                raise ValueError(f"{path}: invalid 24-bit word at 0x{address:04X}")
            image[address] = token
            address += 1
    return image


if __name__ == "__main__":
    reference, generated = (read_image(Path(path)) for path in sys.argv[1:])
    for address in sorted(reference.keys() | generated.keys()):
        if reference.get(address) != generated.get(address):
            sys.exit(f"ROM[0x{address:04X}]: expected {reference.get(address)}, "
                     f"got {generated.get(address)}")
    print(f"PASS: all {len(reference)} assembled ROM words match the manual image")
