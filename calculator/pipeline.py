from __future__ import annotations

from __future__ import annotations
import re, time
from dataclasses import dataclass, field
from qiskit import QuantumCircuit, QuantumRegister
from calculator.bridge import (
    add_const, add_registers,
    encode_int, mul_const,
    mul_registers, read_register, register_indices,
    signed_width, sub_const, sub_registers,
    to_signed,
)

MAX_QUBITS=18
MAX_EXPRESSION_LENGTH=120
SHOTS =512

EXAMPLES = [
    {"expression": "12 + 5", "label": "Addition"},
    {"expression": "40 - 57", "label": "Negative result"},
    {"expression": "7 * 6", "label": "Multiplication"},
    {"expression": "100 / 7", "label": "Integer division"},
    {"expression": "2 + 3 * 4", "label": "Operator precedence"},
    {"expression": "(7 * 3 - 4) / 5", "label": "Parentheses"},
    {"expression": "-8 + 20", "label": "Unary minus"},
]


class CalculatorError(ValueError):
    """ValueError subclass so service.dispatch reports it as a 422."""


@dataclass
class OpRecord:
    op:str
    operands:tuple
    result:int
    qubits:int
    depth:int
    gates:int
    backend:str

    def payload(self)->dict:
        return {
            "op":self.op,
            "operands":list(self.operands),
            "result":self.result,
            "qubits":self.qubits,
            "depth":self.depth,
            "gates":self.gates,
            "backend": self.backend,
        }

@dataclass
class QuantumCalculator:
    shots:int = SHOTS
    max_qubits:int = MAX_QUBITS
    trace:list = field(default_factory=list)

    def _budget(self, qubits:int, op:str)-> None:
        if qubits > self.max_qubits:
            raise CalculatorError(
                f"{op} needs {qubits} qubits, over the {self.max_qubits} "
                f"budget. Try smaller numbers."
            )

    def _record(self, qc:QuantumCircuit, op:str, operands: tuple,result: int, backend:str)->int:
        self.trace.append(OpRecord(op, operands, result, qc.num_qubits,qc.depth(), qc.size(), backend))
        return result

    def add(self, a:int, b: int)->int:
        n = signed_width(a,b,a+b)
        if 2*n <=self.max_qubits:
            reg_a,reg_b = QuantumRegister(n,"a"),QuantumRegister(n,"b")
            qc = QuantumCircuit(reg_a, reg_b)
            qc.compose(encode_int(n, a), qubits=list(reg_a), inplace=True)
            qc.compose(encode_int(n, b), qubits=list(reg_b), inplace=True)
            qc.compose(add_registers(n), inplace=True)
            out,backend =register_indices(qc, reg_b),"add_registers"
        else:
            self._budget(n, "addition")
            qc = QuantumCircuit(n)
            qc.compose(encode_int(n, a),inplace=True)
            qc.compose(add_const(n, b),inplace=True)
            out,backend=list(range(n)),"add_const"
        raw=read_register(qc,out,self.shots)
        return self._record(qc,"add",(a, b), to_signed(raw, n), backend)

    def subtract(self, a: int, b: int) -> int:
        n = signed_width(a, b, a - b)
        if 2 * n <= self.max_qubits:
            reg_a, reg_b = QuantumRegister(n, "a"), QuantumRegister(n, "b")
            qc = QuantumCircuit(reg_a, reg_b)
            qc.compose(encode_int(n, b), qubits=list(reg_a), inplace=True)
            qc.compose(encode_int(n, a), qubits=list(reg_b), inplace=True)
            qc.compose(sub_registers(n), inplace=True)
            out, backend = register_indices(qc, reg_b), "sub_registers"
        else:
            self._budget(n, "subtraction")
            qc = QuantumCircuit(n)
            qc.compose(encode_int(n, a), inplace=True)
            qc.compose(sub_const(n, b), inplace=True)
            out, backend = list(range(n)), "sub_const"
        raw=read_register(qc,out,self.shots)
        return self._record(qc, "sub", (a, b), to_signed(raw, n), backend)

    def multiply(self, a: int, b: int) -> int:
        """a * b"""
        n = signed_width(a, b, a * b)

        if 3 * n <= self.max_qubits:
            reg_a = QuantumRegister(n, "a")
            reg_b = QuantumRegister(n, "b")
            reg_out = QuantumRegister(n, "out")
            qc = QuantumCircuit(reg_a, reg_b, reg_out)
            qc.compose(encode_int(n, a), qubits=list(reg_a), inplace=True)
            qc.compose(encode_int(n, b), qubits=list(reg_b), inplace=True)
            qc.compose(mul_registers(n), inplace=True)
            backend="mul_registers"
        else:
            self._budget(2 * n, "multiplication")
            reg_a = QuantumRegister(n, "a")
            reg_out = QuantumRegister(n, "out")
            qc = QuantumCircuit(reg_a, reg_out)
            qc.compose(encode_int(n, a), qubits=list(reg_a), inplace=True)
            qc.compose(mul_const(n, b), inplace=True)
            backend="mul_const"
        raw=read_register(qc, register_indices(qc, reg_out), self.shots)
        return self._record(qc, "mul", (a, b), to_signed(raw, n), backend)

    def divide(self, a: int, b: int) -> int:
        """Integer a / b , float wont work"""
        if b == 0:
            raise CalculatorError("division by zero")
        if a < 0 or b < 0:
            raise CalculatorError("division needs non-negative operands")
        quotient,remainder,last = 0, 0, None
        for i in reversed(range(max(a.bit_length(), 1))):
            remainder = (remainder << 1) | ((a >> i) & 1)
            fits, difference, last = self._compare_subtract(remainder, b)
            if fits:
                remainder = difference
                quotient |= 1 << i
        return self._record(last, "div", (a, b), quotient,
                            "long division / sub_const")

    def _compare_subtract(self, value: int, divisor: int) -> tuple:
        """One division step: does `divisor` fit into `value`, and what remains?"""
        n = max(value.bit_length(), divisor.bit_length(), 1) + 1
        self._budget(n, "division step")
        qc = QuantumCircuit(n)
        qc.compose(encode_int(n, value), inplace=True)
        qc.compose(sub_const(n, divisor), inplace=True)
        raw = read_register(qc, list(range(n)), self.shots)
        borrowed = bool((raw >> (n - 1)) & 1)  # sign bit set => value < divisor
        return (not borrowed), raw, qc

    def negate(self, a: int) -> int:
        return self.subtract(0, a)

