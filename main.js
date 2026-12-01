import {apiGet, apiPost} from "./ui/api.js";

const MAX_LENGTH = 120;

let expression = "";
let busy = false;

// Qollab may evaluate this module before index.html is mounted, so wait for it.
function boot() {
  if (!document.getElementById("keypad") || !document.getElementById("result")) {
    setTimeout(boot, 150);
    return;
  }
  bindKeypad();
  bindKeyboard();
  bindExamples();
  renderExpression();
  checkConnection();
  loadExamples();
  console.log("Quantum Calculator ready: click the keypad, then press = to run the circuits.");
}
boot();

// ---------------------------------------------------------------------------
// Expression editing
// ---------------------------------------------------------------------------
function renderExpression() {
  document.getElementById("expression").textContent = expression || "0";
}

function insert(text) {
  if (expression.length + text.length > MAX_LENGTH) return;
  expression += text;
  renderExpression();
}

function backspace() {
  expression = expression.slice(0, -1);
  renderExpression();
}

function clearAll() {
  expression = "";
  setResult("", false);
  setMeta("");
  renderExpression();
}

function bindKeypad() {
  document.getElementById("keypad").addEventListener("click", event => {
    const button = event.target.closest("button");
    if (!button || busy) return;

    if (button.dataset.insert !== undefined) {
      insert(button.dataset.insert);
      return;
    }
    if (button.dataset.action === "clear") clearAll();
    else if (button.dataset.action === "backspace") backspace();
    else if (button.dataset.action === "equals") calculate();
  });
}

function bindKeyboard() {
  document.addEventListener("keydown", event => {
    if (busy || isTypingTarget(event.target)) return;
    const key = event.key;

    if (/^[0-9]$/.test(key) || "+-*/()".includes(key)) {
      insert(key);
    } else if (key === "Enter" || key === "=") {
      event.preventDefault();
      calculate();
    } else if (key === "Backspace") {
      event.preventDefault();
      backspace();
    } else if (key === "Escape") {
      clearAll();
    }
  });
}

function isTypingTarget(target) {
  if (!target) return false;
  if (target.isContentEditable) return true;
  return ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}

// ---------------------------------------------------------------------------
// Running the circuits
// ---------------------------------------------------------------------------
async function calculate() {
  if (busy || !expression.trim()) return;

  setBusy(true);
  setStatus("Building circuits");
  setMeta("simulating\u2026");

  try {
    const data = await apiPost("/calculate", {expression});
    setResult(String(data.result), false);
    setMeta(`${data.total_qubits} qubits total \u00b7 ${data.elapsed_ms} ms`);
    renderTrace(data.trace, data.elapsed_ms);
    setStatus("Ready", "ok");
  } catch (error) {
    setResult(error.message || "calculation failed", true);
    setMeta("");
    renderTrace([], 0);
    setStatus(error.message, "error");
  } finally {
    setBusy(false);
  }
}

function setBusy(value) {
  busy = value;
  document.querySelectorAll("#keypad button").forEach(button => {
    button.disabled = value;
  });
}

function setResult(text, isError) {
  const node = document.getElementById("result");
  node.textContent = text;
  node.classList.toggle("is-error", Boolean(isError));
}

function setMeta(text) {
  document.getElementById("calc-meta").textContent = text;
}

function setStatus(message, tone = "neutral") {
  const status = document.getElementById("status");
  if (!status) return;
  status.textContent = message;
  status.dataset.tone = tone;
}

// ---------------------------------------------------------------------------
// Circuit trace table
// ---------------------------------------------------------------------------
function renderTrace(trace, elapsedMs) {
  const body = document.getElementById("trace-body");
  const summary = document.getElementById("trace-summary");
  body.replaceChildren();

  if (!trace.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 7;
    cell.className = "trace-empty";
    cell.textContent = "no circuits run";
    row.appendChild(cell);
    body.appendChild(row);
    summary.textContent = "no circuits run yet";
    return;
  }

  for (const record of trace) {
    const row = document.createElement("tr");
    const cells = [
      [record.op, "trace-op"],
      [record.operands.join(", "), ""],
      [record.result, ""],
      [record.qubits, ""],
      [record.depth, ""],
      [record.gates, ""],
      [record.backend, "trace-backend"],
    ];
    for (const [value, className] of cells) {
      const cell = document.createElement("td");
      // textContent, never innerHTML: backend values render as plain text.
      cell.textContent = String(value);
      if (className) cell.className = className;
      row.appendChild(cell);
    }
    body.appendChild(row);
  }

  const plural = trace.length === 1 ? "circuit" : "circuits";
  summary.textContent = `${trace.length} ${plural} \u00b7 ${elapsedMs} ms`;
}

// ---------------------------------------------------------------------------
// Examples and health
// ---------------------------------------------------------------------------
function bindExamples() {
  document.getElementById("load-example").addEventListener("click", () => {
    const select = document.getElementById("example-select");
    if (!select.value) return;
    expression = select.value;
    renderExpression();
    calculate();
  });
}

async function loadExamples() {
  const select = document.getElementById("example-select");
  const button = document.getElementById("load-example");
  try {
    const data = await apiGet("/examples");
    const examples = Array.isArray(data.examples) ? data.examples : [];
    select.replaceChildren();
    for (const example of examples) {
      const option = document.createElement("option");
      option.value = example.expression;
      option.textContent = `${example.expression}  (${example.label})`;
      select.appendChild(option);
    }
    const hasExamples = examples.length > 0;
    select.disabled = !hasExamples;
    button.disabled = !hasExamples;
  } catch {
    select.disabled = true;
    button.disabled = true;
  }
}

async function checkConnection() {
  try {
    const health = await apiGet("/health");
    const budget = document.getElementById("qubit-budget");
    if (budget && health.max_qubits) budget.textContent = String(health.max_qubits);
    setStatus("Ready", "ok");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

// Keep this run alive. Qollab tears the session down once main.js returns,
// which would stop the Python backend answering. Press Stop to end it.
console.log("Session is live: the Qiskit backend stays reachable until you press Stop.");
await new Promise(() => {});