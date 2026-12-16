"""Assembler features and rejected malformed programs from the coursework spec."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from assembler import assemble


class AssemblerTests(unittest.TestCase):
    def test_forward_label_and_comments(self):
        self.assertEqual(assemble('''
            jump done  ; forward reference
            # empty comment
            ldi r1, 10 // decimal constant
            done: HALT
        '''), [(13 << 19) | 2, (9 << 19) | (1 << 16) | 10, 30 << 19])

    def test_constant_and_address_expressions(self):
        self.assertEqual(assemble('''
            .equ BASE, 0xF000
            .equ RESULT, (1 << 1)
            LDI R1, BASE | RESULT
            LOAD R2, [R1 - (RESULT + 1)]
            JUMP end - 1
            end: HALT
        '''), [(9 << 19) | (1 << 16) | 0xF002,
               (10 << 19) | (2 << 16) | (1 << 13) | 0x1FFD,
               (13 << 19) | 2, 30 << 19])

    def test_invalid_programs(self):
        for source in ('LDI R8, 1', 'JUMP missing', 'a: NOP\na: HALT',
                       'LDI R1, 65536', 'LOAD R1, [R0 - 4097]',
                       'JUMP -1', 'ADD R1, R2', 'UNKNOWN',
                       'LDI R1, __import__("os")', 'LDI R1, 1 << -1'):
            with self.subTest(source=source), self.assertRaises(ValueError):
                assemble(source)

    def test_rom_limit(self):
        with self.assertRaises(ValueError):
            assemble('NOP\n' * 1025)


if __name__ == '__main__':
    unittest.main()