_TOKEN_RE = re.compile(r"\s*(\d+|[-+*/()])")

def tokenize(expression: str) -> list:
    tokens, pos, text = [], 0, expression.strip()
    while pos < len(text):
        match = _TOKEN_RE.match(text, pos)
        if not match:
            raise CalculatorError(f"unexpected character {text[pos]!r}")
        tokens.append(match.group(1))
        pos = match.end()
    if not tokens:
        raise CalculatorError("empty expression")
    return tokens

class _Parser:

    def __init__(self, expression: str, calc: QuantumCalculator):
        self.tokens = tokenize(expression)
        self.pos = 0
        self.calc = calc

    def _peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _next(self) -> str:
        token = self._peek()
        if token is None:
            raise CalculatorError("unexpected end of expression")
        self.pos += 1
        return token

    def parse(self) -> int:
        value = self._expr()
        if self.pos != len(self.tokens):
            raise CalculatorError(f"unexpected token {self.tokens[self.pos]!r}")
        return value

    def _expr(self) -> int:
        value = self._term()
        while self._peek() in ("+", "-"):
            op = self._next()
            rhs = self._term()
            value = (self.calc.add(value, rhs) if op == "+"
                     else self.calc.subtract(value, rhs))
        return value

    def _term(self) -> int:
        value = self._unary()
        while self._peek() in ("*", "/"):
            op = self._next()
            rhs = self._unary()
            value = (self.calc.multiply(value, rhs) if op == "*"
                     else self.calc.divide(value, rhs))
        return value

    def _unary(self) -> int:
        if self._peek() == "-":
            self._next()
            return self.calc.negate(self._unary())
        return self._atom()

    def _atom(self) -> int:
        token = self._next()
        if token == "(":
            value = self._expr()
            if self._next() != ")":
                raise CalculatorError("missing closing parenthesis")
            return value
        if not token.isdigit():
            raise CalculatorError(f"expected a number, got {token!r}")
        return int(token)

def evaluate(expression:str)->dict:
    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise CalculatorError(
            f"expression longer than {MAX_EXPRESSION_LENGTH} characters")

    calc = QuantumCalculator()
    started = time.perf_counter()
    try:
        result = _Parser(expression, calc).parse()
    except RecursionError:
        raise CalculatorError("expression nested too deeply")
    elapsed_ms = (time.perf_counter() - started) * 1000.0

    return {
        "expression": expression,
        "result": result,
        "elapsed_ms": round(elapsed_ms, 1),
        "total_qubits": sum(record.qubits for record in calc.trace),
        "max_qubits": MAX_QUBITS,
        "trace": [record.payload() for record in calc.trace],
    }

