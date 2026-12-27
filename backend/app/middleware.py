"""Structured JSON logging, request-ID tracing, and global rate-limit middleware."""

from __future__ import annotations

import json
import logging
import time
import uuid
from collections import defaultdict, deque
from typing import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("quickstock")


def configure_structured_logging(level: str = "INFO") -> None:
    if logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False


class RequestLoggingAndRateLimitMiddleware(BaseHTTPMiddleware):
    """Logs structured JSON per request and enforces a global per-IP rate cap."""

    def __init__(self, app: Callable, max_requests_per_min: int = 120) -> None:
        super().__init__(app)
        self.max_requests_per_min = max_requests_per_min
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        start = time.perf_counter()
        path = request.url.path

        # Never rate-limit lightweight health / uptime keep-alive probes
        if path not in {"/health", "/keep-alive", "/docs", "/openapi.json"}:
            client_ip = request.client.host if request.client else "anon"
            now = time.monotonic()
            bucket = self._buckets[client_ip]
            while bucket and now - bucket[0] > 60.0:
                bucket.popleft()
            if len(bucket) >= self.max_requests_per_min:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please slow down and retry shortly.", "request_id": req_id},
                    headers={"X-Request-ID": req_id},
                )
            bucket.append(now)

        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Response-Time-Ms"] = str(elapsed_ms)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"

        logger.info(
            json.dumps(
                {
                    "event": "http_request",
                    "request_id": req_id,
                    "method": request.method,
                    "path": path,
                    "status": response.status_code,
                    "duration_ms": elapsed_ms,
                }
            )
        )
        return response
