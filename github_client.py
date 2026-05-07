from __future__ import annotations

import hmac
import hashlib


class SignatureError(Exception):
    pass


def verify_github_signature(body: bytes, signature_header: str | None, secret: str) -> None:
    """Verify X-Hub-Signature-256 from GitHub."""
    if not secret:
        raise SignatureError("GITHUB_WEBHOOK_SECRET is not configured.")

    if not signature_header:
        raise SignatureError("Missing X-Hub-Signature-256 header.")

    prefix = "sha256="
    if not signature_header.startswith(prefix):
        raise SignatureError("Invalid signature prefix.")

    expected = prefix + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature_header):
        raise SignatureError("Invalid GitHub webhook signature.")
