"""Pure-Python security helpers for Email OTP verification & CRM lead extraction (ODOO-34)."""
import hashlib
import hmac
import re
import secrets

OTP_CODE_LENGTH = 6
OTP_TTL_MINUTES = 5
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_PER_EMAIL_PER_HOUR = 3
OTP_MAX_PER_SESSION_PER_HOUR = 5

_EMAIL_RE = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,24}$")
_PHONE_RE = re.compile(r"(?:\+84|0)[0-9.\-\s]{8,14}")
_INTENT_KEYWORDS = (
    "mua vé",
    "mua ve",
    "đặt vé",
    "dat ve",
    "đăng ký",
    "dang ky",
    "tham gia",
    "giữ chỗ",
    "giu cho",
    "tư vấn",
    "tu van",
    "báo giá",
    "bao gia",
    "register",
    "buy ticket",
    "book",
)


def normalize_email(email):
    return str(email or "").strip().lower()


def validate_email_format(email):
    normalized = normalize_email(email)
    return bool(normalized and len(normalized) <= 254 and _EMAIL_RE.match(normalized))


def mask_email(email):
    normalized = normalize_email(email)
    if "@" not in normalized:
        return "[email]"
    local, domain = normalized.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "***" if local else "***"
    else:
        masked_local = local[:2] + "***" + local[-1]
    return f"{masked_local}@{domain}"


def generate_otp_code():
    return f"{secrets.randbelow(10 ** OTP_CODE_LENGTH):0{OTP_CODE_LENGTH}d}"


def generate_salt():
    return secrets.token_hex(16)


def hash_otp_code(code, salt):
    raw = f"{salt}:{str(code or '').strip()}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_otp_hash(code, salt, expected_hash):
    if not code or not salt or not expected_hash:
        return False
    candidate = hash_otp_code(code, salt)
    return hmac.compare_digest(candidate, expected_hash)


def hash_identifier(value):
    return hashlib.sha256(str(value or "").encode("utf-8")).hexdigest()


def normalize_phone(phone):
    cleaned = re.sub(r"[^0-9+]", "", str(phone or "").strip())
    if cleaned.startswith("+84"):
        cleaned = "0" + cleaned[3:]
    if len(cleaned) < 9 or len(cleaned) > 12:
        return ""
    return cleaned


def extract_phone_from_text(text):
    match = _PHONE_RE.search(str(text or ""))
    return normalize_phone(match.group(0)) if match else ""


def has_clear_buy_intent(text):
    low = str(text or "").strip().lower()
    if len(low) < 4:
        return False
    return any(kw in low for kw in _INTENT_KEYWORDS)
