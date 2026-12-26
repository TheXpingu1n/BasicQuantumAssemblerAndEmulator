from dataclasses import dataclass
import math
from typing import List, Dict, Any
import re


@dataclass
class Instruction:
    opcode: str               # INITIALIZE, SELECT, TENSOR, CONCAT, INVERSE, APPLY, MEASURE, IF, WHILE
    args: Dict[str, Any]      # Parsed operands and metadata
    line_num: int


class QuantumAssembler:
    RESERVED_KEYWORDS = {
        "INITIALIZE", "SELECT", "TENSOR", "CONCAT", "INVERSE",
        "APPLY", "MEASURE", "IF", "THEN", "ELSE", "WHILE", "DO", "COPY",
        "ENDWHILE", "H", "X", "Y", "Z", "CNOT", "SWAP"
    }
    def __init__(self):
        # Symbol tables for semantic validation
        self.registers: Dict[str, int] = {}         # reg_name -> num_qubits
        self.subregisters: Dict[str, tuple] = {}    # sub_name -> (parent_reg, offset, count)
        self.matrices: Dict[str, int] = {           # matrix_name -> dimension (2^k)
            "H": 2, "X": 2, "Y": 2, "Z": 2,
            "CNOT": 4, "SWAP": 4,
            "I2": 2, "I4": 4, "I8": 8
        }
        self.classical_vars: set = set()            # RES identifiers populated by MEASURE

    def tokenize(self, source_code: str) -> list:
        """Strip '//' comments and blank lines; normalize '=' and remove spaces inside R(...)."""
        lines = []
        for line_num, raw in enumerate(source_code.splitlines(), start=1):
            clean = raw.split("//")[0].strip()
            if clean:
                # Remove spaces inside parentheses: R( 1/4 * pi ) -> R(1/4*pi)
                clean = re.sub(r'\(\s*([^)]*?)\s*\)', lambda m: f"({m.group(1).replace(' ', '')})", clean)
                # Normalize comparison operators: RES=1 -> RES = 1
                clean = clean.replace("!=", " != ").replace("==", " == ")
                clean = re.sub(r'(?<![=!])=(?!=)', ' = ', clean)
                lines.append((line_num, clean.split()))
        return lines

    def parse(self, source_code: str) -> list:
        self.__init__() # start every program with clean symbol tables
        lines = self.tokenize(source_code)
        instructions, _ = self._parse_lines(lines, 0)
        return instructions

    def _parse_lines(self, lines, index: int, while_line_num: int = 0):
        instructions = []
        while index < len(lines):
            line_num, tokens = lines[index]
            if tokens[0].upper() == "ENDWHILE":
                if len(tokens) != 1:
                    raise SyntaxError(f"Line {line_num}: ENDWHILE takes no arguments.")
                if not while_line_num:
                    raise SyntaxError(f"Line {line_num}: ENDWHILE without a matching WHILE.")
                return instructions, index + 1

            if (tokens[0].upper() == "WHILE" and len(tokens) == 5
                    and tokens[4].upper() == "DO"):
                instruction, index = self._parse_while_block(lines, index)
            else:
                instruction = self._parse_instruction(tokens, line_num)
                index += 1
            instructions.append(instruction)

        if while_line_num:
            raise SyntaxError(f"Line {while_line_num}: WHILE block is missing ENDWHILE.")
        return instructions, index

    def _parse_while_block(self, lines, index: int):
        line_num, tokens = lines[index]
        condition = self._parse_while_condition(tokens, line_num)
        body, next_index = self._parse_lines(lines, index + 1, line_num)
        if not body:
            raise SyntaxError(f"Line {line_num}: WHILE block must contain at least one instruction.")

        return Instruction(
            opcode="WHILE",
            args={**condition, "body_instr": body},
            line_num=line_num,
        ), next_index

    def _parse_while_condition(self, tokens: List[str], line_num: int) -> Dict[str, str]:
        upper_tokens = [t.upper() for t in tokens]
        if "DO" not in upper_tokens:
            raise SyntaxError(f"Line {line_num}: WHILE statement requires 'DO'.")

        do_idx = upper_tokens.index("DO")
        if do_idx != 4 or tokens[2] not in ("=", "==", "!="):
            raise SyntaxError(f"Line {line_num}: Invalid WHILE condition syntax. Expected 'WHILE RES = VALUE DO ...'.")

        res_var, cond_val = tokens[1], tokens[3]
        if res_var not in self.classical_vars:
            raise SyntaxError(f"Line {line_num}: Classical variable '{res_var}' used before MEASURE.")

        clean_val = cond_val[1:-1] if (cond_val.startswith("[") and cond_val.endswith("]")) else cond_val
        if not clean_val or any(c not in "01" for c in clean_val):
            raise ValueError(f"Line {line_num}: Condition value '{cond_val}' must be a valid bitstring.")

        return {"var": res_var, "op": tokens[2], "value": clean_val}

    def _parse_instruction(self, tokens: List[str], line_num: int) -> Instruction:
        if not tokens:
            raise SyntaxError(f"Line {line_num}: Empty instruction.")

        # 1. Check No-Cloning constraint
        if tokens[0].upper() == "COPY":
            raise SyntaxError(f"Line {line_num}: COPY is forbidden (No-Cloning Theorem).")

        # 2. Detect infix matrix combinators: U TENSOR U1 U2
        if len(tokens) > 1 and tokens[1].upper() in ("TENSOR", "CONCAT", "INVERSE"):
            op = tokens[1].upper()
        else:
            op = tokens[0].upper()

        if op == "INITIALIZER":
            op = "INITIALIZE"

        match op:
            case "INITIALIZE":
                if len(tokens) > 3:
                    raise SyntaxError(f"Line {line_num}: Too many arguments for INITIALIZE.")
                if len(tokens) == 1:
                    raise SyntaxError(f"Line {line_num}: Too few arguments for INITIALIZE.")

                reg_name = self.validate_identifier(tokens[1], line_num)

                if reg_name in self.registers or reg_name in self.subregisters or reg_name in self.classical_vars:
                    raise ValueError(f"Line {line_num}: '{reg_name}' is already in use; choose a different name.")

                if len(tokens) == 2:
                        qubits, state = 8, "0" * 8
                else:
                    arg = tokens[2]
                    clean_bits = arg[1:-1] if (arg.startswith("[") and arg.endswith("]")) else arg

                    if re.fullmatch(r"\[[01]+\]", arg):
                        clean_bits = arg[1:-1]
                        qubits = len(clean_bits)
                        state = clean_bits
                    elif re.fullmatch(r"[0-9]+", arg) and int(arg) > 0:
                        qubits = int(arg)
                        state = "0" * qubits
                    else:
                        raise SyntaxError(f"Line {line_num}: Invalid argument for INITIALIZE: '{arg}'")

                self.registers[reg_name] = qubits
                return Instruction(
                        opcode="INITIALIZE",
                        args={"register": reg_name, "qubits": qubits, "state": state},
                        line_num=line_num)

            case "SELECT":
                if len(tokens) != 5:
                    raise SyntaxError(f"Line {line_num}: SELECT requires exactly 4 arguments.")

                s = self.validate_identifier(tokens[1], line_num)  # New subregister name
                r = self.validate_identifier(tokens[2], line_num)  # Source register or subregister

                if s in self.registers or s in self.classical_vars:
                    raise ValueError(f"Line {line_num}: '{s}' is already in use; choose a different name.")

                if not re.fullmatch(r"[0-9]+", tokens[3]):
                    raise SyntaxError(f"Line {line_num}: OFFSET must be a non-negative integer.")
                if not re.fullmatch(r"[0-9]+", tokens[4]) or int(tokens[4]) <= 0:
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

                return Instruction(
                    opcode="SELECT",
                    args={"subregister": s, "parent": parent_reg, "offset": base_offset + offset, "numqubits": numqubits},
                    line_num=line_num)
            case "TENSOR":
                if len(tokens) != 4:
                    raise SyntaxError(f"Line {line_num}: TENSOR requires exactly 3 arguments.")
                # U TENSOR U1 U2 Calculates the tensor product of two matrices

                u = self.validate_identifier(tokens[0], line_num)
                dim1 = self._get_matrix_dim(tokens[2], line_num)
                dim2 = self._get_matrix_dim(tokens[3], line_num)


                self.matrices[u] = dim1 * dim2
                return Instruction(
                    opcode="TENSOR",
                    args={"result": u, "matrix1": tokens[2], "matrix2": tokens[3]},
                    line_num=line_num)
            case "CONCAT":
                if len(tokens) != 4:
                    raise SyntaxError(f"Line {line_num}: CONCAT requires exactly 3 arguments.")
                # U CONCAT U1 U2 Calculates the sequential composite operator 
                # U = U2 * U1
                u = self.validate_identifier(tokens[0], line_num)

                dim1 = self._get_matrix_dim(tokens[2], line_num)
                dim2 = self._get_matrix_dim(tokens[3], line_num)

                if dim1 != dim2:
                    raise ValueError(f"Line {line_num}: Matrix dimensions must match for CONCAT.")

                self.matrices[u] = dim2

                return Instruction(
                    opcode="CONCAT",
                    args={"result": u, "matrix1": tokens[3], "matrix2": tokens[2]},
                    line_num=line_num)
            case "INVERSE":
                # U INVERSE U1
                if len(tokens) != 3:
                    raise SyntaxError(f"Line {line_num}: INVERSE requires exactly 2 arguments.")
                
                u1_dim = self._get_matrix_dim(tokens[2], line_num)  # Validate U1 exists
                u = self.validate_identifier(tokens[0], line_num)
                self.matrices[u] = u1_dim  # The inverse has the same dimension as the original matrix
                return Instruction(
                    opcode="INVERSE",
                    args={"result": u, "matrix": tokens[2]},
                    line_num=line_num)
            case "APPLY": # APPLY U R
                if len(tokens) != 3:
                    raise SyntaxError(f"Line {line_num}: APPLY requires syntax 'APPLY U R'.")
                u_dim = self._get_matrix_dim(tokens[1], line_num)
                r = tokens[2]

                if r in self.registers:
                    target_qubits = self.registers[r]
                elif r in self.subregisters:
                    target_qubits = self.subregisters[r][2]
                else:
                    raise SyntaxError(f"Line {line_num}: Register '{r}' is not initialized.")

                if u_dim != 2 ** target_qubits:
                    raise ValueError(
                        f"Line {line_num}: Matrix dimension ({u_dim}x{u_dim}) does not match "
                        f"'{r}' ({target_qubits} qubits -> {2 ** target_qubits}x{2 ** target_qubits})."
                    )

                return Instruction(
                    opcode="APPLY",
                    args={"matrix": tokens[1], "register": r},
                    line_num=line_num)
            case "MEASURE":
                # MEASURE R RES
                if len(tokens) != 3:
                    raise SyntaxError(f"Line {line_num}: MEASURE requires syntax 'MEASURE R RES'.")
                r = tokens[1]
                res = self.validate_identifier(tokens[2], line_num)

                if res in self.registers or res in self.subregisters:
                    raise ValueError(f"Line {line_num}: '{res}' is already used as a register name.")

                if r not in self.registers and r not in self.subregisters:
                    raise SyntaxError(f"Line {line_num}: Register '{r}' is not initialized.")
                self.classical_vars.add(res)
                return Instruction(
                    opcode="MEASURE",
                    args={"register": r, "result": res},
                    line_num=line_num)         
            case "IF":
                # Syntax: IF RES = VALUE THEN <instr1> [ELSE <instr2>]
                upper_tokens = [t.upper() for t in tokens]
                if "THEN" not in upper_tokens:
                    raise SyntaxError(f"Line {line_num}: IF statement requires 'THEN'.")

                then_idx = upper_tokens.index("THEN")
                # Header before THEN must be: ['IF', 'RES', '=', 'VALUE'] -> 4 tokens
                if then_idx != 4 or tokens[2] not in ("=", "=="):
                    raise SyntaxError(f"Line {line_num}: Invalid IF condition syntax. Expected 'IF RES = VALUE THEN ...'.")

                res_var, cond_val = tokens[1], tokens[3]
                if res_var not in self.classical_vars:
                    raise SyntaxError(f"Line {line_num}: Classical variable '{res_var}' used before MEASURE.")

                # Validate condition value (e.g. '01' or '[01]')
                clean_val = cond_val[1:-1] if (cond_val.startswith("[") and cond_val.endswith("]")) else cond_val
                if not clean_val or any(c not in "01" for c in clean_val):
                    raise ValueError(f"Line {line_num}: Condition value '{cond_val}' must be a valid bitstring.")

                # Split branches at ELSE (if present) using upper_tokens
                after_then = tokens[then_idx + 1:]
                after_then_upper = upper_tokens[then_idx + 1:]
                if not after_then:
                    raise SyntaxError(f"Line {line_num}: Missing instruction after 'THEN'.")

                if "ELSE" in after_then_upper:
                    else_idx = after_then_upper.index("ELSE")
                    then_tokens = after_then[:else_idx]
                    else_tokens = after_then[else_idx + 1:]
                    if not then_tokens or not else_tokens:
                        raise SyntaxError(f"Line {line_num}: Both THEN and ELSE branches must contain an instruction.")
                    then_instr = self._parse_instruction(then_tokens, line_num)
                    else_instr = self._parse_instruction(else_tokens, line_num)
                else:
                    then_instr = self._parse_instruction(after_then, line_num)
                    else_instr = None

                return Instruction(
                    opcode="IF",
                    args={
                        "var": res_var,
                        "value": clean_val,
                        "then_instr": then_instr,
                        "else_instr": else_instr
                    },
                    line_num=line_num
                )

            case "WHILE":
                # Syntax: WHILE RES = VALUE DO <instr>
                condition = self._parse_while_condition(tokens, line_num)
                body_tokens = tokens[5:]
                if not body_tokens:
                    raise SyntaxError(f"Line {line_num}: Missing instruction after 'DO'.")

                body_instr = self._parse_instruction(body_tokens, line_num)

                return Instruction(
                    opcode="WHILE",
                    args={**condition, "body_instr": body_instr},
                    line_num=line_num
                )
            case _:
                raise SyntaxError(f"Line {line_num}: Unknown instruction '{op}'.")

    def _get_matrix_dim(self, name: str, line_num: int) -> int:
        # 1. Check if stored in self.matrices (built-in or user-defined)
        if name in self.matrices:
            return self.matrices[name]

        # 2. Check Phase Shift gate: R(theta) -> always 2x2
        if name.startswith("R(") and name.endswith(")"):
            self._parse_angle(name[2:-1], line_num)  # Validates angle at compile time
            return 2

        # 3. Check dynamic Identity matrix: I16, I32, I_8, ...
        if name.startswith("I"):
            num_part = name[1:].lstrip("_")
            if re.fullmatch(r"[0-9]+", num_part):
                dim = int(num_part)
                # Verify dim is a power of 2 (2, 4, 8, 16, ...)
                if dim >= 2 and (dim & (dim - 1)) == 0:
                    return dim
                raise ValueError(f"Line {line_num}: Identity dimension '{dim}' must be a power of 2.")
        raise ValueError(f"Line {line_num}: Unknown matrix or gate '{name}'.")
    
    @classmethod
    def validate_identifier(cls, s: str, line_num: int = 0) -> str:
        prefix = f"Line {line_num}: " if line_num else ""

        if not s:
            raise ValueError(f"{prefix}Identifier cannot be empty.")

        first = s[0]
        if not (('a' <= first <= 'z') or ('A' <= first <= 'Z') or first == '_'):
            raise ValueError(f"{prefix}Invalid identifier '{s}': must start with an ASCII letter or '_'.")

        for ch in s[1:]:
            if not (('a' <= ch <= 'z') or ('A' <= ch <= 'Z') or ('0' <= ch <= '9') or ch == '_'):
                raise ValueError(f"{prefix}Invalid identifier '{s}': contains invalid character '{ch}'.")

        if re.fullmatch(r"[iI]_?[0-9]+", s):
            raise ValueError(f"{prefix}Invalid identifier '{s}': names like I2, I4, I8 are identity gates.")

        if s.upper() in cls.RESERVED_KEYWORDS:
            raise ValueError(f"{prefix}Invalid identifier '{s}': cannot use a reserved keyword or built-in gate name.")

        return s

    @staticmethod
    def _parse_angle(expr: str, line_num: int) -> float:
        s = expr.replace(" ", "").lower()
        if not s:
            raise ValueError(f"Line {line_num}: Angle inside R(...) cannot be empty.")

        # Handle trailing 'pi' attached without '*': e.g., '1/4pi' -> '1/4*pi'
        s = re.sub(r"(?<=[0-9.])pi", "*pi", s)

        try:
            result = 1.0
            for factor in s.split("*"):
                if not factor:
                    raise ValueError
                if "/" in factor:
                    parts = factor.split("/")
                    if len(parts) != 2:
                        raise ValueError
                    num = math.pi if parts[0] == "pi" else (-math.pi if parts[0] == "-pi" else float(parts[0]))
                    den = math.pi if parts[1] == "pi" else (-math.pi if parts[1] == "-pi" else float(parts[1]))
                    if den == 0:
                        raise ValueError
                    result *= num / den
                else:
                    val = math.pi if factor == "pi" else (-math.pi if factor == "-pi" else float(factor))
                    result *= val

            if not math.isfinite(result):
                raise ValueError(f"Line {line_num}: Invalid angle expression 'R({expr})'.")
            return result
        except ValueError:
            raise ValueError(f"Line {line_num}: Invalid angle expression 'R({expr})'.")
