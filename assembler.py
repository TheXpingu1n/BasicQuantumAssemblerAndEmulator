from dataclasses import dataclass
from typing import List, Dict, Any
from unittest import case


@dataclass
class Instruction:
    opcode: str               # INITIALIZE, SELECT, TENSOR, CONCAT, INVERSE, APPLY, MEASURE, IF, WHILE
    args: Dict[str, Any]      # Parsed operands and metadata
    line_num: int


class QuantumAssembler:
    def __init__(self):
        # Symbol tables for semantic validation
        self.registers: Dict[str, int] = {}         # reg_name -> num_qubits
        self.subregisters: Dict[str, tuple] = {}    # sub_name -> (parent_reg, offset, count)
        self.matrices: Dict[str, int] = {           # matrix_name -> dimension (2^k)
            "H": 2, "CNOT": 4, "I2": 2, "I4": 4, "I8": 8
        }
        self.classical_vars: set = set()            # RES identifiers populated by MEASURE

    def tokenize(self, source_code: str) -> list:
        """Strip '//' comments and blank lines; return list of (line_num, clean_line)."""
        lines = []
        for line_num, raw in enumerate(source_code.splitlines(), start=1):
            clean = raw.split("//")[0].strip()
            if clean:
                lines.append((line_num, clean.split()))
        return lines

    def parse(self, source_code: str) -> list:
        """Entry point: parse and validate source code into a structured instruction list."""
        instructions = []

        for line_num, tokens in self.tokenize(source_code):
            op = tokens[0]

            match op:
                case "INITIALIZE":
                    
                    pass
                case _:
                    raise SyntaxError(f"Line {line_num}: Unknown instruction '{op}'")

        return instructions
