import sys
import os

from .interpreter import Interpreter
from .errors import TempestError, LexError, ParseError, TempestRuntimeError, TempestThrow
from .values import TValue


BANNER = """Tempestissimo 1.0  ¡¤  type :help for commands"""


def format_error(e, source_lines=None):
    if isinstance(e, (LexError, ParseError)):
        out = f"{type(e).__name__}: {e}"
        if e.line is not None:
            out += f"\n  at line {e.line}, col {e.col}"
        return out
    if isinstance(e, TempestRuntimeError):
        return f"RuntimeError: {e}"
    if isinstance(e, TempestThrow):
        v = e.value
        return f"Thrown: {v.repr_str() if hasattr(v, 'repr_str') else v}"
    return f"{type(e).__name__}: {e}"


def repl():
    try:
        import readline  # noqa: F401
        hist_path = os.path.expanduser("~/.tempestissimo_history")
        try:
            readline.read_history_file(hist_path)
        except FileNotFoundError:
            pass
        import atexit
        atexit.register(lambda: readline.write_history_file(hist_path))
    except ImportError:
        pass

    interp = Interpreter()
    print(BANNER)
    buffer = ""

    while True:
        prompt = ">>> " if not buffer else "... "
        try:
            line = input(prompt)
        except EOFError:
            print()
            break
        except KeyboardInterrupt:
            print()
            buffer = ""
            continue

        if not buffer:
            if line.strip() in (':quit', ':q', 'exit', 'quit'):
                break
            if line.strip() == ':help':
                print("""Commands:
  :help           show this help
  :quit / :q      exit the REPL
  :load FILE      load and run a .tst file
  :reset          clear all state
  :vars           list global variables
  :type EXPR      show type of an expression
  :ast EXPR       show the parse tree of an expression
""")
                continue
            if line.startswith(':load '):
                path = line[6:].strip()
                try:
                    with open(path) as f:
                        src = f.read()
                    interp.run_source(src)
                    print(f"Loaded {path}")
                except Exception as e:
                    print(format_error(e))
                continue
            if line.strip() == ':reset':
                interp = Interpreter()
                print("State reset")
                continue
            if line.strip() == ':vars':
                for k, v in interp.globals.vars.items():
                    print(f"  {k} = {v.repr_str()}")
                continue
            if line.startswith(':type '):
                try:
                    from .lexer import Lexer
                    from .parser import Parser
                    expr_src = line[6:]
                    tokens = Lexer(expr_src).tokenize()
                    expr = Parser(tokens).parse_expression()
                    v = interp.eval(expr, interp.globals)
                    print(v.type_name)
                except Exception as e:
                    print(format_error(e))
                continue
            if line.startswith(':ast '):
                from .lexer import Lexer
                from .parser import Parser
                try:
                    tokens = Lexer(line[5:]).tokenize()
                    ast = Parser(tokens).parse_program()
                    for s in ast.statements:
                        print(s)
                except Exception as e:
                    print(format_error(e))
                continue

        buffer += line + "\n"

        # Try to parse - if incomplete, wait for more input
        try:
            from .lexer import Lexer
            from .parser import Parser
            toks = Lexer(buffer).tokenize()
            prog = Parser(toks).parse_program()
        except (LexError, ParseError) as pe:
            # Heuristic: if error is at EOF, probably incomplete
            if 'EOF' in str(pe) or 'unexpected token EOF' in str(pe):
                continue
            print(format_error(pe))
            buffer = ""
            continue
        except Exception as pe:
            print(format_error(pe))
            buffer = ""
            continue

        # Execute
        try:
            result = interp.exec_program(prog, interp.globals)
            if result is not None and not isinstance(result, type(None)):
                from .values import TNull
                if not isinstance(result, TNull):
                    print(result.repr_str())
        except (TempestError, TempestThrow) as e:
            print(format_error(e))
        except SystemExit:
            raise
        except KeyboardInterrupt:
            print("interrupted")
        except Exception as e:
            print(f"Internal error: {type(e).__name__}: {e}")
        finally:
            buffer = ""