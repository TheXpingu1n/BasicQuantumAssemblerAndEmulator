import argparse
import sys

from source.assembler import QuantumAssembler
from source.emulator import QuantumEmulator, EmulatorError

def run_source(source: str, seed=None) -> int:
    try:
        instructions = QuantumAssembler().parse(source)
    except (SyntaxError, ValueError) as err:
        print(f"Assembler error: {err}")
        return 1
    
    if not instructions:
        print("Nothing to run: the program contains no instructions")
        return 0

    try:
        QuantumEmulator(seed=seed).execute(instructions)
    except EmulatorError as err:
        print(f"Runtime error: {err}")
        return 1
    except Exception as err:
        print(f"Unexpected internal error ({type(err).__name__}: {err}). "
              f"Please report this program so it can be fixed")
        return 1
    return 0

def main():
    parser = argparse.ArgumentParser(description="Quantum assembler and emulator")
    parser.add_argument("file", help="path to a quantum assembly program")
    parser.add_argument("--seed", type=int, default=None, help="fix the random seed so measurements are repeatable")
    args = parser.parse_args()

    try:
        with open(args.file, encoding="utf-8") as f:
            source = f.read()
    except FileNotFoundError:
        print(f"File not found: {args.file}")
        sys.exit(1)
    except (OSError, UnicodeDecodeError) as err:
        print(f"Could not read '{args.file}' as a text file: {err}")
        sys.exit(1)

    sys.exit(run_source(source, args.seed))
    
if __name__ == "__main__":
    main()
    



