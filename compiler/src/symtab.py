"""Symbol table, SysY2022 type system, and C-exact numeric helpers (Task 4.4)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
import struct
from typing import Any

from .ast_nodes import BaseType
from .errors import SourcePos


# ============================================================
# SysY2022 32-bit exact numeric helpers (int32 & float32)
# ============================================================

def to_i32(val: int | float) -> int:
    """Convert numeric value to 32-bit signed integer (float truncates toward zero)."""
    n = int(val)
    n &= 0xFFFFFFFF
    if n >= 0x80000000:
        n -= 0x100000000
    return n


def c_div_i32(a: int, b: int) -> int:
    """32-bit signed integer division truncating toward zero (C/SysY semantics)."""
    sign = -1 if (a < 0) ^ (b < 0) else 1
    return to_i32(sign * (abs(a) // abs(b)))


def c_mod_i32(a: int, b: int) -> int:
    """32-bit signed integer remainder matching C/SysY truncating division."""
    q = c_div_i32(a, b)
    return to_i32(a - q * b)


def to_f32(val: int | float) -> float:
    """Round a numeric value to IEEE-754 single-precision float32."""
    return struct.unpack("f", struct.pack("f", float(val)))[0]


# ============================================================
# Type representation
# ============================================================

@dataclass(frozen=True)
class Type:
    """SysY2022 static type: scalar, void, or (possibly parameter-decayed) array."""

    base: BaseType
    dims: tuple[int | None, ...] = ()
    is_const: bool = False

    @property
    def rank(self) -> int:
        return len(self.dims)

    @property
    def is_scalar(self) -> bool:
        return len(self.dims) == 0

    @property
    def is_array(self) -> bool:
        return len(self.dims) > 0

    @property
    def is_void(self) -> bool:
        return self.base == BaseType.VOID and self.is_scalar

    @property
    def is_unknown(self) -> bool:
        return self.base == BaseType.UNKNOWN

    @property
    def is_int(self) -> bool:
        return self.base == BaseType.INT and self.is_scalar

    @property
    def is_float(self) -> bool:
        return self.base == BaseType.FLOAT and self.is_scalar

    @property
    def is_numeric(self) -> bool:
        return self.is_scalar and self.base in (BaseType.INT, BaseType.FLOAT)

    @property
    def total_elements(self) -> int:
        total = 1
        for d in self.dims:
            if d is None:
                raise ValueError("Cannot compute total_elements for parameter array with unknown outer dim.")
            total *= d
        return total

    def without_const(self) -> Type:
        return Type(base=self.base, dims=self.dims, is_const=False)

    def subscript(self, count: int = 1) -> Type:
        return Type(base=self.base, dims=self.dims[count:], is_const=self.is_const)

    def format(self) -> str:
        qual = "const " if self.is_const else ""
        dim_str = "".join("[]" if d is None else f"[{d}]" for d in self.dims)
        return f"{qual}{self.base.value}{dim_str}"


TYPE_INT = Type(BaseType.INT)
TYPE_FLOAT = Type(BaseType.FLOAT)
TYPE_VOID = Type(BaseType.VOID)
TYPE_UNKNOWN = Type(BaseType.UNKNOWN)


def can_assign_scalar(src: Type, dst_base: BaseType) -> bool:
    """Whether scalar `src` can be implicitly converted to scalar `dst_base`."""
    return src.is_numeric and dst_base in (BaseType.INT, BaseType.FLOAT)


def matches_param_type(arg: Type, param: Type) -> bool:
    """Check whether argument type `arg` is valid for formal parameter `param`."""
    if arg.is_unknown or param.is_unknown:
        return True
    if param.is_scalar:
        return arg.is_numeric and param.is_numeric
    # Array parameter: must be array of identical base type and trailing dimensions
    if not arg.is_array:
        return False
    if arg.base != param.base:
        return False
    if len(arg.dims) != len(param.dims):
        return False
    return arg.dims[1:] == param.dims[1:]


# ============================================================
# Symbol & Scope Stack
# ============================================================

class SymbolKind(Enum):
    VAR = "var"
    CONST = "const"
    PARAM = "param"
    FUNC = "func"


@dataclass
class Symbol:
    """Symbol table entry for variables, constants, parameters, and functions."""

    name: str
    kind: SymbolKind
    sym_type: Type
    pos: SourcePos
    is_global: bool = False
    # For FUNC symbols:
    param_types: list[Type] = field(default_factory=list)
    is_builtin: bool = False
    # For CONST symbols (compile-time evaluated values):
    const_scalar: int | float | None = None
    const_array: list[int | float] | None = None
    # Normalized flattened initializer list for VAR/CONST arrays or scalar init
    flat_init: list[Any] | None = None
    # Assigned during IR generation (e.g., "@g" or "%x.1")
    ir_name: str = ""
    # True when symbol is a function parameter passed as an opaque pointer (array param)
    is_ptr_param: bool = False


class ScopeStack:
    """Lexical scope stack supporting nested blocks and inner-to-outer lookup."""

    def __init__(self) -> None:
        self._scopes: list[dict[str, Symbol]] = [{}]
        self.all_symbols: list[Symbol] = []

    @property
    def depth(self) -> int:
        return len(self._scopes) - 1

    @property
    def is_global(self) -> bool:
        return len(self._scopes) == 1

    def push_scope(self) -> None:
        self._scopes.append({})

    def pop_scope(self) -> dict[str, Symbol]:
        if len(self._scopes) <= 1:
            raise RuntimeError("Cannot pop global scope.")
        return self._scopes.pop()

    def declare(self, sym: Symbol) -> bool:
        """Insert symbol in current (innermost) scope. Returns False if duplicate."""
        top = self._scopes[-1]
        if sym.name in top:
            return False
        top[sym.name] = sym
        self.all_symbols.append(sym)
        return True

    def lookup_current(self, name: str) -> Symbol | None:
        return self._scopes[-1].get(name)

    def lookup(self, name: str) -> Symbol | None:
        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]
        return None

    def register_builtins(self) -> None:
        """Pre-register the 10 SysY2022 runtime I/O functions in global scope."""
        zero_pos = SourcePos(0, 0)
        int_arr = Type(BaseType.INT, dims=(None,))
        float_arr = Type(BaseType.FLOAT, dims=(None,))
        builtins: list[tuple[str, Type, list[Type]]] = [
            ("getint", TYPE_INT, []),
            ("getch", TYPE_INT, []),
            ("getfloat", TYPE_FLOAT, []),
            ("getarray", TYPE_INT, [int_arr]),
            ("getfarray", TYPE_INT, [float_arr]),
            ("putint", TYPE_VOID, [TYPE_INT]),
            ("putch", TYPE_VOID, [TYPE_INT]),
            ("putfloat", TYPE_VOID, [TYPE_FLOAT]),
            ("putarray", TYPE_VOID, [TYPE_INT, int_arr]),
            ("putfarray", TYPE_VOID, [TYPE_INT, float_arr]),
        ]
        for name, ret_type, param_types in builtins:
            self.declare(
                Symbol(
                    name=name,
                    kind=SymbolKind.FUNC,
                    sym_type=ret_type,
                    pos=zero_pos,
                    is_global=True,
                    param_types=param_types,
                    is_builtin=True,
                    ir_name=f"@{name}",
                )
            )
