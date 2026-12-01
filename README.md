# Quantum Calculator on Qollab

> 🏆 Submitted to the **QOLLAB × IonQ Global Quantum Hackathon 2026**

A four-function calculator whose arithmetic is executed by **real quantum circuits**. Every `+`, `-`, `*` and `/` is compiled to a Qiskit circuit built on the **Quantum Fourier Transform** and simulated in the browser through Pyodide.

Python's own operators are used only for parsing, register sizing and the classical control flow of long division, never to produce an answer that gets reported.

This project began as a fork of [QCFlows: Multi-file Example](https://qollab.xyz/u/qollab/qcflows-multifile) by qollab, which itself was derived from [QCFlows](https://qollab.xyz/u/itaborala/qcflows) by Itaborala, Eelvex, and IosifinaAngelidi (MIT license).
The D3 frontend from [QCFlows-frontend-qollab](https://github.com/Itaborala/QCFlows-frontend-qollab) has also been utilized in this project.

## 🎥 Demonstration Video

See the Quantum Calculator in action:
[Link to Demo Video](https://1drv.ms/v/c/12dbd2280b90c63a/IQDQdQNCdnrSSqUqnM2dLDn6AWVkqU0FYxHdVy68DSQb5kQ?e=oOMlCg
)

## 🌍 Hackathon Submission

This project was developed as part of the **QOLLAB × IonQ Global Quantum Hackathon 2026**.

## 🔗 Project Links

### View on Qollab

https://qollab.xyz/u/priyal/quantum-calculator

### Run the Project

https://qollab.xyz/u/priyal/quantum-calculator#run

The application runs directly inside the Qollab environment using the built-in simulator, with no local installation required.

## 🙌 Attribution

This effort is supported by **Qollab** and **IonQ** as part of the QOLLAB × IonQ Global Quantum Hackathon 2026.

## What it shows

The point is not speed. A CPU beats this by orders of magnitude. The point is that integer arithmetic can be done *entirely in the phase domain*, with no logic gates and no ripple-carry chain.

- **Keypad and display** for integer expressions with `+ - * /`, parentheses and unary minus, with standard operator precedence.
- **Circuit trace panel** listing every circuit that actually ran: operation, operands, result, qubit count, circuit depth, gate count and which backend routine handled it.
- **Two backends per operation.** Addition and multiplication each have a fully quantum form (both operands in superposable registers) and a cheaper constant form. The app picks the richer one when the qubit budget allows and tells you which it used.

## How to use it

1. Press **Run** in the Qollab toolbar and pick the **Built-in simulator**. No credits are spent.
2. Click the keypad, or type digits and `+ - * / ( )` directly. `Enter` evaluates, `Backspace` deletes, `Escape` clears.
3. Press **=**. The result appears, and the Quantum circuits panel fills with the circuits that produced it.
4. Under **Examples**, pick an expression and press **Load** to run it immediately.

The run stays live after loading so the Python backend keeps answering; press **Stop** in the Qollab toolbar when you are done.

## How it works

The adder is the whole trick. With the little-endian QFT

```
QFT|a> = (1/sqrt(N)) * sum_k exp(2*pi*i * a*k / N) |k>,    N = 2**n
```

applying the phase `p(2*pi * b * 2**j / N)` to qubit `j` multiplies basis state `|k>` by `exp(2*pi*i * b*k / N)`, turning `QFT|a>` into `QFT|(a+b) mod N>`. So

```
QFT  ->  phase rotations  ->  QFT-dagger
```

is an adder. Carries are never computed; they fall out of phase wrap-around. Every other operation is that adder in disguise:

| Operation | Method | Qubits |
| --- | --- | --- |
| `+` | Draper adder, two quantum registers | 2n |
| `-` | the adder run backwards (`.inverse()`) | 2n |
| `*` | controlled shift-and-add, doubly-controlled phases | 3n |
| `/` | binary long division on a quantum comparator | n+1 per step |

Division is the one hybrid: each step subtracts in a register one bit wider than the operands, and the extra top qubit comes back set exactly when the subtraction underflowed. That is the comparison the algorithm needs. The shifting and bit tests around it are classical, so this is a quantum ALU under classical control rather than a fully coherent divider.

Registers hold two's-complement integers mod `2**n`, so negatives work for free on `+`, `-` and `*`.

## Layout

```
index.html              page markup (body only, no script tags)
main.css                styles
main.js                 entry point: keypad, keyboard, rendering
ui/api.js               apiGet/apiPost, calls calculator.service directly
calculator/service.py   HTTP-style routes as one dispatch(method, path, body)
calculator/pipeline.py  expression parser and the calculator ALU
calculator/bridge.py    QFT arithmetic primitives
```

### Routes

| Method | Path | Returns |
| --- | --- | --- |
| GET | `/health` | status and the qubit budget |
| GET | `/examples` | the example expressions for the sidebar |
| POST | `/calculate` | `{result, elapsed_ms, total_qubits, trace[]}` |

Three Qollab runtime rules shape the structure:

- **JS can import Python.** `ui/api.js` does `import * as service from 'calculator.service'`, so the frontend calls `apiPost('/calculate', ...)` as if a server were there. Only JSON strings cross the boundary, which avoids proxy conversion.
- **No script tags.** `index.html` holds body markup only; Qollab mounts it and loads `main.js` itself.
- **The run must stay alive.** `main.js` ends with `await new Promise(() => {})`, because Qollab tears the session down once the module returns and the Python backend would stop answering.

## Limits

- **Integers only.** No decimals or fractions.
- **Division truncates** and requires non-negative operands.
- **18-qubit budget.** Pyodide simulates the statevector in WebAssembly, where both memory and time double per qubit. Multiplication is the expensive case: a product needing `n` bits costs up to `3n` qubits, so products stay under roughly ±250. Oversized inputs are rejected with a clear message rather than hanging.
- **Simulation only.** Circuit depth is far beyond what current noisy hardware could survive.
- **No speedup.** QFT arithmetic earns its keep as a subroutine inside algorithms like Shor's, not as a calculator. This is a correct demonstration of quantum arithmetic, not a performance claim.

## Credits

Built on the [QCFlows: Multi-file Example](https://qollab.xyz/u/qollab/qcflows-multifile) by qollab, which itself was derived from [QCFlows](https://qollab.xyz/u/itaborala/qcflows) by Itaborala, Eelvex, and IosifinaAngelidi (MIT license). The in-process `dispatch()` transport and the JS/Python module bridge are their; the arithmetic and UI here are new.