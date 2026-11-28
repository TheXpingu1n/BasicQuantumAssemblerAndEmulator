import sys
import pytest
import source.main as cli
from source.emulator import QuantumEmulator


class TestRunSource:
    def test_run_source_success(self, capsys):
        code = cli.run_source("INITIALIZE Q [1]\nMEASURE Q RES\n", seed=123)
        out = capsys.readouterr().out
        assert code == 0
        assert "|Q> = |1>" in out
        assert "Res = 1" in out

    def test_run_source_empty_or_comments_only(self, capsys):
        code = cli.run_source("// Only comments here\n   \n")
        out = capsys.readouterr().out
        assert code == 0
        assert "Nothing to run: the program contains no instructions" in out

    def test_run_source_assembler_error_returns_1(self, capsys):
        code = cli.run_source("INITIALIZE Q 1\nCOPY Q Q2")
        out = capsys.readouterr().out
        assert code == 1
        assert "Assembler error:" in out

    def test_run_source_runtime_error_returns_1(self, capsys):
        code = cli.run_source("INITIALIZE Q 25")
        out = capsys.readouterr().out
        assert code == 1
        assert "Runtime error:" in out

    def test_run_source_unexpected_exception_returns_1(self, monkeypatch, capsys):
        def boom(self, instructions):
            raise RuntimeError("simulated internal failure")

        monkeypatch.setattr(cli.QuantumEmulator, "execute", boom)
        code = cli.run_source("INITIALIZE Q 1")
        out = capsys.readouterr().out
        assert code == 1
        assert "Unexpected internal error (RuntimeError: simulated internal failure)" in out


class TestMainCLI:
    def test_main_executes_program_file_with_seed(self, tmp_path, monkeypatch, capsys):
        prog = tmp_path / "bell.qasm"
        prog.write_text("INITIALIZE R 2\nU TENSOR H H\nAPPLY U R\nMEASURE R RES\n", encoding="utf-8")

        monkeypatch.setattr(sys, "argv", ["main.py", str(prog), "--seed", "7"])
        with pytest.raises(SystemExit) as exc_info:
            cli.main()

        assert exc_info.value.code == 0
        out = capsys.readouterr().out
        assert "Res = " in out

    def test_main_missing_file_exits_with_1(self, tmp_path, monkeypatch, capsys):
        missing = tmp_path / "does_not_exist.txt"
        monkeypatch.setattr(sys, "argv", ["main.py", str(missing)])

        with pytest.raises(SystemExit) as exc_info:
            cli.main()

        assert exc_info.value.code == 1
        assert f"File not found: {missing}" in capsys.readouterr().out

    def test_main_invalid_encoding_exits_with_1(self, tmp_path, monkeypatch, capsys):
        bad_file = tmp_path / "binary.bin"
        bad_file.write_bytes(b"\xff\xfe\x00\x01")
        monkeypatch.setattr(sys, "argv", ["main.py", str(bad_file)])

        with pytest.raises(SystemExit) as exc_info:
            cli.main()

        assert exc_info.value.code == 1
        assert "Could not read" in capsys.readouterr().out