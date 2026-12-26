import numpy as np
import pytest
from source.assembler import Instruction, QuantumAssembler
from source.emulator import EmulatorError, QuantumEmulator, _ket_sum, _number, result_label


def run_program(source: str, **emulator_kwargs) -> QuantumEmulator:
    instructions = QuantumAssembler().parse(source)
    emu = QuantumEmulator(**emulator_kwargs)
    emu.execute(instructions)
    return emu


class TestFormattingHelpers:
    @pytest.mark.parametrize(
        ("val", "expected"),
        [
            (0.5, "0.5"),
            (1.0, "1"),
            (-0.0, "0"),
            (1e-7, "0"),
            (-0.25, "-0.25"),
        ],
    )
    def test_number_formatting(self, val, expected):
        assert _number(val) == expected

    def test_result_label(self):
        assert result_label("RES") == "Res"
        assert result_label("m0") == "M0"

    def test_ket_sum_real_imaginary_and_complex(self):
        vec = np.array([0.5, -0.5j, 1j, 0.5 - 0.5j], dtype=complex)
        assert _ket_sum(vec, 2) == "0.5|00>-0.5i|01>+i|10>+(0.5-0.5i)|11>"

    def test_ket_sum_ignores_sub_cutoff_amplitudes(self):
        vec = np.array([1e-6, 1.0], dtype=complex)
        assert _ket_sum(vec, 1) == "|1>"


class TestGatesAndMatrixOperations:
    def test_base_and_dynamic_gates(self):
        emu = QuantumEmulator()
        # R(pi) == Z
        np.testing.assert_allclose(emu._get_matrix("R(pi)"), emu._get_matrix("Z"))
        # Dynamic identity I_16
        i16 = emu._get_matrix("I_16")
        assert i16.shape == (16, 16)
        np.testing.assert_allclose(i16, np.eye(16))

    def test_concat_applies_first_operand_before_second(self):
        # XZ CONCAT X Z => Z * X. On |0>: X|0> = |1>, Z|1> = -|1>.
        emu_xz = run_program("""
        INITIALIZE Q [0]
        XZ CONCAT X Z
        APPLY XZ Q
        """)
        np.testing.assert_allclose(emu_xz.state_vectors["Q"], [0, -1])

        # ZX CONCAT Z X => X * Z. On |0>: Z|0> = |0>, X|0> = |1>.
        emu_zx = run_program("""
        INITIALIZE Q [0]
        ZX CONCAT Z X
        APPLY ZX Q
        """)
        np.testing.assert_allclose(emu_zx.state_vectors["Q"], [0, 1])

    def test_inverse_undoes_phase_rotation(self):
        emu = run_program("""
        INITIALIZE Q [0]
        APPLY H Q
        INV_R INVERSE R(1/4*pi)
        ROT CONCAT R(1/4*pi) INV_R
        APPLY ROT Q
        APPLY H Q
        """)
        np.testing.assert_allclose(emu.state_vectors["Q"], [1, 0], atol=1e-12)

    def test_non_unitary_matrix_raises_emulator_error(self):
        emu = QuantumEmulator()
        emu.matrices["BAD"] = np.array([[1, 1], [0, 1]], dtype=complex)
        instrs = [
            Instruction("INITIALIZE", {"register": "Q", "qubits": 1, "state": "0"}, 1),
            Instruction("APPLY", {"matrix": "BAD", "register": "Q"}, 2),
        ]
        with pytest.raises(EmulatorError, match="not unitary"):
            emu.execute(instrs)

    def test_resource_limits_enforced(self):
        with pytest.raises(EmulatorError, match="limit is 2"):
            run_program("INITIALIZE Q 3", max_qubits=2)

        with pytest.raises(EmulatorError, match="limit"):
            run_program("U TENSOR I4 I4", max_matrix_dim=8)


