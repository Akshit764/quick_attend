from __future__ import annotations

import base64
import io
import logging
import re
from pathlib import Path
from typing import Callable

from fastapi import HTTPException, status
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError
from starlette.types import ASGIApp, Message, Receive, Scope, Send


logger = logging.getLogger("faceattend.firewall")

# Guard against decompression bombs
Image.MAX_IMAGE_PIXELS = 36_000_000  # max 6000x6000

MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB per image
MAX_REQUEST_BYTES = 25 * 1024 * 1024  # 25 MB max HTTP body

ALLOWED_IMAGE_SIGNATURES = (
    b"\xff\xd8\xff",       # JPEG
    b"\x89PNG\r\n\x1a\n",  # PNG
    b"BM",                 # BMP
)

DANGEROUS_PAYLOAD_MARKERS = (
    b"<script",
    b"<svg",
    b"<?php",
    b"<!doctype html",
    b"<html",
    b"MZ",
    b"\x7fELF",
)

PATH_TRAVERSAL_RE = re.compile(r"(\.\.|%2e%2e|%00|\\x00)", re.IGNORECASE)


def sanitize_filename(name: str, fallback: str = "file") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", name.strip())
    cleaned = cleaned.lstrip(".")
    return cleaned[:100] if cleaned else fallback


def safe_resolve_path(base_dir: str | Path, *parts: str) -> Path:
    """Resolve a path and enforce strict containment inside base_dir (prevents path traversal)."""
    base = Path(base_dir).resolve()
    target = (base.joinpath(*parts)).resolve()
    if target != base and base not in target.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File firewall blocked unsafe path traversal attempt.",
        )
    return target


def validate_and_decode_image_base64(image_input: str | bytes) -> bytes:
    """
    File Firewall for incoming images:
      - Rejects oversized payloads
      - Blocks HTML/SVG/script/executable payloads
      - Verifies image magic bytes & Pillow structural integrity
    """
    if isinstance(image_input, str):
        raw_b64 = image_input.split(",", 1)[1] if "," in image_input else image_input
        if len(raw_b64) > MAX_IMAGE_BYTES * 1.4:
            raise ValueError("File firewall: Image payload exceeds maximum allowed 8 MB limit.")
        try:
            raw_bytes = base64.b64decode(raw_b64, validate=False)
        except Exception as exc:
            raise ValueError("File firewall: Invalid base64 image encoding.") from exc
    else:
        raw_bytes = image_input

    if not raw_bytes or len(raw_bytes) < 12:
        raise ValueError("File firewall: Empty or truncated image file.")
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("File firewall: Image file size exceeds 8 MB limit.")

    head_lower = raw_bytes[:256].lower()
    for marker in DANGEROUS_PAYLOAD_MARKERS:
        if head_lower.startswith(marker) or (marker in (b"<script", b"<svg", b"<?php") and marker in head_lower):
            raise ValueError("File firewall: Blocked potentially malicious non-image payload.")

    is_webp = raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP"
    if not is_webp and not any(raw_bytes.startswith(sig) for sig in ALLOWED_IMAGE_SIGNATURES):
        raise ValueError("File firewall: Unsupported image format. Only JPEG, PNG, WEBP, and BMP are permitted.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img2:
            w, h = img2.size
            if w < 32 or h < 32 or w > 6000 or h > 6000:
                raise ValueError(f"File firewall: Image dimensions ({w}x{h}) out of safe bounds (32..6000 px).")
    except ValueError:
        raise
    except (UnidentifiedImageError, Exception) as exc:
        raise ValueError("File firewall: Corrupted or invalid image binary.") from exc

    return raw_bytes


class SecurityFirewallMiddleware:
    """Pure ASGI application firewall protecting API routes, request sizes, path integrity, and security headers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        query = scope.get("query_string", b"").decode("latin-1", errors="ignore")
        full_target = f"{path}?{query}" if query else path

        # 1. Block path traversal / null bytes in URL path or query
        if PATH_TRAVERSAL_RE.search(full_target):
            logger.warning("Firewall blocked suspicious path: %s", path)
            resp = JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": "Firewall blocked suspicious request path."},
            )
            await resp(scope, receive, send)
            return

        # 2. Enforce max Content-Length
        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        cl_raw = headers.get(b"content-length")
        if cl_raw:
            try:
                if int(cl_raw.decode("ascii")) > MAX_REQUEST_BYTES:
                    resp = JSONResponse(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        content={"detail": "Request payload exceeds 25 MB firewall limit."},
                    )
                    await resp(scope, receive, send)
                    return
            except ValueError:
                resp = JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={"detail": "Invalid Content-Length header."},
                )
                await resp(scope, receive, send)
                return

        async def send_with_security_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                resp_headers = list(message.get("headers", []))
                extra = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"camera=(self), microphone=()"),
                ]
                if path.startswith("/api/"):
                    extra.append((b"cache-control", b"no-store"))
                resp_headers.extend(extra)
                message = {**message, "headers": resp_headers}
            await send(message)

        await self.app(scope, receive, send_with_security_headers)
