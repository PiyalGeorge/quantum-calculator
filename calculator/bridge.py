import numpy as np

from qiskit import QuantumCircuit, QuantumRegister
from qiskit.circuit.library import MCPhaseGate
from qiskit.quantum_info import Statevector

TWO_PI = 2.0 * np.pi

def qft(n: int, name: str="QFT") -> QuantumCircuit:
    qc = QuantumCircuit(n, name=name)
    for j in reversed(range(n)):
        qc.h(j)
        for k in reversed(range(j)):
            qc.cp(np.pi / 2**(j-k), j, k)
    for i in range(n//2):
        qc.swap(i, n-i-1)
    return qc

def inverse_qft(n:int) -> QuantumCircuit:
    return qft(n, name="IQFT").inverse()

def encode_int(n:int, value:int) -> QuantumCircuit:
    qc = QuantumCircuit(n, name=f"|{value}>")
    bits = value%(1<<n)
    for b in range(n):
        if (bits>>b) & 1:
            qc.x(b)
    return qc

def register_indices(qc: QuantumCircuit, register: QuantumRegister) -> list:
    return [qc.find_bit(q).index for q in register]

def read_register(qc: QuantumCircuit, qubits: list, shots: int=1024) -> int:
    state = Statevector.from_instruction(qc)
    counts = state.sample_counts(shots, qargs=list(qubits))
    return int(max(counts, key=counts.get), 2)

def to_signed(value: int, n:int) -> int:
    return value - (1<<n) if value >= (1<< (n-1)) else value

def signed_width(*values:int, minimum:int=2) -> int:
    n = minimum
    while not all(-(1<<(n-1)) <= v < (1<<(n-1)) for v in values):
        n+= 1
    return n

def _phase_angles(n:int, addend:int):
    addend %= 1<<n
    for j in range(n):
        angle = (TWO_PI * addend * (1<<j)/(1<<n))% TWO_PI
        if not (np.isclose(angle, 0.0) or np.isclose(angle, TWO_PI)):
            yield j, angle

def add_const(n:int, addend:int) -> QuantumCircuit:
    qc = QuantumCircuit(n, name=f"+{addend}")
    qc.compose(qft(n), inplace=True)
    for j,angle in _phase_angles(n, addend):
        qc.p(angle, j)
    qc.compose(inverse_qft(n), inplace=True)
    return qc


def sub_const(n:int, subtrahend: int)->QuantumCircuit:
    qc=add_const(n, -subtrahend)
    qc.name=f"-{subtrahend}"
    return qc

def add_registers(n:int)->QuantumCircuit:
    a = QuantumRegister(n, "a")
    b = QuantumRegister(n, "b")
    qc = QuantumCircuit(a, b, name="b+=a")
    qc.compose(qft(n), qubits=list(b), inplace=True)
    for j in range(n):
        for k in range(n):
            if j+k >= n:
                continue
            qc.cp(TWO_PI*(1<<(j+k)) / (1<<n), a[k], b[j])
    qc.compose(inverse_qft(n), qubits=list(b), inplace=True)
    return qc

def sub_registers(n:int) -> QuantumCircuit:
    qc = add_registers(n).inverse()
    qc.name = "b-=a"
    return qc

def mul_const(n:int, multiplier:int) -> QuantumCircuit:
    a=QuantumRegister(n, "a")
    out = QuantumRegister(n, "out")
    qc = QuantumCircuit(a, out, name=f"out+=a*{multiplier}")
    qc.compose(qft(n), qubits=list(out), inplace=True)
    for k in range(n):
        for j, angle in _phase_angles(n, (multiplier << k)):
            qc.cp(angle, a[k], out[j])
    qc.compose(inverse_qft(n), qubits=list(out), inplace=True)
    return qc

def mul_registers(n: int)->QuantumCircuit:
    a = QuantumRegister(n, "a")
    b = QuantumRegister(n, "b")
    out = QuantumRegister(n, "out")
    qc = QuantumCircuit(a, b, out, name="out+=a*b")
    qc.compose(qft(n), qubits=list(out), inplace=True)
    for j in range(n):
        for k in range(n):
            for m in range(n):
                weight = j+k+m
                if weight>=n:
                    continue
                qc.append(MCPhaseGate(TWO_PI * (1<<weight) / (1<<n), 2), [a[j], b[k], out[m]])
    qc.compose(inverse_qft(n), qubits=list(out), inplace=True)
    return qc
