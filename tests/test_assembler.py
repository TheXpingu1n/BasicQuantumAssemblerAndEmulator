import math
import pytest
from source.assembler import Instruction, QuantumAssembler


class TestTokenizerAndIdentifiers:
    def test_tokenize_strips_comments_blank_lines_and_normalizes_operators(self):
        src = """
        // Header comment
        INITIALIZE R 2   // inline comment
        
        U TENSOR R( 1/4 * pi ) H
        IF RES!=01 THEN APPLY X R
        WHILE RES==0 DO MEASURE R RES
        """
        tokens = QuantumAssembler().tokenize(src)
        assert tokens == [
            (3, ["INITIALIZE", "R", "2"]),
            (5, ["U", "TENSOR", "R(1/4*pi)", "H"]),
            (6, ["IF", "RES", "!=", "01", "THEN", "APPLY", "X", "R"]),
            (7, ["WHILE", "RES", "==", "0", "DO", "MEASURE", "R", "RES"]),
        ]

    @pytest.mark.parametrize("name", ["q0", "Q_1", "_tmp", "alice2", "init_reg"])
    def test_validate_identifier_accepts_valid_names(self, name):
        assert QuantumAssembler.validate_identifier(name) == name

    @pytest.mark.parametrize(
        "bad_name",
        [
            "",
            "1abc",
            "q-1",
            "q.1",
            "INITIALIZE",
            "select",
            "H",
            "cnot",
            "I2",
            "I_4",
            "i16",
        ],
    )
    def test_validate_identifier_rejects_invalid_and_reserved_names(self, bad_name):
        with pytest.raises(ValueError):
            QuantumAssembler.validate_identifier(bad_name)


class TestAngleParsing:
    @pytest.mark.parametrize(
        ("expr", "expected"),
        [
            ("pi", math.pi),
            ("-pi", -math.pi),
            ("1/4*pi", math.pi / 4),
            ("1/4pi", math.pi / 4),
            ("-3/2 * pi", -1.5 * math.pi),
            ("0.5", 0.5),
            ("0", 0.0),
        ],
    )
    def test_parse_angle_valid(self, expr, expected):
        assert QuantumAssembler._parse_angle(expr, 1) == pytest.approx(expected)

    @pytest.mark.parametrize("bad_expr", ["", "1/0", "pi/0", "1/2/3", "tau", "1+*pi"])
    def test_parse_angle_invalid(self, bad_expr):
        with pytest.raises(ValueError):
            QuantumAssembler._parse_angle(bad_expr, 1)


class TestInitializeAndSelect:
    def test_initialize_variants_and_alias(self):
        src = """
        INITIALIZE R_DEFAULT
        INITIALIZE R_INT 3
        INITIALIZER R_BITS [1010]
        """
        instrs = QuantumAssembler().parse(src)
        assert instrs == [
            Instruction("INITIALIZE", {"register": "R_DEFAULT", "qubits": 8, "state": "00000000"}, 2),
            Instruction("INITIALIZE", {"register": "R_INT", "qubits": 3, "state": "000"}, 3),
            Instruction("INITIALIZE", {"register": "R_BITS", "qubits": 4, "state": "1010"}, 4),
        ]

    @pytest.mark.parametrize(
        ("src", "exc"),
        [
            ("INITIALIZE", SyntaxError),
            ("INITIALIZE R 2 extra", SyntaxError),
            ("INITIALIZE R 0", SyntaxError),
            ("INITIALIZE R -2", SyntaxError),
            ("INITIALIZE R [102]", SyntaxError),
            ("INITIALIZE R []", SyntaxError),
            ("INITIALIZE R 2\nINITIALIZE R 3", ValueError),
        ],
    )
    def test_initialize_errors(self, src, exc):
        with pytest.raises(exc):
            QuantumAssembler().parse(src)

    def test_select_and_iterative_slicing(self):
        src = """
        INITIALIZE SYS 6
        SELECT HALF SYS 2 4
        SELECT SUB HALF 1 2
        """
        instrs = QuantumAssembler().parse(src)
        assert instrs[1].args == {"subregister": "HALF", "parent": "SYS", "offset": 2, "numqubits": 4}
        assert instrs[2].args == {"subregister": "SUB", "parent": "SYS", "offset": 3, "numqubits": 2}

    @pytest.mark.parametrize(
        ("src", "exc"),
        [
            ("SELECT S UNINIT 0 1", SyntaxError),
            ("INITIALIZE R 3\nSELECT S R 2 2", SyntaxError),
            ("INITIALIZE R 3\nSELECT S R 0 0", SyntaxError),
            ("INITIALIZE R 3\nSELECT S R -1 1", SyntaxError),
            ("INITIALIZE R 3\nSELECT S R 0", SyntaxError),
            ("INITIALIZE R 3\nSELECT R R 0 1", ValueError),
        ],
    )
    def test_select_errors(self, src, exc):
        with pytest.raises(exc):
            QuantumAssembler().parse(src)