class TestRegistersSubregistersAndEntanglement:
    def test_apply_to_middle_subregister_slice(self):
        # Flip qubit 1 of |000> -> |010>
        emu = run_program("""
        INITIALIZE SYS [000]
        SELECT MID SYS 1 1
        APPLY X MID
        """)
        np.testing.assert_allclose(emu.state_vectors["SYS"], [0, 0, 1, 0, 0, 0, 0, 0])

    def test_reinitializing_register_clears_old_subregisters(self):
        emu = QuantumEmulator()
        emu.execute([
            Instruction("INITIALIZE", {"register": "SYS", "qubits": 2, "state": "00"}, 1),
            Instruction("SELECT", {"subregister": "S0", "parent": "SYS", "offset": 0, "numqubits": 1}, 2),
            Instruction("INITIALIZE", {"register": "SYS", "qubits": 2, "state": "00"}, 3),
        ])
        assert "S0" not in emu.subregisters
        with pytest.raises(EmulatorError, match="that exists yet"):
            emu._resolve("S0")

    def test_entangled_subregister_prints_probabilities_not_pure_state(self, capsys):
        run_program("""
        INITIALIZE BELL 2
        SELECT Q0 BELL 0 1
        APPLY H Q0
        APPLY CNOT BELL
        SELECT Q0_AFTER BELL 0 1
        """)
        out = capsys.readouterr().out
        assert "|Q0_AFTER> is entangled with the rest of BELL" in out
        assert "0.5|0>, 0.5|1>" in out


class TestMeasurementAndControlFlow:
    def test_deterministic_measurement_and_if_else_branching(self):
        emu = run_program("""
        INITIALIZE Q [10]
        SELECT Q0 Q 0 1
        SELECT Q1 Q 1 1
        MEASURE Q0 M0
        IF M0 = 1 THEN APPLY X Q1 ELSE APPLY Z Q1
        """)
        assert emu.classical_memory["M0"] == "1"
        # Q1 flipped from 0 to 1 -> full state |11>
        np.testing.assert_allclose(emu.state_vectors["Q"], [0, 0, 0, 1])

    def test_if_else_executes_else_when_condition_false(self):
        emu = run_program("""
        INITIALIZE Q [00]
        SELECT Q0 Q 0 1
        SELECT Q1 Q 1 1
        MEASURE Q0 M0
        IF M0 = 1 THEN APPLY Z Q1 ELSE APPLY X Q1
        """)
        assert emu.classical_memory["M0"] == "0"
        np.testing.assert_allclose(emu.state_vectors["Q"], [0, 1, 0, 0])

    def test_condition_compares_bitstrings_numerically(self):
        emu = run_program("""
        INITIALIZE Q [01]
        MEASURE Q M
        IF M = 1 THEN APPLY SWAP Q
        """)
        assert emu.classical_memory["M"] == "01"
        # SWAP turns |01> into |10>
        np.testing.assert_allclose(emu.state_vectors["Q"], [0, 0, 1, 0])

    def test_while_loop_terminates_and_guards_infinite_loops(self):
        # Measure |0> -> M="0", loop condition M != 0 is False immediately
        emu = run_program("""
        INITIALIZE Q [0]
        MEASURE Q M
        WHILE M != 0 DO APPLY X Q
        """)
        assert emu.classical_memory["M"] == "0"

        # Infinite loop triggers max_loop_iterations guard
        with pytest.raises(EmulatorError, match="WHILE loop ran more than"):
            run_program(
                """
                INITIALIZE Q [1]
                MEASURE Q M
                WHILE M = 1 DO APPLY I2 Q
                """,
                max_loop_iterations=5,
            )

    def test_while_loop_executes_multiple_instructions_per_iteration(self):
        emu = run_program("""
        INITIALIZE Q [0]
        MEASURE Q M
        WHILE M = 0 DO
            APPLY X Q
            MEASURE Q M
        ENDWHILE
        """)
        assert emu.classical_memory["M"] == "1"
        np.testing.assert_allclose(emu.state_vectors["Q"], [0, 1])


