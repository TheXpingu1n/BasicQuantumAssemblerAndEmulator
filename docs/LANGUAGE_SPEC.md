<div align="center">

# 📖 Quantum Assembly Language Specification

**Complete syntax reference, gate matrix definitions, and static validation rules for [`source/assembler.py`](../source/assembler.py).**

[← Back to README](../README.md) • [🧠 Engine Architecture →](ARCHITECTURE.md)

</div>

---

## Table of Contents

1. [Lexical & Naming Rules](#1-lexical--naming-rules)
2. [Built-in Quantum Gates](#2-built-in-quantum-gates)
3. [Instruction Set Reference](#3-instruction-set-reference)
4. [Control Flow & Classical Feedback](#4-control-flow--classical-feedback)
5. [Compile-Time Error Catalog](#5-compile-time-error-catalog)

---

## 1. Lexical & Naming Rules

* **Line-Oriented Format:** Each non-empty line represents one instruction. Blank lines are ignored.
* **Comments:** Anything following `//` on a line is stripped by the tokenizer before parsing.
* **Case Sensitivity:**
  * **Keywords & Opcodes** (`INITIALIZE`, `SELECT`, `TENSOR`, `CONCAT`, `INVERSE`, `APPLY`, `MEASURE`, `IF`, `THEN`, `ELSE`, `WHILE`, `DO`, `COPY`) are **case-insensitive**.
  * **Identifiers** (register names, subregisters, custom matrices, classical variables) and **Built-in Gates** (`H`, `X`, `Y`, `Z`, `CNOT`, `SWAP`) are **case-sensitive** (`q0` $\ne$ `Q0`).
* **Identifier Validation (`validate_identifier`):**
  * Must start with an ASCII letter (`a–z`, `A–Z`) or underscore (`_`).
  * Subsequent characters may be ASCII letters, digits (`0–9`), or underscores (`_`).
  * Cannot collide with reserved keywords, built-in gate names, or identity gate patterns (`I<N>` / `I_<N>`).
  * Register, subregister, and classical variable names must be unique within a program.
* **Angle Expressions in `R(theta)`:**
  * Supports floats/integers (`0.5`, `-1.2`), `pi` / `-pi`, products (`2*pi`), fractions (`1/4*pi`, `-3/2 * pi`), and shorthand multiplication (`1/4pi`). Whitespace inside `R(...)` is normalized automatically.

---

## 2. Built-in Quantum Gates

All quantum operators are unitary matrices of dimension $2^k \times 2^k$ acting on $k$ qubits:

| Gate | Qubits ($k$) | Dimension | Matrix / Mathematical Action |
| :--- | :---: | :---: | :--- |
| **`H`** | 1 | $2 \times 2$ | Hadamard gate: $\frac{1}{\sqrt{2}}\begin{bmatrix} 1 & 1 \\ 1 & -1 \end{bmatrix}$ — maps $|0\rangle \mapsto |+\rangle$, $|1\rangle \mapsto |-\rangle$ |
| **`X`** | 1 | $2 \times 2$ | Pauli-X (NOT) gate: $\begin{bmatrix} 0 & 1 \\ 1 & 0 \end{bmatrix}$ — flips $|0\rangle \leftrightarrow |1\rangle$ |
| **`Y`** | 1 | $2 \times 2$ | Pauli-Y gate: $\begin{bmatrix} 0 & -i \\ i & 0 \end{bmatrix}$ — bit + phase flip |
| **`Z`** | 1 | $2 \times 2$ | Pauli-Z gate: $\begin{bmatrix} 1 & 0 \\ 0 & -1 \end{bmatrix}$ — phase flip on $|1\rangle$ |
| **`R(theta)`** | 1 | $2 \times 2$ | Phase-shift gate: $\begin{bmatrix} 1 & 0 \\ 0 & e^{i\theta} \end{bmatrix}$ — rotates phase of $|1\rangle$ by $\theta$ radians |
| **`CNOT`** | 2 | $4 \times 4$ | Controlled-NOT: flips target qubit (2nd) iff control qubit (1st) is $|1\rangle$ |
| **`SWAP`** | 2 | $4 \times 4$ | Exchanges the quantum states of two adjacent qubits |
| **`I2`, `I4`, `I8`, `I<N>`** | $k$ | $N \times N$ | Identity matrix $I_N$ for any power of 2 ($N = 2^k \ge 2$, e.g., `I16`, `I_32`) |

---

## 3. Instruction Set Reference

### Register & Memory Management

| Syntax | Semantics & Constraints |
| :--- | :--- |
| `INITIALIZE R` | Allocates an 8-qubit register `R` initialized to $|00000000\rangle$. *(Alias `INITIALIZER` is also accepted).* |
| `INITIALIZE R N` | Allocates an `N`-qubit register `R` initialized to $|0\rangle^{\otimes N}$ ($N \ge 1$). |
| `INITIALIZE R [bits]` | Allocates a register of length `len(bits)` in exact computational basis state `|bits>` (e.g., `[100]`). |
| `SELECT S R OFFSET N` | Creates a zero-copy subregister view `S` over `N` contiguous qubits starting at 0-based `OFFSET` inside `R`. Supports iterative slicing of existing subregisters. |
| `COPY ...` | **Strictly Forbidden.** Raises `SyntaxError` immediately in accordance with the **No-Cloning Theorem**. |

### Unitary Matrix Combinators

| Syntax | Mathematical Definition | Dimension Rule |
| :--- | :--- | :--- |
| `U TENSOR U1 U2` | Kronecker product: $U = U_1 \otimes U_2$ | $\dim(U) = \dim(U_1) \times \dim(U_2)$ |
| `U CONCAT U1 U2` | Sequential composition: $U = U_2 \cdot U_1$ *(applies $U_1$ first, then $U_2$)* | Requires $\dim(U_1) == \dim(U_2)$ |
| `U INVERSE U1` | Conjugate transpose (Hermitian adjoint): $U = U_1^\dagger$ | $\dim(U) = \dim(U_1)$ |

### Execution & Measurement

| Syntax | Semantics & Constraints |
| :--- | :--- |
| `APPLY U R` | Evolves register or subregister `R` under unitary gate `U`. Requires $\dim(U) == 2^{\text{qubits}(R)}$. |
| `MEASURE R RES` | Measures all qubits of `R` in the computational basis, collapses the state vector, and stores the classical bitstring in `RES`. |

---

## 4. Control Flow & Classical Feedback

Classical variables populated by `MEASURE` can drive conditional execution and feedback loops:

```text
// Conditional branching (ELSE branch is optional)
IF RES = VALUE THEN <instruction_1> [ELSE <instruction_2>]

// Bounded classical loop (supports =, ==, and !=)
WHILE RES <op> VALUE DO <instruction>

// Multi-instruction loop body
WHILE RES <op> VALUE DO
    <instruction_1>
    <instruction_2>
ENDWHILE
```

* **Static Declaration Check:** `RES` must be registered by a preceding `MEASURE` instruction before appearing in `IF` or `WHILE`.
* **Value Comparison:** Condition values (`01` or `[01]`) are compared numerically against the measured bitstring.
* **Loop Bodies:** A `WHILE` body may contain one instruction on the `DO` line or multiple instructions between `DO` and `ENDWHILE`. Blocks can be nested. The existing single-instruction `IF` branch syntax is unchanged.

---

## 5. Compile-Time Error Catalog

The assembler halts before execution and reports exact line numbers when any invariant is violated:

| Exception | Trigger Condition | Example |
| :--- | :--- | :--- |
| `SyntaxError` | Using `COPY`, missing `THEN`/`DO`, unknown opcode, or referencing an uninitialized register/variable. | `COPY Q0 Q1` |
| `SyntaxError` | Out-of-bounds `SELECT` slice (`offset + count > parent_size`). | `SELECT S R 2 4` *(on 4-qubit `R`)* |
| `SyntaxError` | Referencing a classical variable in `IF`/`WHILE` prior to `MEASURE`. | `IF M0 = 1 THEN APPLY X Q0` |
| `ValueError` | Matrix dimension mismatch in `APPLY` or `CONCAT`. | `APPLY CNOT Q0` *(4×4 gate on 1 qubit)* |
| `ValueError` | Invalid identifier name, duplicate register name, malformed `R(...)` angle, or non-power-of-2 identity. | `INITIALIZE H 2` or `APPLY I6 R` |

---

<div align="center">
  <a href="../README.md">← Back to README</a> • <a href="ARCHITECTURE.md">Next: Engine Architecture →</a>
</div>