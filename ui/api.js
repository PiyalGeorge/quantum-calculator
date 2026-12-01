// Calculator API client, Qollab edition.
// The original client sent fetch() requests to a FastAPI server. On Qollab the
// same routes are served in-process by calculator/service.py (Pyodide), so every
// call below is a direct Python function call. Paths and payloads are unchanged,
// which keeps main.js identical to the hosted app at app.calculator.net.
import * as service from 'calculator.service';

async function request(method, path, payload) {
  const body = payload === undefined ? "" : JSON.stringify(payload);
  const raw = await service.dispatch(method, path, body);
  const {status, body: data} = JSON.parse(String(raw));
  if (status >= 400) {
    const message = data?.detail || data?.message;
    throw new Error(typeof message === "string" && message.length <= 140 ? message : `HTTP ${status}`);
  }
  return data;
}

export function getApiBase() {
  return "calculator.service (in-browser)";
}

export async function apiGet(path) {
  return request("GET", path);
}

export async function apiPost(path, payload) {
  return request("POST", path, payload);
}
