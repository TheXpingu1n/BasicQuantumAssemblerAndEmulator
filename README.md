<div align="center">

# ⚛️ Basic Quantum Assembler & State-Vector Emulator

**A from-scratch Quantum Assembly Compiler & State-Vector Virtual Machine in pure Python & NumPy.**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![NumPy](https://img.shields.io/badge/NumPy-Tensor_Engine-013243?style=for-the-badge&logo=numpy&logoColor=white)](https://numpy.org/)
[![Zero Quantum SDKs](https://img.shields.io/badge/Quantum_SDKs-None_(From_Scratch)-8A2BE2?style=for-the-badge)](#architecture--safeguards)
[![Tests](https://img.shields.io/badge/Tests-Pytest_Suite-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)](tests/)

[📖 Language Specification](docs/LANGUAGE_SPEC.md) •
[🧠 Engine Architecture](docs/ARCHITECTURE.md) •
[🚀 Quick Start](#-quick-start) •
[🧪 Examples & Demos](#-interactive-walkthroughs) •
[👥 Team](#-contributors)

</div>

---

## 🌟 Overview

**Basic Quantum Assembler & State-Vector Emulator** is an end-to-end quantum circuit compiler and execution engine built without relying on external quantum frameworks (such as Qiskit or Cirq). Grounded in the mathematical formalism of Chapter 7 of *Quantum Computing for Computer Scientists* (Yanofsky & Mannucci), it bridges human-readable quantum assembly and classical state-vector simulation through two decoupled phases:

1. **Phase 1 — Static Compiler ([`source/assembler.py`](source/assembler.py)):** Tokenizes quantum assembly source code, builds compile-time symbol tables, enforces quantum-mechanical invariants (such as the **No-Cloning Theorem**), and emits a typed Intermediate Representation (`Instruction` IR).
2. **Phase 2 — State-Vector VM ([`source/emulator.py`](source/emulator.py)):** Simulates an $N$-qubit quantum register as a $2^N$ complex amplitude vector using localized tensor contractions (`np.einsum`), dynamic unitarity checks, projective measurement collapse, and partial-trace entanglement diagnostics.

---

## 📑 Documentation Hub

To keep this repository clean and scannable, deep technical references are split into dedicated guides:

| Document | Focus Area | Best For |
| :--- | :--- | :--- |
| **[`README.md`](README.md)** *(You are here)* | Project overview, installation, CLI usage, and runnable demos | Getting started & running circuits |
| **[`docs/LANGUAGE_SPEC.md`](docs/LANGUAGE_SPEC.md)** | Complete instruction set, lexical rules, gate matrices, and compile-time errors | Writing quantum assembly programs |
| **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)** | Tensor contraction math, subregister slicing, reduced density matrices ($\rho$), & IR contract | Extending the VM or studying internals |
| **[`Quantum Project.pdf`](Quantum%20Project.pdf)** | Original academic specification and phase requirements | Reviewing project scope |

---

## ✨ Key Capabilities

* **🛡️ Compile-Time & Runtime Quantum Safeguards:**
  * **No-Cloning Theorem:** Any `COPY` instruction is intercepted at parse time with a `SyntaxError`.
  * **Unitarity Enforcement:** Verifies $\|U \cdot U^\dagger - I\| \le 10^{-8}$ before applying any gate.
  * **Memory & Loop Guards:** Caps registers at `20` qubits ($2^{20}$ amplitudes), matrices at `1024 × 1024`, and classical `WHILE` loops at `10,000` iterations.
* **🔪 Zero-Copy Subregister Slicing (`SELECT`):** Slice contiguous qubits out of parent registers (or slice existing subregisters iteratively) to apply local gates in-place without breaking global entanglement.
* **🔍 Automatic Entanglement Diagnostics:** Computes the reduced density matrix $\rho = \text{Tr}_{\text{env}}(|\psi\rangle\langle\psi|)$ and purity $\text{Tr}(\rho^2)$ on the fly—printing either a factored ket state or marginal outcome probabilities when a subregister is entangled with its parent system.
* **🔁 Classical Control Flow & Feedforward:** Supports projective `MEASURE`, conditional branching (`IF ... THEN ... ELSE`), and classical loops (`WHILE ... DO`) for active error correction and teleportation.
* **🎲 Deterministic Reproducibility:** Lock NumPy's PRNG via `--seed <int>` to reproduce probabilistic measurement collapses identically across runs.

---

## 📂 Repository Structure

```text
BasicQuantumAssemblerAndEmulator/
├── docs/
│   ├── LANGUAGE_SPEC.md          # Full syntax manual, gate reference, & error catalog
│   └── ARCHITECTURE.md           # State-vector math, IR schema, & partial-trace internals
├── source/
│   ├── assembler.py              # Lexer, parser, symbol tables, & static validator
│   ├── emulator.py               # State-vector simulator, einsum contraction, & density matrix engine
│   ├── main.py                   # CLI runner with UTF-8 BOM support & --seed flag
│   ├── __init__.py
│   └── example_programs/         # Ready-to-run quantum circuits & error test cases
│       ├── bell_hadamard.txt     # 2-qubit uniform superposition
│       ├── teleportation.txt     # 3-qubit quantum teleportation with classical feedforward
│       ├── phase_composition.txt # Dynamic R(theta), INVERSE, & CONCAT operators
│       ├── control_flow.txt      # Classical WHILE & IF/ELSE feedback loops
│       ├── input_sample.txt      # Sample input verification circuit
│       └── error.txt             # Intentional compile-time error test
├── tests/                        # Automated pytest suite
│   ├── conftest.py
│   ├── test_assembler.py         # Parser, symbol table, & No-Cloning unit tests
│   ├── test_emulator.py          # Gate math, entanglement, & measurement collapse tests
│   └── test_main.py              # End-to-end CLI & exit-code integration tests
├── Quantum Project.pdf           # Project specification
├── requirements.txt              # Python dependencies (numpy)
└── README.md
```

---

## 🚀 Quick Start

### 1. Clone & Install Dependencies

```bash
git clone https://github.com/TheXpingu1n/BasicQuantumAssemblerAndEmulator.git
cd BasicQuantumAssemblerAndEmulator

python3 -m venv .venv
source .venv/bin/activate      # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Execute a Quantum Circuit

Run any assembly file from the project root using [`source/main.py`](source/main.py):

```bash
# Run Quantum Teleportation with a deterministic random seed
python3 source/main.py source/example_programs/teleportation.txt --seed 42

# Run 2-Qubit Hadamard Superposition
python3 source/main.py source/example_programs/bell_hadamard.txt --seed 7

# Run Phase Rotation & Gate Composition
python3 source/main.py source/example_programs/phase_composition.txt
```

### 3. Run the Automated Test Suite

```bash
pytest -v
```

---

## 🧪 Interactive Walkthroughs

### Example 1: Quantum Teleportation ([`teleportation.txt`](source/example_programs/teleportation.txt))

Teleports the $|1\rangle$ state of qubit `Q0` onto target qubit `Q2` using a shared Bell pair across `(Q1, Q2)`, Bell-basis measurement on Alice's qubits, and classical `IF` feedforward corrections.

```text
INITIALIZE SYS [100]          // q0 = |1> (payload), q1 = |0>, q2 = |0>
SELECT Q0 SYS 0 1             // Alice's message qubit
SELECT Q1 SYS 1 1             // Alice's half of the EPR pair
SELECT Q2 SYS 2 1             // Bob's half of the EPR pair
SELECT EPR SYS 1 2            // Joint 2-qubit slice (q1, q2)
SELECT ALICE SYS 0 2          // Joint 2-qubit slice (q0, q1)

HI TENSOR H I2                // Build 4x4 operator (H ⊗ I2)
APPLY HI EPR                  // Create Bell pair |Φ+> across Q1 & Q2
APPLY CNOT EPR
APPLY CNOT ALICE              // Entangle payload Q0 with EPR pair
APPLY H Q0

MEASURE Q1 M1                 // Bell measurement
MEASURE Q0 M0
IF M1 = 1 THEN APPLY X Q2     // Classical feedforward corrections
IF M0 = 1 THEN APPLY Z Q2
```

<details>
<summary><b>📟 View Sample Terminal Output (<code>--seed</code> resulting in <code>M1 = 1, M0 = 1</code>)</b></summary>

```text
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

> Regardless of which classical pair `(M0, M1)` is measured, `Q2` deterministically collapses to $|1\rangle$.

</details>

---

### Example 2: Phase Rotations & Unitary Composition ([`phase_composition.txt`](source/example_programs/phase_composition.txt))

Demonstrates dynamic phase gates `R(theta)`, conjugate transpose via `INVERSE`, and sequential gate chaining via `CONCAT`. Because $R(-\pi/4) \cdot R(\pi/4) = I$, the composite gate `FULL` reduces cleanly to `H`.

```text
INITIALIZE REG [01]
SELECT Q0 REG 0 1
SELECT Q1 REG 1 1
T_INV INVERSE R(1/4*pi)       // R(-pi/4)
STEP1 CONCAT H R(1/4*pi)      // R(pi/4) · H
FULL CONCAT STEP1 T_INV       // R(-pi/4) · R(pi/4) · H = H
APPLY FULL Q1
APPLY X Q0
```

<details>
<summary><b>📟 View Terminal Output</b></summary>

```text
|REG> = |01>
|Q0> = |0>
|Q1> = |1>
|Q1> = 0.7071|0>-0.7071|1>
|REG> = 0.7071|00>-0.7071|01>
|Q0> = |1>
|REG> = 0.7071|10>-0.7071|11>
```

</details>

---

## 👥 Contributors

| Name | GitHub / Role |
| :--- | :--- |
| **Azad Mohamed** | [@TheXpingu1n](https://github.com/TheXpingu1n) — Core Architecture, Assembler & Testing |
| **Mohamed Sadek** | [@MohamedSadek12](https://github.com/Mohamedsadek12) — Project Co-Author & Editor (Emulator) |
| **Ahmed Mostafa** | [@AhmedMostafa81](https://github.com/AhmedMostafa81) — Project Co-Author |

---

<div align="center">
  <sub>Built from scratch with Python & NumPy • <a href="docs/LANGUAGE_SPEC.md">Read the Language Spec →</a></sub>
</div>
