# ⚛️ Basic Quantum Assembler & State-Vector Emulator

A complete, from-scratch **Quantum Assembly Language Compiler (Assembler)** and **State-Vector Quantum Computer Simulator (Emulator)** written in pure Python and NumPy. Inspired by the theoretical foundations in Chapter 7 of *Quantum Computing for Computer Scientists* (Yanofsky & Mannucci), this engine parses custom quantum assembly code, enforces quantum-mechanical constraints at compile time, and simulates multi-qubit state evolution, entanglement, and projective measurement without relying on external quantum SDKs (such as Qiskit or Cirq).

## ✨ Key Features

* **Two-Phase Compiler & VM Architecture:**

  * **Phase 1 (`source/assembler.py`):** Lexical scanner, syntax parser, and static semantic analyzer that compiles human-readable quantum assembly into a typed Intermediate Representation (`Instruction` objects).

  * **Phase 2 (`source/emulator.py`):** Complex state-vector execution engine ($2^N$ amplitudes for $N$ qubits) using tensor contractions (`np.einsum`) rather than exponentially large full-register gate matrices.

* **Quantum-Mechanical Safeguards:**

  * **No-Cloning Theorem Enforcement:** Any `COPY` instruction is rejected at compile time with a `SyntaxError`.

  * **Unitarity Verification:** Dynamically verifies $U \cdot U^\dagger \approx I$ (within $10^{-8}$ tolerance) before applying any composite operator.

* **Zero-Copy Subregister Slicing (`SELECT`):** Slice contiguous subsets of qubits from registers—or iteratively slice existing subregisters—and apply local gates in place while preserving global entanglement.

* **Entanglement & Reduced Density Matrix Diagnostics:** Automatically computes the partial trace ($\rho = \text{Tr}_{\text{env}}(\vert{}\psi\rangle\langle\psi\vert{})$) and purity ($\text{Tr}(\rho^2)$) to detect whether a subregister is in a pure state or entangled with its parent system, displaying marginal outcome probabilities when entangled.

* **Classical Control Flow & Feedforward:** Full support for `MEASURE`, conditional branching (`IF ... THEN ... ELSE`), and bounded classical loops (`WHILE ... DO`) for protocols like Quantum Teleportation.

* **Deterministic Reproducibility:** Built-in `--seed` CLI flag to lock NumPy's PRNG for repeatable measurement outcomes.

## 🏗️ Project Architecture

```
BasicQuantumAssemblerAndEmulator/
├── source/
│   ├── assembler.py          # Tokenizer, parser, symbol tables, & static validation
│   ├── emulator.py           # State-vector VM, tensor contraction, & reduced density matrix engine
│   ├── main.py               # CLI entry point with UTF-8 BOM handling & --seed support
│   ├── __init__.py
│   └── example_programs/     # Ready-to-run quantum circuits & error test cases
│       ├── bell_hadamard.txt
│       ├── teleportation.txt
│       ├── phase_composition.txt
│       ├── control_flow.txt
│       ├── input_sample.txt
│       └── error.txt
├── tests/                    # Comprehensive unit & integration test suite
│   ├── conftest.py
│   ├── test_assembler.py
│   ├── test_emulator.py
│   └── test_main.py
├──
├─  Quantum Project.pdf
└── requirements.txt

```

## 🚀 Quick Start

### 1. Clone & Set Up Environment

```
git clone https://github.com/TheXpingu1n/BasicQuantumAssemblerAndEmulator.git
cd BasicQuantumAssemblerAndEmulator

python3 -m venv .venv
source .venv/bin/activate      # On Windows: .venv\Scripts\activate
pip install -r requirements.txt

```

### 2. Run a Quantum Program

Execute any `.txt` assembly file from the project root using `source/main.py`:

```
# Run Quantum Teleportation with a fixed random seed for reproducible measurements
python3 source/main.py source/example_programs/teleportation.txt --seed 42

# Run Two-Qubit Hadamard Superposition
python3 source/main.py source/example_programs/bell_hadamard.txt --seed 7

```

### 3. Run the Test Suite

Verify all assembler rules, matrix combinators, and emulator physics using `pytest`:

```
pytest -v

```

## 📖 Quantum Assembly Language Reference

### Built-in Quantum Gates

