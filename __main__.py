import sys
import os

from .repl import repl
from .interpreter import Interpreter
from .errors import TempestError, LexError, ParseError, TempestRuntimeError, TempestThrow


def main():
    args = sys.argv[1:]
    if not args:
        repl()
        return
    if args[0] == '--idle':
        from .idle import launch
        launch(args[1] if len(args) > 1 else None)
        return
    if args[0] in ('-h', '--help'):
        print("""Tempestissimo 1.0
Usage:
  tempestissimo              start the REPL
  tempestissimo file.tst     run a script
  tempestissimo --idle [f]   open the visual IDE
  tempestissimo -h           show this help
""")
        return
    path = args[0]
    if not os.path.exists(path):
        print(f"error: file not found: {path}")
        sys.exit(1)
    with open(path) as f:
        source = f.read()
    interp = Interpreter()
    try:
        interp.run_source(source)
    except (LexError, ParseError, TempestRuntimeError, TempestThrow) as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        if hasattr(e, 'line') and e.line:
            print(f"  at line {e.line}, col {e.col}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()