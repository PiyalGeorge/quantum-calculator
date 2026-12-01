from urllib.parse import parse_qs, urlsplit
from calculator import pipeline
import json


class ApiError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _health(query, body):
    return {"status": "ok", "runtime": "qollab-pyodide",
            "max_qubits": pipeline.MAX_QUBITS}

def _examples(query, body):
    return {"examples": list(pipeline.EXAMPLES)}



def _calculate(query, body):
    expression = body.get("expression")
    if not isinstance(expression, str) or not expression.strip():
        raise ApiError(400, "expression is required")
    return pipeline.evaluate(expression)

_ROUTES = {
    ("GET", "/health"): _health,
    ("GET", "/examples"): _examples,
    ("POST", "/calculate"): _calculate,
}

def dispatch(method: str, path: str, body_json: str = "") -> str:
    parts = urlsplit(path)
    route = parts.path.rstrip("/") or "/"
    query = {k: v[-1] for k, v in parse_qs(parts.query).items()}
    body = json.loads(body_json) if body_json else {}
    try:
        handler = _ROUTES.get((method.upper(), route))
        if handler is None:
            raise ApiError(404, "Backend missing")
        return json.dumps({"status": 200, "body": handler(query, body)})
    except ApiError as exc:
        return json.dumps({"status": exc.status, "body": {"detail": exc.detail}})
    except (ValueError, KeyError) as exc:
        # pipeline.CalculatorError subclasses ValueError and lands here.
        return json.dumps({"status": 422, "body": {"detail": str(exc)}})