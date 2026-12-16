"""Two-pass assembler for the 24-bit SoC instruction set."""

import argparse
import ast
import operator
from pathlib import Path
import re


OPCODES = {
    "NOP": (0x00, ()),
    "ADD": (0x01, ("reg", "reg", "reg")),
    "SUB": (0x02, ("reg", "reg", "reg")),
    "AND": (0x03, ("reg", "reg", "reg")),
    "OR": (0x04, ("reg", "reg", "reg")),
    "XOR": (0x05, ("reg", "reg", "reg")),
    "NOT": (0x06, ("reg", "reg")),
    "SHL": (0x07, ("reg", "reg", "reg")),
    "SHR": (0x08, ("reg", "reg", "reg")),
    "LDI": (0x09, ("reg", "imm")),
    "LOAD": (0x0A, ("reg", "mem")),
    "STORE": (0x0B, ("reg", "mem")),
    "BEQ": (0x0C, ("reg", "reg", "target")),
    "JUMP": (0x0D, ("target",)),
    "LANE_SHIFT": (0x10, ("reg", "reg")),
    "HALT": (0x1E, ()),
}
IDENTIFIER = r"[A-Za-z_][A-Za-z_0-9]*"
REGISTER = r"R([0-7])"
MEMORY = re.compile(r"\[\s*(R[0-7])\s*(?:([+-])\s*(.+?))?\s*\]", re.IGNORECASE)
ROM_WORDS = 1024


EXPRESSION_OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.LShift: operator.lshift, ast.RShift: operator.rshift,
    ast.BitAnd: operator.and_, ast.BitOr: operator.or_, ast.BitXor: operator.xor,
}


def number(token, symbols):
    """Evaluate integer constants/label expressions without executing Python."""
    token = token.strip()
    if token in symbols:
        return symbols[token]
    try:
        digits = token.lstrip("+-")
        return int(token, 0 if digits.lower().startswith(("0x", "0b")) else 10)
    except ValueError:
        pass

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node, ast.Name):
            if node.id not in symbols:
                raise ValueError(f"undefined symbol {node.id!r}")
            return symbols[node.id]
        if isinstance(node, ast.UnaryOp):
            value = visit(node.operand)
            if isinstance(node.op, ast.USub):
                return -value
            if isinstance(node.op, ast.UAdd):
                return value
            if isinstance(node.op, ast.Invert):
                return ~value
        if isinstance(node, ast.BinOp) and type(node.op) in EXPRESSION_OPERATORS:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, (ast.LShift, ast.RShift)) and not 0 <= right <= 63:
                raise ValueError("shift count in expression is outside 0..63")
            return EXPRESSION_OPERATORS[type(node.op)](left, right)
        raise ValueError(f"unsupported integer expression {token!r}")

    try:
        return visit(ast.parse(token, mode="eval").body)
    except SyntaxError:
        raise ValueError(f"invalid number or expression {token!r}") from None


def checked(value, minimum, maximum, field):
    if not minimum <= value <= maximum:
        raise ValueError(f"{field} {value} is outside {minimum}..{maximum}")
    return value


def register(token):
    match = re.fullmatch(REGISTER, token, re.IGNORECASE)
    if match is None:
        raise ValueError(f"expected register R0..R7, got {token!r}")
    return int(match[1])


def encode(instruction, symbols):
    mnemonic, *tail = instruction.split(maxsplit=1)
    mnemonic = mnemonic.upper()
    if mnemonic not in OPCODES:
        raise ValueError(f"unknown instruction {mnemonic!r}")
    opcode, fields = OPCODES[mnemonic]
    operands = [operand.strip() for operand in tail[0].split(",")] if tail else []
    if len(operands) != len(fields):
        raise ValueError(f"{mnemonic} expects {len(fields)} operands")

    word = opcode << 19
    for index, (field, token) in enumerate(zip(fields, operands)):
        if field == "reg":
            word |= register(token) << (16 - index * 3)
        elif field == "imm":
            word |= checked(number(token, symbols), -32768, 65535, "immediate") & 0xFFFF
        elif field == "target":
            word |= checked(number(token, symbols), 0, 0x1FFF, "ROM target")
        else:
            match = MEMORY.fullmatch(token)
            if match is None:
                raise ValueError(f"expected [register +/- offset], got {token!r}")
            base, sign, displacement = match.groups()
            offset = number(displacement, symbols) if displacement is not None else 0
            if sign == "-":
                offset = -offset
            word |= register(base) << 13
            word |= checked(offset, -4096, 4095, "memory offset") & 0x1FFF
    return word


def assemble(source):
    symbols = {}
    instructions = []
    for line_number, line in enumerate(source.splitlines(), start=1):
        line = re.split(r";|//|#", line, maxsplit=1)[0].strip()
        try:
            label = re.match(rf"^({IDENTIFIER})\s*:", line)
            if label:
                name = label[1]
                if name in symbols:
                    raise ValueError(f"duplicate symbol {name!r}")
                symbols[name] = len(instructions)
                line = line[label.end():].strip()
            if not line:
                continue
            if line.split(maxsplit=1)[0].lower() == ".equ":
                constant = re.fullmatch(rf"\.equ\s+({IDENTIFIER})\s*,\s*(.+)", line,
                                        re.IGNORECASE)
                if constant is None:
                    raise ValueError("expected .equ NAME, value")
                name, value = constant.groups()
                if name in symbols:
                    raise ValueError(f"duplicate symbol {name!r}")
                symbols[name] = number(value, symbols)
            else:
                if len(instructions) == ROM_WORDS:
                    raise ValueError(f"program exceeds {ROM_WORDS} ROM words")
                instructions.append((line_number, line))
        except ValueError as error:
            raise ValueError(f"{line_number}: {error}") from None

    if not instructions:
        raise ValueError("no instructions")
    words = []
    for line_number, instruction in instructions:
        try:
            words.append(encode(instruction, symbols))
        except ValueError as error:
            raise ValueError(f"{line_number}: {error}") from None
    return words


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        words = assemble(args.source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{args.source}:{error}\n")
    try:
        args.output.write_text("@0000\n" + "".join(f"{word:024b}\n" for word in words),
                               encoding="ascii")
    except OSError as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
