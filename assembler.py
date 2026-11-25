from dataclasses import dataclass
from typing import List, Dict, Any
import re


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
        instructions = []

        for line_num, tokens in self.tokenize(source_code):
            # 1. Check No-Cloning constraint
            if tokens[0] == "COPY":
                raise SyntaxError(f"Line {line_num}: COPY is forbidden (No-Cloning Theorem).")

            # 2. Detect infix matrix combinators: U TENSOR U1 U2
            if len(tokens) > 1 and tokens[1] in ("TENSOR", "CONCAT", "INVERSE"):
                op = tokens[1]
            else:
                op = tokens[0]

            match op.upper():
                case "INITIALIZE":
                    if len(tokens) > 3:
                        raise SyntaxError(f"Line {line_num}: Too many arguments for INITIALIZE.")
                    if len(tokens) == 1:
                        raise SyntaxError(f"Line {line_num}: Too few arguments for INITIALIZE.")

                    reg_name = self.validate_identifier(tokens[1])

                    if len(tokens) == 2:
                        qubits, state = 8, "0" * 8
                    else:
                        arg = tokens[2]
                        clean_bits = arg[1:-1] if (arg.startswith("[") and arg.endswith("]")) else arg

                        if re.fullmatch(r"[01]+", clean_bits) and (arg.startswith("[") or len(clean_bits) > 1):
                            qubits = len(clean_bits)
                            state = clean_bits
                        elif arg.isdigit() and int(arg) > 0:
                            qubits = int(arg)
                            state = "0" * qubits
                        else:
                            raise SyntaxError(f"Line {line_num}: Invalid argument for INITIALIZE: '{arg}'")

                    self.registers[reg_name] = qubits
                    instructions.append(Instruction(
                        opcode="INITIALIZE",
                        args={"register": reg_name, "qubits": qubits, "state": state},
                        line_num=line_num
                    ))

                case "SELECT":
                    if len(tokens) != 5:
                        raise SyntaxError(f"Line {line_num}: SELECT requires exactly 4 arguments.")

                    s = self.validate_identifier(tokens[1])  # New subregister name
                    r = self.validate_identifier(tokens[2])  # Source register or subregister

                    if not tokens[3].isdigit():
                        raise SyntaxError(f"Line {line_num}: OFFSET must be a non-negative integer.")
                    if not tokens[4].isdigit() or int(tokens[4]) <= 0:
                        raise SyntaxError(f"Line {line_num}: NUMQUBITS must be a positive integer.")

                    offset = int(tokens[3])
                    numqubits = int(tokens[4])

                    # Check if source 'r' exists in registers or subregisters (supports iterative slicing)
                    if r in self.registers:
                        parent_reg, base_offset, source_size = r, 0, self.registers[r]
                    elif r in self.subregisters:
                        parent_reg, base_offset, source_size = self.subregisters[r]
                    else:
                        raise SyntaxError(f"Line {line_num}: Source '{r}' is not initialized.")

                    if offset + numqubits > source_size:
                        raise SyntaxError(f"Line {line_num}: SELECT range [{offset}:{offset+numqubits}] exceeds '{r}' size ({source_size}).")

                    # Store subregister mapping relative to the root parent register
                    self.subregisters[s] = (parent_reg, base_offset + offset, numqubits)

                    instructions.append(Instruction(
                        opcode="SELECT",
                        args={"subregister": s, "parent": parent_reg, "offset": base_offset + offset, "numqubits": numqubits},
                        line_num=line_num
                    ))
                case "TENSOR":
                    pass  # Placeholder for TENSOR parsing logic
                case "CONCAT":
                    pass  # Placeholder for CONCAT parsing logic
                case "INVERSE":
                    pass  # Placeholder for INVERSE parsing logic
                case "APPLY":
                    pass  # Placeholder for APPLY parsing logic
                case "MEASURE":
                    pass  # Placeholder for MEASURE parsing logic
                case "IF":
                    pass  # Placeholder for IF parsing logic
                case "WHILE":
                    pass  # Placeholder for WHILE parsing logic
                case _:
                    raise SyntaxError(f"Line {line_num}: Unknown instruction '{op}'")

        return instructions

    @staticmethod
    def validate_identifier(s: str) -> str:
        if not s.isidentifier():
            raise ValueError(f"Invalid identifier '{s}'.")
        return s