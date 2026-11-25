from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple


@dataclass
class Node: pass

@dataclass
class Program(Node):
    statements: List[Node] = field(default_factory=list)

@dataclass
class Let(Node):
    name: str = ''
    pattern: Optional[tuple] = None
    value: Node = None
    is_const: bool = False

@dataclass
class Assign(Node):
    target: Node = None
    op: Optional[str] = None
    value: Node = None

@dataclass
class FnDef(Node):
    name: str = ''
    params: List[Tuple[str, Any]] = field(default_factory=list)
    body: List[Node] = field(default_factory=list)
    is_static: bool = False
    is_operator: bool = False
    operator_sym: str = ''

@dataclass
class ClassDef(Node):
    name: str = ''
    parent: Optional[Node] = None
    body: List[Node] = field(default_factory=list)

@dataclass
class If(Node):
    condition: Node = None
    then_body: List[Node] = field(default_factory=list)
    elifs: List[Tuple[Node, List[Node]]] = field(default_factory=list)
    else_body: Optional[List[Node]] = None

@dataclass
class While(Node):
    condition: Node = None
    body: List[Node] = field(default_factory=list)

@dataclass
class For(Node):
    pattern: Any = None
    iterable: Node = None
    body: List[Node] = field(default_factory=list)

@dataclass
class Break(Node): pass

@dataclass
class Continue(Node): pass

@dataclass
class Return(Node):
    value: Optional[Node] = None

@dataclass
class Try(Node):
    body: List[Node] = field(default_factory=list)
    catch_var: Optional[str] = None
    catch_body: Optional[List[Node]] = None
    finally_body: Optional[List[Node]] = None

@dataclass
class Throw(Node):
    value: Node = None

@dataclass
class Import(Node):
    module: str = ''
    alias: Optional[str] = None

@dataclass
class FromImport(Node):
    module: str = ''
    names: List[Tuple[str, Optional[str]]] = field(default_factory=list)

@dataclass
class Match(Node):
    value: Node = None
    cases: List[Tuple[Any, List[Node]]] = field(default_factory=list)

@dataclass
class ExprStmt(Node):
    expr: Node = None

@dataclass
class Literal(Node):
    value: Any = None

@dataclass
class InterpolatedString(Node):
    parts: List[Any] = field(default_factory=list)

@dataclass
class Ident(Node):
    name: str = ''

@dataclass
class This(Node): pass

@dataclass
class Super(Node): pass

@dataclass
class Binary(Node):
    left: Node = None
    op: str = ''
    right: Node = None

@dataclass
class Unary(Node):
    op: str = ''
    operand: Node = None

@dataclass
class Call(Node):
    callee: Node = None
    args: List[Node] = field(default_factory=list)

@dataclass
class Index(Node):
    obj: Node = None
    index: Node = None

@dataclass
class Slice(Node):
    obj: Node = None
    start: Optional[Node] = None
    end: Optional[Node] = None
    step: Optional[Node] = None

@dataclass
class Member(Node):
    obj: Node = None
    name: str = ''

@dataclass
class Lambda(Node):
    params: List[Tuple[str, Any]] = field(default_factory=list)
    body: Any = None
    is_expr: bool = False

@dataclass
class ListLit(Node):
    elements: List[Node] = field(default_factory=list)

@dataclass
class DictLit(Node):
    pairs: List[Tuple[Node, Node]] = field(default_factory=list)

@dataclass
class PairLit(Node):
    first: Node = None
    second: Node = None

@dataclass
class Ternary(Node):
    condition: Node = None
    then_expr: Node = None
    else_expr: Node = None