class TestMatrixCombinatorsAndApply:
    def test_tensor_concat_inverse_and_dynamic_gates(self):
        src = """
        INITIALIZE Q 4
        T1 TENSOR H X
        T2 TENSOR T1 I_4
        C1 CONCAT H Z
        INV1 INVERSE R(1/4*pi)
        APPLY T2 Q
        APPLY C1 Q
        """
        # Adjust APPLY target sizes properly
        src = """
        INITIALIZE Q4 4
        INITIALIZE Q1 1
        T1 TENSOR H X
        T2 TENSOR T1 I_4
        C1 CONCAT H Z
        INV1 INVERSE R(1/4*pi)
        APPLY T2 Q4
        APPLY C1 Q1
        APPLY INV1 Q1
        """
        instrs = QuantumAssembler().parse(src)
        assert instrs[2] == Instruction("TENSOR", {"result": "T1", "matrix1": "H", "matrix2": "X"}, 4)
        assert instrs[3] == Instruction("TENSOR", {"result": "T2", "matrix1": "T1", "matrix2": "I_4"}, 5)
        # CONCAT applies matrix2 first, then matrix1: U = U2 * U1
        assert instrs[4] == Instruction("CONCAT", {"result": "C1", "matrix1": "Z", "matrix2": "H"}, 6)
        assert instrs[5] == Instruction("INVERSE", {"result": "INV1", "matrix": "R(1/4*pi)"}, 7)

    @pytest.mark.parametrize(
        ("src", "exc"),
        [
            ("U TENSOR H", SyntaxError),
            ("U TENSOR H UNKNOWN", ValueError),
            ("U TENSOR H I3", ValueError),
            ("U CONCAT H CNOT", ValueError),
            ("U CONCAT H", SyntaxError),
            ("U INVERSE H X", SyntaxError),
            ("INITIALIZE Q 2\nAPPLY H Q", ValueError),
            ("INITIALIZE Q 1\nAPPLY H UNKNOWN", SyntaxError),
            ("APPLY H", SyntaxError),
        ],
    )
    def test_matrix_and_apply_errors(self, src, exc):
        with pytest.raises(exc):
            QuantumAssembler().parse(src)