| Gate | Qubits | Dimension | Description | 
| ----- | ----- | ----- | ----- | 
| `H` | 1 | $2 \times 2$ | Hadamard gate — creates equal superposition from basis states | 
| `X`, `Y`, `Z` | 1 | $2 \times 2$ | Pauli bit-flip (`X`), bit+phase-flip (`Y`), and phase-flip (`Z`) gates | 
| `R(theta)` | 1 | $2 \times 2$ | Phase-shift gate $\text{diag}(1, e^{i\theta})$ — supports `pi`, fractions (`1/4*pi`), and shorthand (`1/4pi`) | 
| `CNOT` | 2 | $4 \times 4$ | Controlled-NOT gate — flips target qubit when control qubit is $\vert{}1\rangle$ | 
| `SWAP` | 2 | $4 \times 4$ | Exchanges the states of two adjacent qubits | 
| `I2`, `I4`, `I8`, `I<N>` | $k$ | $N \times N$ | Identity operators for any power-of-2 dimension $N = 2^k \ge 2$ (e.g., `I16`, `I_32`) | 

### Instruction Set

| Instruction | Syntax | Semantics | 
| ----- | ----- | ----- | 
| **Initialize** | `INITIALIZE R [bits]`  `INITIALIZE R N` | Allocates register `R` in basis state `[bits]` (e.g., `[100]`), $N$ zero qubits (`N`), or 8 zero qubits by default. | 
| **Select** | `SELECT S R OFFSET N` | Creates a zero-copy subregister view `S` of `N` contiguous qubits starting at `OFFSET` inside `R`. | 
| **Tensor** | `U TENSOR U1 U2` | Computes the Kronecker product $U = U_1 \otimes U_2$ for parallel gate execution. | 
| **Concat** | `U CONCAT U1 U2` | Composes sequential same-size gates $U = U_2 \cdot U_1$ ($U_1$ executes first, then $U_2$). | 
| **Inverse** | `U INVERSE U1` | Computes the conjugate transpose $U = U_1^\dagger$ to invert unitary operations. | 
| **Apply** | `APPLY U R` | Evolves register or subregister `R` under unitary operator `U` ($\dim(U) = 2^{\text{qubits}(R)}$). | 
| **Measure** | `MEASURE R RES` | Performs projective measurement in the computational basis, collapses state, and stores bitstring in `RES`. | 
| **Branch** | `IF RES = VAL THEN <op1> [ELSE <op2>]` | Executes `<op1>` if classical variable `RES` equals `VAL`, otherwise `<op2>`. | 
| **Loop** | `WHILE RES <op> VAL DO <op>` | Repeats `<op>` while `RES` satisfies `=`, `==`, or `!=` `VAL` (capped at 10,000 iterations). | 
| **Copy** | `COPY ...` | **Forbidden.** Immediately rejected by the assembler per the No-Cloning Theorem. | 

## 🧪 Example: Quantum Teleportation

The snippet below (`source/example_programs/teleportation.txt`) teleports the $\vert{}1\rangle$ state from Alice's message qubit (`Q0`) to Bob's target qubit (`Q2`) using an entangled Bell pair (`EPR`) and classical feedforward corrections:

```
// Setup 3-qubit system: Q0 = |1> (payload), Q1 = |0>, Q2 = |0>
INITIALIZE SYS [100]
SELECT Q0 SYS 0 1
SELECT Q1 SYS 1 1
SELECT Q2 SYS 2 1
SELECT EPR SYS 1 2
SELECT ALICE SYS 0 2

// Entangle Q1 & Q2 into a Bell pair, then entangle Q0 with Q1
HI TENSOR H I2
APPLY HI EPR
APPLY CNOT EPR
APPLY CNOT ALICE
APPLY H Q0

// Bell-basis measurement & classical feedforward to reconstruct |1> on Q2
MEASURE Q1 M1
MEASURE Q0 M0
IF M1 = 1 THEN APPLY X Q2
IF M0 = 1 THEN APPLY Z Q2

```

```
|SYS> = |100>
|Q0> = |1>
|Q1> = |0>
|Q2> = |0>
|EPR> = |00>
|ALICE> = |10>
|EPR> = 0.7071|00>+0.7071|10>
|SYS> = 0.7071|100>+0.7071|110>
|EPR> = 0.7071|00>+0.7071|11>
|SYS> = 0.7071|100>+0.7071|111>
|ALICE> is entangled with the rest of SYS, so it has no single state. Outcome probabilities: 0.5|10>, 0.5|11>
|SYS> = 0.7071|101>+0.7071|110>
|Q0> is entangled with the rest of SYS, so it has no single state. Outcome probabilities: 0.5|0>, 0.5|1>
|SYS> = 0.5|001>+0.5|010>-0.5|101>-0.5|110>
|Q1> = |1>
|SYS> = 0.7071|010>-0.7071|110>
M1 = 1
|Q0> = |1>
|SYS> = -|110>
M0 = 1
|Q2> = |1>
|SYS> = -|111>
|Q2> = |1>
|SYS> = |111>

```

## 👥 Authors 

* **Azad Mohamed** 

* **Ahmed Mostafa** 

* **Mohamed Sadek** 