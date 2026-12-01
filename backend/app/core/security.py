"""安全工具：scrypt 密码哈希与 HMAC-SHA256 签名 Token（零额外三方依赖）。"""
import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Optional

from app.core.config import get_settings

SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32


def hash_password(plain: str) -> str:
    """使用独立 16 字节随机盐计算 scrypt 密码哈希。"""
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(
        plain.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${dk.hex()}"


def verify_password(plain: str, stored: str) -> bool:
    """恒定时间校验密码与存储哈希是否匹配。"""
    try:
        algo, n_s, r_s, p_s, salt_hex, dk_hex = stored.split("$")
        if algo != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        derived = hashlib.scrypt(
            plain.encode("utf-8"),
            salt=salt,
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
            dklen=len(expected),
        )
        return hmac.compare_digest(derived, expected)
    except Exception:
        return False


def sign_token(data: dict, secret: str) -> str:
    body = base64.urlsafe_b64encode(
        json.dumps(data, separators=(",", ":")).encode("utf-8")
    ).rstrip(b"=")
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"{body.decode('ascii')}.{sig}"


def verify_token(token: str, secret: str) -> Optional[dict]:
    try:
        body_str, sig = token.rsplit(".", 1)
        expected = hmac.new(
            secret.encode("utf-8"), body_str.encode("ascii"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        padded = body_str + "=" * (-len(body_str) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded))
        if not isinstance(data, dict) or data.get("exp", 0) <= time.time():
            return None
        return data
    except Exception:
        return None


def issue_admin_token() -> str:
    settings = get_settings()
    exp = int(time.time()) + settings.admin_token_ttl_hours * 3600
    return sign_token({"scope": "admin", "exp": exp}, settings.admin_token_secret)


def verify_admin_token(token: str) -> bool:
    settings = get_settings()
    data = verify_token(token, settings.admin_token_secret)
    if not data:
        return False
    # 兼容升级前无 scope 字段的旧管理员 token，严格拒绝 scope=user
    return data.get("scope") in (None, "admin")


def issue_user_token(user_id: int, token_version: int) -> str:
    settings = get_settings()
    exp = int(time.time()) + settings.user_token_ttl_days * 86400
    return sign_token(
        {"scope": "user", "sub": int(user_id), "ver": int(token_version), "exp": exp},
        settings.effective_user_token_secret,
    )


def verify_user_token(token: str) -> Optional[dict]:
    settings = get_settings()
    data = verify_token(token, settings.effective_user_token_secret)
    if not data or data.get("scope") != "user":
        return None
    if not isinstance(data.get("sub"), int) or not isinstance(data.get("ver"), int):
        return None
    return data
