"""Structured errors (ADR-037, sách BTC ch.8 §8.4): `{"error": code, "message": text}`, never internals."""

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger(__name__)

CODES = {
    400: "invalid_request",
    401: "unauthorized",
    404: "not_found",
    409: "action_resolved",
    422: "invalid_request",
    429: "rate_limited",
    502: "llm_error",
    503: "agent_unavailable",
    504: "agent_timeout",
}


def api_error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"error": code, "message": message})


def install(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_error(_request: Request, exc: StarletteHTTPException):
        if isinstance(exc.detail, dict) and "error" in exc.detail:
            body = exc.detail
        else:
            body = {"error": CODES.get(exc.status_code, "error"), "message": str(exc.detail)}
        return JSONResponse(status_code=exc.status_code, content=body, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def invalid(_request: Request, exc: RequestValidationError):
        fields = ", ".join(".".join(str(x) for x in e["loc"][1:]) for e in exc.errors()) or "body"
        return JSONResponse(
            status_code=422, content={"error": "invalid_request", "message": f"Dữ liệu gửi lên không hợp lệ: {fields}"}
        )

    @app.exception_handler(Exception)
    async def unexpected(_request: Request, exc: Exception):
        log.error("unhandled error: %s", type(exc).__name__, exc_info=exc)
        return JSONResponse(
            status_code=500, content={"error": "internal_error", "message": "Lỗi hệ thống. Vui lòng thử lại sau."}
        )
