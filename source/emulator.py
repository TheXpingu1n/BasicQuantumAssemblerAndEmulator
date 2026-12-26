import numpy as np
import re
from assembler import Instruction, QuantumAssembler
from typing import Dict, List


SHOW_CUTOFF = 5e-5 # amplitudes smaller than this are not printed
UNITARY_TOLERANCE = 1e-8


class EmulatorError(Exception):
    """Anything that goes wrong while running a program (shown to the user as-is)"""

    def __init__(self, message: str, line_num: int = 0):
        self.line_num = line_num
        prefix = f"Line {line_num}: " if line_num else ""
        super().__init__(prefix + message)


# Printing helpers
def _number(x: float) -> str:
    """0.5000 -> '0.5', 1.0 -> '1', -0.0 -> '0'."""
    text = f"{x:.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _ket_sum(vec: np.ndarray, num_qubits: int) -> str:
    """Turn a state vector into text like '0.5|00>+0.5|01>-0.5|10>+0.5|11>'."""
    pieces = []
    for index, amp in enumerate(vec):
        if abs(amp) < SHOW_CUTOFF:
            continue

        ket = "|" + format(index, f"0{num_qubits}b") + ">"
        re_part, im_part = amp.real, amp.imag

        if abs(im_part) < SHOW_CUTOFF: # real amplitude
            negative = re_part < 0
            size = _number(abs(re_part))
            coefficient = "" if size == "1" else size
        elif abs(re_part) < SHOW_CUTOFF: # purely imaginary amplitude
            negative = im_part < 0
            size = _number(abs(im_part))
            coefficient = "i" if size == "1" else size + "i"
        else: # general complex amplitude
            negative = False
            sign = "+" if im_part >= 0 else "-"
            coefficient = f"({_number(re_part)}{sign}{_number(abs(im_part))}i)"

        if not pieces:
            sign_text = "-" if negative else ""
        else:
            sign_text = "-" if negative else "+"
        pieces.append(sign_text + coefficient + ket)

    return "".join(pieces) if pieces else "0"



def result_label(var_name: str) -> str:
    """The sample output prints the variable RES as 'Res'"""
    return var_name.capitalize()


