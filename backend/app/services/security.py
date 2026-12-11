import hashlib
import hmac
import json
import re
from app.config import settings

# Basic patterns that indicate indirect prompt injection attempts inside posts
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"system\s+prompt",
    r"reveal\s+(your\s+)?(api|secret|key|password)",
    r"you\s+are\s+now\s+in\s+developer\s+mode",
]


def sanitize_post_text(text: str) -> str:
    """Strips control characters and neutralizes basic prompt-injection phrases."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text).strip()
    for pattern in INJECTION_PATTERNS:
        cleaned = re.sub(pattern, "[REDACTED_POLICY_VIOLATION]", cleaned, flags=re.IGNORECASE)
    return cleaned


def sign_webhook_payload(payload: dict) -> str:
    """Generates an HMAC-SHA256 hex signature for outbound webhook verification."""
    canonical_json = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    signature = hmac.new(
        settings.webhook_secret.encode("utf-8"),
        canonical_json,
        hashlib.sha256,
    ).hexdigest()
    return f"sha256={signature}"