"""Guard against drift between docs/api-contract.md and the real routes."""

import re
from pathlib import Path

from src.main import app

CONTRACT = Path(__file__).resolve().parents[2] / "docs" / "api-contract.md"


def _documented_endpoints() -> set[tuple[str, str]]:
    text = CONTRACT.read_text(encoding="utf-8")
    rows = re.findall(r"^\| `(GET|POST|PUT|PATCH|DELETE) (/[^`\s]*)` \|", text, re.MULTILINE)
    return {(method, path) for method, path in rows}


def _real_endpoints() -> set[tuple[str, str]]:
    # Read the OpenAPI schema: newer FastAPI keeps included routers nested instead of flat APIRoutes.
    return {(method.upper(), path) for path, ops in app.openapi()["paths"].items() for method in ops}


def test_contract_lists_endpoints():
    assert _documented_endpoints(), "no endpoints parsed from docs/api-contract.md"


def test_contract_matches_routes():
    documented = _documented_endpoints()
    real = _real_endpoints()
    assert documented - real == set(), "documented but not implemented"
    assert real - documented == set(), "implemented but not documented"