# the emulator
class QuantumEmulator:
    def __init__(self, seed: int = None, max_loop_iterations: int = 10_000,
                 max_qubits: int = 20, max_matrix_dim: int = 1024):
        self.rng = np.random.default_rng(seed)
        self.max_loop_iterations = max_loop_iterations
        self.max_qubits = max_qubits            # largest register we are willing to create
        self.max_matrix_dim = max_matrix_dim    # largest gate matrix we are willing to build

        self.state_vectors: Dict[str, np.ndarray] = {}    # reg_name -> complex vector of size 2^N
        self.reg_sizes: Dict[str, int] = {}               # reg_name -> N
        self.subregisters: Dict[str, tuple] = {}          # sub_name -> (parent_reg, offset, count)
        self.classical_memory: Dict[str, str] = {}        # res_var -> bitstring (e.g. "01")
        self.matrices: Dict[str, np.ndarray] = {}         # Base and composite unitary matrices

        self._handlers = {
            "INITIALIZE": self._do_initialize,
            "SELECT": self._do_select,
            "TENSOR": self._do_tensor,
            "CONCAT": self._do_concat,
            "INVERSE": self._do_inverse,
            "APPLY": self._do_apply,
            "MEASURE": self._do_measure,
            "IF": self._do_if,
            "WHILE": self._do_while,
        }

        self._init_base_gates()

    # Gates
    def _init_base_gates(self):
        """Initialize base primitive matrices: H, X, Y, Z, CNOT, SWAP, I2, I4, I8"""
        s = 1 / np.sqrt(2)
        self.matrices = {
            "H": np.array([[s, s],
                           [s, -s]], dtype=complex),
            "X": np.array([[0, 1], 
                           [1, 0]], dtype=complex),
            "Y": np.array([[0, -1j], 
                           [1j, 0]], dtype=complex),
            "Z": np.array([[1, 0], 
                           [0, -1]], dtype=complex),
            
            "CNOT": np.array([[1, 0, 0, 0],
                              [0, 1, 0, 0],
                              [0, 0, 0, 1],
                              [0, 0, 1, 0]], dtype=complex),
             "SWAP": np.array([[1, 0, 0, 0],
                               [0, 0, 1, 0],
                               [0, 1, 0, 0],
                               [0, 0, 0, 1]], dtype=complex),
            "I2": np.eye(2, dtype=complex),
            "I4": np.eye(4, dtype=complex),
            "I8": np.eye(8, dtype=complex),
            }

    def _get_matrix(self, name: str, line_num: int = 0) -> np.ndarray:
        """Retrieve a stored matrix or construct dynamic R(theta) / I_n on demand"""
        
        if name in self.matrices:
            return self.matrices[name]

        if name.startswith("R(") and name.endswith(")"):
            try:
                theta = QuantumAssembler._parse_angle(name[2:-1], line_num)
            except ValueError:
                raise EmulatorError(f"Could not read the angle in '{name}'", line_num)
            
            return np.array([[1, 0], [0, np.exp(1j * theta)]], dtype=complex)


        identity = re.fullmatch(r"I_?(\d+)", name)
        if identity:
            dim = int(identity.group(1))
            if dim < 2 or dim & (dim - 1):
                raise EmulatorError(f"Identity size in '{name}' must be a power of 2", line_num)
            self._check_matrix_size(dim, name, line_num)
            
            return np.eye(dim, dtype=complex)
        
        raise EmulatorError(f"Unknown gate or matrix '{name}'", line_num)


    def _check_matrix_size(self, dim: int, name: str, line_num: int):
        if dim > self.max_matrix_dim:
            raise EmulatorError(f"Matrix '{name}' would be {dim}x{dim}, which is bigger than the "
                f"{self.max_matrix_dim}x{self.max_matrix_dim} limit. Apply smaller gates "
                f"to slices of the register instead", line_num)


    def _verify_unitary(self, U: np.ndarray, name: str, line_num: int):
        """Verify unitarity condition (U @ U† == I) prior to executing APPLY"""

        if not np.allclose(U @ (U.conj().T), np.eye(len(U)), atol=UNITARY_TOLERANCE):
            raise EmulatorError(f"Matrix '{name}' is not unitary", line_num)

    
    # Running a program
    def execute(self, instructions: List[Instruction]):
        for instr in instructions:
            self._run(instr)

    def _run(self, instr: Instruction):
        handler = self._handlers.get(instr.opcode)
        if handler is None:
            raise EmulatorError(f"Unknown instruction '{instr.opcode}'", instr.line_num)
        handler(instr.args, instr.line_num)

    # instruction handlers
    def _do_initialize(self, args, line_num):
        name, n, bits = args["register"], args["qubits"], args["state"]

        if n > self.max_qubits:
            raise EmulatorError(f"Register '{name}' needs {n} qubits, but the limit is {self.max_qubits}", line_num)
        if len(bits) != n:
            raise EmulatorError(f"Initial state '{bits}' does not have {n} bits", line_num)

        vec = np.zeros(2 ** n, dtype=complex)
        vec[int(bits, 2)] = 1
        self.state_vectors[name] = vec
        self.reg_sizes[name] = n

        # If this name was used before, slices of the old register are meaningless now
        self.subregisters = {s: info for s, info in self.subregisters.items() if info[0] != name}

        self._print_state(name)

    def _do_select(self, args, line_num):
        sub, parent = args["subregister"], args["parent"]
        offset, count = args["offset"], args["numqubits"]

        if parent not in self.reg_sizes:
            raise EmulatorError(f"Register '{parent}' has not been initialized", line_num)
        if offset < 0 or count < 1 or offset + count > self.reg_sizes[parent]:
            raise EmulatorError(f"Cannot select {count} qubit(s) from position {offset} of '{parent}' "
                f"({self.reg_sizes[parent]} qubits)", line_num)

        self.subregisters[sub] = (parent, offset, count)
        self._print_state(sub)

    def _do_tensor(self, args, line_num):
        m1 = self._get_matrix(args["matrix1"], line_num)
        m2 = self._get_matrix(args["matrix2"], line_num)

        self._check_matrix_size(len(m1) * len(m2), args["result"], line_num)
        self.matrices[args["result"]] = np.kron(m1, m2)

    def _do_concat(self, args, line_num):
        m1 = self._get_matrix(args["matrix1"], line_num)
        m2 = self._get_matrix(args["matrix2"], line_num)

        if m1.shape != m2.shape:
            raise EmulatorError(f"Cannot CONCAT '{args['matrix1']}' ({len(m1)}x{len(m1)}) with "
                f"'{args['matrix2']}' ({len(m2)}x{len(m2)}): sizes differ", line_num)

        self.matrices[args["result"]] = m1 @ m2

    def _do_inverse(self, args, line_num):
        m = self._get_matrix(args["matrix"], line_num)
        self.matrices[args["result"]] = m.conj().T

    def _do_apply(self, args, line_num):
        gate_name, target = args["matrix"], args["register"]

        U = self._get_matrix(gate_name, line_num)
        parent, offset, count = self._resolve(target, line_num)

        needed = 2 ** count
        if U.shape != (needed, needed):
            raise EmulatorError(f"Gate '{gate_name}' is {len(U)}x{len(U)}, but '{target}' has {count} qubit(s) "
                f"and needs a {needed}x{needed} gate", line_num)

        self._verify_unitary(U, gate_name, line_num)

        self._apply_to_slice(U, parent, offset, count)
        self._print_after_change(target)

    def _do_measure(self, args, line_num):
        target, res_var = args["register"], args["result"]
        self._resolve(target, line_num) # make sure the target exists

        bits = self._measure(target, res_var)
        self._print_after_change(target)
        print(f"{result_label(res_var)} = {bits}")

    def _do_if(self, args, line_num):
        # The assembler only allows '=' / '==' for IF, so we treat it as '='
        if self._eval_condition(args["var"], "=", args["value"], line_num):
            self._run(args["then_instr"])
        elif args.get("else_instr") is not None:
            self._run(args["else_instr"])

    def _do_while(self, args, line_num):
        loops = 0
        while self._eval_condition(args["var"], args["op"], args["value"], line_num):
            loops += 1
            if loops > self.max_loop_iterations:
                raise EmulatorError(f"WHILE loop ran more than {self.max_loop_iterations} times. "
                                    f"It may never stop; check that its body can change '{args['var']}'", line_num)
            
            body = args["body_instr"]
            for instruction in body if isinstance(body, list) else [body]:
                self._run(instruction)


    # Core quantum operations
    def _resolve(self, name: str, line_num: int = 0):
        """Return (parent_register, offset, count) for a register or subregister name"""
        if name in self.reg_sizes:
            return name, 0, self.reg_sizes[name]
        if name in self.subregisters:
            return self.subregisters[name]

        raise EmulatorError(f"'{name}' is not a register or subregister that exists yet", line_num)


    def _apply_to_slice(self, U: np.ndarray, parent: str, offset: int, count: int):
        """Apply U to qubits [offset, offset+count) of the parent register"""
        n = self.reg_sizes[parent]
        right = n - offset - count
        psi = self.state_vectors[parent].reshape(2 ** offset, 2 ** count, 2 ** right)

        new_psi = np.einsum("ij,ajb->aib", U, psi)
        self.state_vectors[parent] = new_psi.reshape(-1)


    def _measure(self, target: str, res_var: str) -> str:
        """pick an outcome by its probability, then collapse the state"""
        parent, offset, count = self._resolve(target)
        n = self.reg_sizes[parent]
        right = n - offset - count
        psi = self.state_vectors[parent].reshape(2 ** offset, 2 ** count, 2 ** right)

        # probability of each outcome = total |amplitude|^2 of the states that agree with it
        probs = np.sum(np.abs(psi) ** 2, axis=(0, 2))
        probs = probs / probs.sum()
        outcome = int(self.rng.choice(len(probs), p=probs))

        # keep only the amplitudes consistent with the outcome, then re-normalize
        collapsed = np.zeros_like(psi)
        collapsed[:, outcome, :] = psi[:, outcome, :]
        collapsed /= np.linalg.norm(collapsed)
        self.state_vectors[parent] = collapsed.reshape(-1)

        bits = format(outcome, f"0{count}b")
        self.classical_memory[res_var] = bits
        return bits


    def _eval_condition(self, var_name: str, op: str, expected_bits: str, line_num: int = 0) -> bool:
        if var_name not in self.classical_memory:
            raise EmulatorError(f"'{var_name}' has no value yet; it must be measured first", line_num)

        # Compare as numbers so "01" and "1" count as the same value.
        actual = int(self.classical_memory[var_name], 2)
        expected = int(expected_bits, 2)

        if op in ("=", "=="):
            return actual == expected
        if op == "!=":
            return actual != expected

        raise EmulatorError(f"Unknown comparison '{op}'", line_num)


    # Showing the states
    def _print_after_change(self, name: str):
        """Print the target; if it is a slice, also print the register it lives in"""
        self._print_state(name)

        if name not in self.reg_sizes:
            self._print_state(self.subregisters[name][0])


    def _print_state(self, name: str):
        parent, offset, count = self._resolve(name)

        if name in self.reg_sizes:
            print(f"|{name}> = {_ket_sum(self.state_vectors[name], count)}")
            return

        # A slice only has a state vector of its own if it is NOT entangled with the rest
        n = self.reg_sizes[parent]
        right = n - offset - count
        psi = self.state_vectors[parent].reshape(2 ** offset, 2 ** count, 2 ** right)
        rho = np.einsum("aib,ajb->ij", psi, psi.conj()) # reduced density matrix

        if np.real(np.trace(rho @ rho)) > 1 - 1e-9: # purity 1 -> pure state
            _, vectors = np.linalg.eigh(rho)
            vec = vectors[:, -1]
            first = np.argmax(np.abs(vec) > 1e-6)
            vec = vec * (abs(vec[first]) / vec[first]) # fix the arbitrary global phase
            print(f"|{name}> = {_ket_sum(vec, count)}")

        else:
            probs = np.real(np.diag(rho))
            shown = ", ".join(f"{_number(p)}|{format(i, f'0{count}b')}>"
                              for i, p in enumerate(probs) if p > SHOW_CUTOFF)
            print(f"|{name}> is entangled with the rest of {parent}, "
                  f"so it has no single state. Outcome probabilities: {shown}")

            