class TestMeasurementControlFlowAndConstraints:
    def test_measure_if_else_and_while(self):
        src = """
        INITIALIZE Q 2
        MEASURE Q M
        IF M = [01] THEN APPLY CNOT Q ELSE APPLY SWAP Q
        WHILE M != 11 DO MEASURE Q M
        """
        instrs = QuantumAssembler().parse(src)
        assert instrs[1] == Instruction("MEASURE", {"register": "Q", "result": "M"}, 3)
        if_instr = instrs[2]
        assert if_instr.opcode == "IF"
        assert if_instr.args["var"] == "M"
        assert if_instr.args["value"] == "01"
        assert if_instr.args["then_instr"].args == {"matrix": "CNOT", "register": "Q"}
        assert if_instr.args["else_instr"].args == {"matrix": "SWAP", "register": "Q"}

        while_instr = instrs[3]
        assert while_instr.opcode == "WHILE"
        assert while_instr.args["op"] == "!="
        assert while_instr.args["value"] == "11"
        assert while_instr.args["body_instr"].opcode == "MEASURE"

    def test_multiline_while_body_and_nested_block(self):
        src = """
        INITIALIZE Q [0]
        MEASURE Q M
        WHILE M = 0 DO
            APPLY X Q
            WHILE M = 0 DO
                MEASURE Q M
            ENDWHILE
        ENDWHILE
        """
        instrs = QuantumAssembler().parse(src)
        outer_loop = instrs[2]
        assert outer_loop.opcode == "WHILE"
        assert [instr.opcode for instr in outer_loop.args["body_instr"]] == ["APPLY", "WHILE"]
        assert outer_loop.args["body_instr"][1].args["body_instr"][0].opcode == "MEASURE"

    @pytest.mark.parametrize(
        ("src", "exc"),
        [
            ("INITIALIZE Q 1\nCOPY Q Q2", SyntaxError),
            ("UNKNOWN_OP Q 1", SyntaxError),
            ("INITIALIZE Q 1\nMEASURE Q Q", ValueError),
            ("MEASURE UNINIT M", SyntaxError),
            ("INITIALIZE Q 1\nIF M = 1 THEN APPLY X Q", SyntaxError),
            ("INITIALIZE Q 1\nMEASURE Q M\nIF M != 1 THEN APPLY X Q", SyntaxError),
            ("INITIALIZE Q 1\nMEASURE Q M\nIF M = 1 APPLY X Q", SyntaxError),
            ("INITIALIZE Q 1\nMEASURE Q M\nIF M = 1 THEN", SyntaxError),
            ("INITIALIZE Q 1\nMEASURE Q M\nIF M = 1 THEN APPLY X Q ELSE", SyntaxError),
            ("INITIALIZE Q 1\nMEASURE Q M\nIF M = 2 THEN APPLY X Q", ValueError),
            ("INITIALIZE Q 1\nMEASURE Q M\nWHILE M = 1 APPLY X Q", SyntaxError),
            ("INITIALIZE Q 1\nMEASURE Q M\nWHILE M = 1 DO", SyntaxError),
            ("INITIALIZE Q 1\nMEASURE Q M\nWHILE M = 1 DO\nAPPLY X Q", SyntaxError),
            ("ENDWHILE", SyntaxError),
            ("INITIALIZE Q 1\nMEASURE Q M\nWHILE M = abc DO MEASURE Q M", ValueError),
        ],
    )
    def test_constraints_and_control_flow_errors(self, src, exc):
        with pytest.raises(exc):
            QuantumAssembler().parse(src)

    def test_parse_resets_symbol_tables_between_runs(self):
        asm = QuantumAssembler()
        asm.parse("INITIALIZE Q 1\nMEASURE Q M")
        # Re-parsing a fresh program with the same names must succeed
        instrs = asm.parse("INITIALIZE Q 2\nMEASURE Q M")
        assert len(instrs) == 2

def test_assembler_extra_edge_cases():
    asm = QuantumAssembler()
    with pytest.raises(SyntaxError, match="Empty instruction"):
        asm._parse_instruction([], 1)
    with pytest.raises(SyntaxError, match="MEASURE requires"):
        asm.parse("INITIALIZE Q 1\nMEASURE Q")
    with pytest.raises(SyntaxError, match="Invalid WHILE condition"):
        asm.parse("INITIALIZE Q 1\nMEASURE Q M\nWHILE M > 1 DO APPLY X Q")
    with pytest.raises(SyntaxError, match="used before MEASURE"):
        asm.parse("INITIALIZE Q 1\nWHILE M = 1 DO APPLY X Q")
    with pytest.raises(ValueError, match="Invalid angle"):
        asm.parse("U TENSOR R(1e309) H")