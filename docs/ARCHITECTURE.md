<div align="center">

# 🧠 Engine Architecture & Mathematical Internals

**How [`source/assembler.py`](../source/assembler.py) and [`source/emulator.py`](../source/emulator.py) represent, evolve, and measure quantum states.**

[← Back to README](../README.md) • [📖 Language Spec](LANGUAGE_SPEC.md)

</div>

---

## Table of Contents

1. [Two-Phase Compilation Pipeline](#1-two-phase-compilation-pipeline)
2. [Intermediate Representation (IR) Contract](#2-intermediate-representation-ir-contract)
3. [Localized Gate Application via Tensor Contraction](#3-localized-gate-application-via-tensor-contraction)
4. [Partial Measurement & State Collapse](#4-partial-measurement--state-collapse)
5. [Entanglement Detection via Reduced Density Matrices](#5-entanglement-detection-via-reduced-density-matrices)

---

## 1. Two-Phase Compilation Pipeline

```text
┌────────────────────┐     tokenize()      ┌─────────────────────┐
│  Assembly (.txt)   │ ──────────────────► │  Normalized Tokens  │
└────────────────────┘                     └──────────┬──────────┘
                                                      │ parse() & static checks
                                                      ▼
┌────────────────────┐     execute()       ┌─────────────────────┐
│  QuantumEmulator   │ ◄────────────────── │  List[Instruction]  │
│  (State-Vector VM) │                     │   (Typed IR AST)    │
└────────────────────┘                     └─────────────────────┘
```

1. **Decoupled Design:** `QuantumAssembler` maintains four compile-time symbol tables (`registers`, `subregisters`, `matrices`, `classical_vars`) and emits a flat list of `Instruction` dataclasses. `QuantumEmulator` executes these IR nodes directly without string parsing.
2. **Iterative Slicing Resolution:** When a subregister `S2` is sliced from an existing subregister `S1`, the assembler resolves offsets transitively back to the root parent register `(parent_reg, base_offset + offset, numqubits)`, ensuring `O(1)` lookup at runtime.

---

## 2. Intermediate Representation (IR) Contract

Each parsed line produces an `Instruction(opcode: str, args: Dict[str, Any], line_num: int)`:

| Opcode | `args` Dictionary Schema | Notes |
| :--- | :--- | :--- |
| `INITIALIZE` | `{"register": str, "qubits": int, "state": str}` | `state` is always a validated `'0'`/`'1'` bitstring of length `qubits`. |
| `SELECT` | `{"subregister": str, "parent": str, "offset": int, "numqubits": int}` | `offset` is always relative to the root `parent` register. |
| `TENSOR` | `{"result": str, "matrix1": str, "matrix2": str}` | Evaluated via `np.kron(M1, M2)`. |
| `CONCAT` | `{"result": str, "matrix1": str, "matrix2": str}` | Assembler pre-orders operands so emulator computes `M1 @ M2` ($U_2 \cdot U_1$). |
| `INVERSE` | `{"result": str, "matrix": str}` | Evaluated via conjugate transpose `M.conj().T`. |
| `APPLY` | `{"matrix": str, "register": str}` | Target can be either a root register or a subregister. |
| `MEASURE` | `{"register": str, "result": str}` | Collapses `register` in place and writes bitstring to `classical_memory[result]`. |
| `IF` | `{"var": str, "value": str, "then_instr": Instruction, "else_instr": Instruction \| None}` | Supports recursive single-instruction branches. |
| `WHILE` | `{"var": str, "op": str, "value": str, "body_instr": Instruction \| list[Instruction]}` | Guarded by `max_loop_iterations = 10_000`; list bodies support `ENDWHILE` blocks. |

---

## 3. Localized Gate Application via Tensor Contraction

Naively expanding a $k$-qubit gate $U$ across an $N$-qubit register via $I_{2^{\text{left}}} \otimes U \otimes I_{2^{\text{right}}}$ requires constructing a $2^N \times 2^N$ matrix. Instead, [`QuantumEmulator._apply_to_slice`](../source/emulator.py) reshapes the $2^N$ state vector $|\psi\rangle$ into a rank-3 tensor of shape $(2^{\text{offset}},\, 2^{\text{count}},\, 2^{\text{right}})$ where $\text{right} = N - \text{offset} - \text{count}$, and contracts directly along the target axis:

$$\psi'_{a, i, b} = \sum_{j=0}^{2^{\text{count}}-1} U_{i, j}\, \psi_{a, j, b} \quad \Longleftrightarrow \quad \texttt{np.einsum("ij,ajb->aib", U, psi)}$$

This reduces memory complexity from $\mathcal{O}(4^N)$ to $\mathcal{O}(2^N)$ and preserves entanglement with all untouched qubits.

---

## 4. Partial Measurement & State Collapse

When measuring a $k$-qubit slice at `[offset, offset + count)` inside an $N$-qubit parent register:

1. **Marginal Probabilities:** Reshape $|\psi\rangle$ to $(2^{\text{offset}}, 2^k, 2^{\text{right}})$ and sum squared magnitudes over the environment axes:
   $$P(m) = \sum_{a, b} |\psi_{a, m, b}|^2, \quad m \in \{0, \dots, 2^k - 1\}$$
2. **Stochastic Sampling:** Sample outcome $m^*$ using `self.rng.choice(2^k, p=probs)`.
3. **Projection & Renormalization:** Zero out all slices $m \ne m^*$ and renormalize the surviving amplitudes:
   $$|\psi_{\text{collapsed}}\rangle = \frac{P_{m^*} |\psi\rangle}{\| P_{m^*} |\psi\rangle \|_2}$$

---

## 5. Entanglement Detection via Reduced Density Matrices

When printing the state of a subregister `S`, it cannot be written as an isolated ket vector if it is entangled with the rest of its parent register. [`QuantumEmulator._print_state`](../source/emulator.py) determines separability mathematically:

1. **Partial Trace:** Computes the reduced density matrix $\rho_S = \text{Tr}_{\text{env}}(|\psi\rangle\langle\psi|)$ via:
   $$\rho_{i, j} = \sum_{a, b} \psi_{a, i, b}\, \psi^*_{a, j, b} \quad \Longleftrightarrow \quad \texttt{np.einsum("aib,ajb->ij", psi, psi.conj())}$$
2. **Purity Test:** Evaluates $\text{Tr}(\rho_S^2)$:
   * **Pure State ($\text{Tr}(\rho_S^2) > 1 - 10^{-9}$):** Extracts the dominant eigenvector of $\rho_S$, normalizes global phase, and prints the clean ket sum (e.g., `|Q0> = 0.7071|0>+0.7071|1>`).
   * **Entangled / Mixed State ($\text{Tr}(\rho_S^2) < 1$):** Reports that `S` is entangled with its parent register and prints the diagonal probabilities $\text{diag}(\rho_S)$ for each computational basis outcome.

---

<div align="center">
  <a href="LANGUAGE_SPEC.md">← Language Specification</a> • <a href="../README.md">Back to README →</a>
</div>