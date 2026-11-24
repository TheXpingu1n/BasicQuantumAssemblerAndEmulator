from dataclasses import dataclass
from typing import List, Dict, Any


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

    def tokenize(self, source_code: str) -> List[tuple]:
        """Strip '//' comments and blank lines; return list of (line_num, clean_line)."""
        pass

    def parse(self, source_code: str) -> List[Instruction]:
        """Entry point: parse and validate source code into a structured instruction list."""
        pass

    def _parse_block(self, lines: List[tuple], start_idx: int, stop_on_brace: bool) -> tuple:
        """Recursively parse nested control blocks such as WHILE { ... }."""
        pass

    def _parse_single_command(self, line: str, line_num: int) -> Instruction:
        """
        Parse a single instruction, update symbol tables, and enforce rules:
        - Reject COPY instructions (No-Cloning Theorem).
        - Validate SELECT bounds (offset + count <= parent_size).
        - Enforce dimensionality match (2^k x 2^k) between operator and target in APPLY.
        - Ensure registers, matrices, and classical variables are declared before use.
        """
        pass

    def _resolve_matrix_dim(self, name: str, line_num: int) -> int:
        """Return dimension for stored matrices or dynamic gates like I_n and R(theta)."""
        pass