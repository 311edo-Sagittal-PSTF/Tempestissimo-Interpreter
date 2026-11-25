"""Tempestissimo visual IDLE - a Tkinter IDE with syntax highlighting and REPL."""
import re
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from io import StringIO
import sys

from .interpreter import Interpreter
from .errors import LexError, ParseError, TempestRuntimeError, TempestThrow
from .values import TNull


KEYWORDS = (
    'let const fn class extends static operator if elif else while for in '
    'break continue return try catch finally throw import from as true false null '
    'and or not xor this super is match case default'
).split()

KEYWORD_COLORS = {'keyword': '#0000b0', 'string': '#a01000', 'number': '#007000',
                  'comment': '#606060', 'operator': '#8000b0', 'builtin': '#0070a0'}


class IdleApp:
    def __init__(self, root, file=None):
        self.root = root
        self.root.title("Tempestissimo IDLE")
        self.root.geometry("1200x800")
        self.interp = Interpreter()
        self.current_file = None
        self._build_ui()
        if file:
            self.load_file(file)

    def _build_ui(self):
        toolbar = ttk.Frame(self.root)
        toolbar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)
        for label, cmd in [
            ('New', self.new_file), ('Open', self.open_file), ('Save', self.save_file),
            ('Save As', self.save_as), ('Run', self.run_code), ('Stop', self.stop_code),
            ('Clear Output', self.clear_output),
        ]:
            ttk.Button(toolbar, text=label, command=cmd).pack(side=tk.LEFT, padx=2)

        paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))

        # Editor
        editor_frame = ttk.Frame(paned)
        paned.add(editor_frame, weight=3)
        self.line_numbers = tk.Text(editor_frame, width=5, padx=4, takefocus=0,
                                    border=0, background='#f0f0f0',
                                    state='disabled', wrap='none')
        self.line_numbers.pack(side=tk.LEFT, fill=tk.Y)
        self.editor = tk.Text(editor_frame, undo=True, wrap='none',
                              font=('Consolas', 11), background='#ffffff',
                              insertbackground='black')
        self.editor.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.editor.bind('<KeyRelease>', self._on_key)
        self.editor.bind('<Button-1>', self._on_key)
        editor_scroll = ttk.Scrollbar(editor_frame, command=self._scroll_both)
        self.editor.configure(yscrollcommand=editor_scroll.set)
        editor_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Right side: output + repl
        right = ttk.PanedWindow(paned, orient=tk.VERTICAL)
        paned.add(right, weight=2)

        out_frame = ttk.Frame(right)
        right.add(out_frame, weight=3)
        ttk.Label(out_frame, text="Output").pack(anchor=tk.W)
        self.output = tk.Text(out_frame, height=15, font=('Consolas', 10),
                              state='disabled', background='#1e1e1e',
                              foreground='#e0e0e0', wrap='word')
        self.output.pack(fill=tk.BOTH, expand=True)
        self.output.tag_configure('err', foreground='#ff6060')
        self.output.tag_configure('ok', foreground='#60ff60')

        repl_frame = ttk.Frame(right)
        right.add(repl_frame, weight=1)
        ttk.Label(repl_frame, text="REPL").pack(anchor=tk.W)
        self.repl_out = tk.Text(repl_frame, height=6, font=('Consolas', 10),
                                state='disabled', background='#f8f8f8', wrap='word')
        self.repl_out.pack(fill=tk.BOTH, expand=True)
        input_row = ttk.Frame(repl_frame)
        input_row.pack(fill=tk.X)
        ttk.Label(input_row, text=">>> ").pack(side=tk.LEFT)
        self.repl_entry = ttk.Entry(input_row, font=('Consolas', 10))
        self.repl_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.repl_entry.bind('<Return>', self._on_repl_enter)

        self.status = ttk.Label(self.root, text="Ready", anchor=tk.W)
        self.status.pack(side=tk.BOTTOM, fill=tk.X, padx=4, pady=2)

    def _scroll_both(self, *args):
        self.editor.yview(*args)
        self.line_numbers.yview(*args)
        self._update_line_numbers()

    def _update_line_numbers(self):
        self.line_numbers.configure(state='normal')
        self.line_numbers.delete('1.0', tk.END)
        line_count = int(self.editor.index('end-1c').split('.')[0])
        numbers = '\n'.join(str(i) for i in range(1, line_count + 1))
        self.line_numbers.insert('1.0', numbers)
        self.line_numbers.configure(state='disabled')

    def _on_key(self, event=None):
        self._update_line_numbers()
        self._highlight()

    def _highlight(self):
        text = self.editor.get('1.0', tk.END)
        for tag in ('keyword', 'string', 'number', 'comment', 'operator'):
            self.editor.tag_remove(tag, '1.0', tk.END)

        # comments
        for m in re.finditer(r'#[^\n]*', text):
            self._tag('comment', m.start(), m.end())

        # strings
        for m in re.finditer(r"(\"(?:[^"\\]|\\.)*\"|'(?:[^\'\\]|\\.)*')", text):
            self._tag('string', m.start(), m.end())

        # numbers
        for m in re.finditer(r'\b\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?', text):
            self._tag('number', m.start(), m.end())

        # keywords
        for kw in KEYWORDS:
            for m in re.finditer(rf'\b{kw}\b', text):
                self._tag('keyword', m.start(), m.end())

        # operators
        for m in re.finditer(r'(<-|[+\-*/%^`&|~=<>!]+)', text):
            self._tag('operator', m.start(), m.end())

    def _tag(self, tag, start, end):
        self.editor.tag_add(tag, f'1.0+{start}c', f'1.0+{end}c')
        self.editor.tag_configure(tag, foreground=KEYWORD_COLORS[tag])

    def _write_output(self, text, tag=None):
        self.output.configure(state='normal')
        self.output.insert(tk.END, text, tag or ())
        self.output.see(tk.END)
        self.output.configure(state='disabled')

    def clear_output(self):
        self.output.configure(state='normal')
        self.output.delete('1.0', tk.END)
        self.output.configure(state='disabled')

    def new_file(self):
        self.editor.delete('1.0', tk.END)
        self.current_file = None
        self.root.title("Tempestissimo IDLE - Untitled")

    def open_file(self):
        path = filedialog.askopenfilename(
            filetypes=[('Tempestissimo', '*.tst'), ('All files', '*.*')])
        if path:
            self.load_file(path)

    def load_file(self, path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            messagebox.showerror("Error", str(e))
            return
        self.editor.delete('1.0', tk.END)
        self.editor.insert('1.0', content)
        self.current_file = path
        self.root.title(f"Tempestissimo IDLE - {path}")
        self._on_key()

    def save_file(self):
        if self.current_file:
            try:
                with open(self.current_file, 'w', encoding='utf-8') as f:
                    f.write(self.editor.get('1.0', 'end-1c'))
                self.status.configure(text=f"Saved {self.current_file}")
            except Exception as e:
                messagebox.showerror("Error", str(e))
        else:
            self.save_as()

    def save_as(self):
        path = filedialog.asksaveasfilename(
            defaultextension='.tst', filetypes=[('Tempestissimo', '*.tst')])
        if path:
            self.current_file = path
            self.save_file()

    def run_code(self):
        source = self.editor.get('1.0', 'end-1c')
        self.clear_output()
        self.interp = Interpreter()
        self.interp.interrupt_flag = False

        # capture print output
        old_stdout = sys.stdout
        capture = StringIO()

        def run():
            sys.stdout = capture
            try:
                self.interp.run_source(source)
            except (LexError, ParseError, TempestRuntimeError, TempestThrow) as e:
                self.root.after(0, lambda: self._write_output(f"\n{type(e).__name__}: {e}\n", 'err'))
            except SystemExit:
                pass
            except Exception as e:
                self.root.after(0, lambda: self._write_output(f"\nInternal error: {e}\n", 'err'))
            finally:
                sys.stdout = old_stdout
                self.root.after(0, flush)

        def flush():
            text = capture.getvalue()
            if text:
                self._write_output(text)
            self.status.configure(text="Run complete")

        threading.Thread(target=run, daemon=True).start()

    def stop_code(self):
        self.interp.interrupt_flag = True
        self.status.configure(text="Interrupt requested")

    def _on_repl_enter(self, event):
        line = self.repl_entry.get()
        if not line.strip():
            return
        self.repl_entry.delete(0, tk.END)
        self._repl_write(f">>> {line}\n")
        try:
            result = self.interp.run_source(line + "\n")
            if result is not None and not isinstance(result, TNull):
                self._repl_write(f"{result.repr_str()}\n", 'ok')
        except (LexError, ParseError, TempestRuntimeError, TempestThrow) as e:
            self._repl_write(f"{type(e).__name__}: {e}\n", 'err')
        except Exception as e:
            self._repl_write(f"Error: {e}\n", 'err')

    def _repl_write(self, text, tag=None):
        self.repl_out.configure(state='normal')
        self.repl_out.insert(tk.END, text, tag or ())
        self.repl_out.see(tk.END)
        self.repl_out.configure(state='disabled')


def launch(file=None):
    root = tk.Tk()
    app = IdleApp(root, file)
    root.mainloop()