class TestAnchorPrograms:
    def test_bell_hadamard_program(self):
        # Matches bell_hadamard.txt: H tensor H on |00> yields equal superposition,
        # then collapses to a valid 2-bit outcome on MEASURE.
        src = """
        INITIALIZE R 2
        U TENSOR H H
        APPLY U R
        MEASURE R RES
        """
        emu = run_program(src, seed=42)
        assert emu.classical_memory["RES"] in {"00", "01", "10", "11"}
        assert np.isclose(np.linalg.norm(emu.state_vectors["R"]), 1.0)

    @pytest.mark.parametrize("seed", [0, 1, 2, 7, 42])
    def test_quantum_teleportation_transfers_state_for_all_seeds(self, seed, capsys):
        # Matches teleportation.txt: teleports |1> from Q0 to Q2 regardless of Bell outcomes.
        src = """
        INITIALIZE SYS [100]
        SELECT Q0 SYS 0 1
        SELECT Q1 SYS 1 1
        SELECT Q2 SYS 2 1
        SELECT EPR SYS 1 2
        SELECT ALICE SYS 0 2
        HI TENSOR H I2
        APPLY HI EPR
        APPLY CNOT EPR
        APPLY CNOT ALICE
        APPLY H Q0
        MEASURE Q1 M1
        MEASURE Q0 M0
        IF M1 = 1 THEN APPLY X Q2
        IF M0 = 1 THEN APPLY Z Q2
        """
        emu = run_program(src, seed=seed)
        # Q2 must end in |1> regardless of what M0 and M1 collapsed to
        m0 = int(emu.classical_memory["M0"])
        m1 = int(emu.classical_memory["M1"])
        expected_index = (m0 << 2) | (m1 << 1) | 1
        expected_vec = np.zeros(8, dtype=complex)
        expected_vec[expected_index] = 1.0
        np.testing.assert_allclose(np.abs(emu.state_vectors["SYS"]), expected_vec, atol=1e-12)

def test_emulator_direct_defensive_guards():
    emu = QuantumEmulator()
    with pytest.raises(EmulatorError, match="Could not read the angle"):
        emu._get_matrix("R(bad)")
    with pytest.raises(EmulatorError, match="power of 2"):
        emu._get_matrix("I_3")
    with pytest.raises(EmulatorError, match="Unknown gate"):
        emu._get_matrix("NO_SUCH_GATE")
    with pytest.raises(EmulatorError, match="Unknown instruction"):
        emu.execute([Instruction("BOGUS", {}, 1)])
    with pytest.raises(EmulatorError, match="does not have 2 bits"):
        emu.execute([Instruction("INITIALIZE", {"register": "Q", "qubits": 2, "state": "0"}, 1)])
    with pytest.raises(EmulatorError, match="has not been initialized"):
        emu.execute([Instruction("SELECT", {"subregister": "S", "parent": "NONE", "offset": 0, "numqubits": 1}, 1)])

    emu.execute([Instruction("INITIALIZE", {"register": "Q", "qubits": 1, "state": "0"}, 1)])
    with pytest.raises(EmulatorError, match="Cannot select"):
        emu.execute([Instruction("SELECT", {"subregister": "S", "parent": "Q", "offset": 0, "numqubits": 2}, 2)])
    with pytest.raises(EmulatorError, match="sizes differ"):
        emu.execute([Instruction("CONCAT", {"result": "C", "matrix1": "H", "matrix2": "CNOT"}, 3)])
    with pytest.raises(EmulatorError, match="needs a 2x2 gate"):
        emu.execute([Instruction("APPLY", {"matrix": "CNOT", "register": "Q"}, 4)])
    with pytest.raises(EmulatorError, match="must be measured first"):
        emu._eval_condition("UNMEASURED", "=", "1")
    emu.classical_memory["M"] = "1"
    with pytest.raises(EmulatorError, match="Unknown comparison"):
        emu._eval_condition("M", ">", "1")