"""
OLIGOBOT WebApp - Authentication Module (FastAPI)
Handles Telegram WebApp initData validation and JWT token management
"""

import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from urllib.parse import parse_qsl

from fastapi import HTTPException, Depends, Request, Header, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

try:
    from jose import jwt, JWTError
    _HAS_JOSE = True
except ImportError:
    _HAS_JOSE = False
    class JWTError(Exception):
        pass

from .config import settings


# ==========================================
# Configuration
# ==========================================

# JWT Settings
JWT_SECRET_KEY = settings.JWT_SECRET_KEY
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24
REFRESH_THRESHOLD_MINUTES = 5

# Telegram Bot Token (for initData validation)
BOT_TOKEN = settings.TELEGRAM_BOT_TOKEN

security = HTTPBearer(auto_error=False)


# ==========================================
# Models
# ==========================================

class TelegramUser(BaseModel):
    id: int
    first_name: str
    last_name: Optional[str] = None
    username: Optional[str] = None
    language_code: Optional[str] = "en"
    is_premium: Optional[bool] = False
    allows_write_to_pm: Optional[bool] = False
    photo_url: Optional[str] = None


class InitData(BaseModel):
    query_id: Optional[str] = None
    user: Optional[TelegramUser] = None
    receiver: Optional[TelegramUser] = None
    chat: Optional[TelegramUser] = None
    chat_type: Optional[str] = None
    chat_instance: Optional[str] = None
    start_param: Optional[str] = None
    auth_date: int
    hash: str


class AuthResponse(BaseModel):
    success: bool
    token: Optional[str] = None
    expires_in: Optional[int] = None
    user: Optional[TelegramUser] = None
    message: Optional[str] = None


class TokenData(BaseModel):
    user_id: int
    username: Optional[str] = None
    first_name: str
    language_code: str = "en"
    is_premium: bool = False
    exp: int
    iat: int
    type: str = "access"


# ==========================================
# InitData Validation
# ==========================================

def validate_init_data(init_data: str) -> InitData:
    """
    Validate Telegram WebApp initData using HMAC-SHA256
    Reference: https://core.telegram.org/bots/webapps#validating-data-received-via-the-web-app
    """
    if not init_data:
        raise HTTPException(status_code=401, detail="No initData provided")

    try:
        # Parse the init data
        parsed = dict(parse_qsl(init_data, strict_parsing=True, keep_blank_values=True))

        # Extract hash
        received_hash = parsed.pop('hash', None)
        if not received_hash:
            raise HTTPException(status_code=401, detail="Missing hash in initData")

        # Build data-check-string (sorted alphabetically by key)
        # parse_qsl already percent-decodes values exactly once; keep them as-is.
        # (A second unquote() here double-decoded values and broke valid logins
        # when user data contained percent signs.)
        data_check_string = '\n'.join(
            f"{key}={value}"
            for key, value in sorted(parsed.items())
        )

        # Generate secret key from bot token
        secret_key = hmac.new(
            key=b"WebAppData",
            msg=BOT_TOKEN.encode(),
            digestmod=hashlib.sha256
        ).digest()

        # Calculate expected hash
        expected_hash = hmac.new(
            key=secret_key,
            msg=data_check_string.encode(),
            digestmod=hashlib.sha256
        ).hexdigest()

        # Verify hash
        if not hmac.compare_digest(expected_hash, received_hash):
            raise HTTPException(status_code=401, detail="Invalid initData hash")

        # Check auth_date is not too old (24 hours)
        auth_date = int(parsed.get('auth_date', 0))
        if time.time() - auth_date > 86400:
            raise HTTPException(status_code=401, detail="initData expired")

        # Parse user if present
        user = None
        if 'user' in parsed:
            user = TelegramUser(**json.loads(parsed['user']))

        return InitData(
            user=user,
            auth_date=auth_date,
            hash=received_hash,
            **{k: v for k, v in parsed.items() if k not in ['user', 'auth_date', 'hash']}
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid initData format: {str(e)}")


# ==========================================
# JWT Token Management
# ==========================================

def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _jwt_encode_hs256(payload: Dict[str, Any], secret: str) -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    norm = {
        k: (int(v.timestamp()) if isinstance(v, datetime) else v)
        for k, v in payload.items()
    }
    body = _b64url_encode(json.dumps(norm, separators=(",", ":")).encode())
    signing_input = f"{header}.{body}".encode()
    sig = _b64url_encode(hmac.new(secret.encode(), signing_input, hashlib.sha256).digest())
    return f"{header}.{body}.{sig}"


def _jwt_decode_hs256(token: str, secret: str) -> Dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise JWTError("Malformed token")
    header_b64, body_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{body_b64}".encode()
    expected_sig = _b64url_encode(hmac.new(secret.encode(), signing_input, hashlib.sha256).digest())
    if not hmac.compare_digest(expected_sig, sig_b64):
        raise JWTError("Invalid signature")
    payload = json.loads(_b64url_decode(body_b64).decode("utf-8"))
    if "exp" in payload and int(time.time()) > int(payload["exp"]):
        raise JWTError("Token expired")
    return payload


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token"""
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS)

    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "access"
    })

    if _HAS_JOSE:
        return jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return _jwt_encode_hs256(to_encode, JWT_SECRET_KEY)


def create_refresh_token(data: Dict[str, Any]) -> str:
    """Create JWT refresh token (longer expiry)"""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=30)
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "refresh"
    })
    if _HAS_JOSE:
        return jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return _jwt_encode_hs256(to_encode, JWT_SECRET_KEY)


def decode_token(token: str) -> Optional[TokenData]:
    """Decode and validate JWT token"""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM]) if _HAS_JOSE else _jwt_decode_hs256(token, JWT_SECRET_KEY)

        # Check token type
        if payload.get("type") != "access":
            return None

        return TokenData(**payload)
    except (JWTError, Exception):
        return None


def decode_refresh_token(token: str) -> Optional[TokenData]:
    """Decode and validate refresh token"""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM]) if _HAS_JOSE else _jwt_decode_hs256(token, JWT_SECRET_KEY)
        if payload.get("type") != "refresh":
            return None
        return TokenData(**payload)
    except (JWTError, Exception):
        return None


def is_token_near_expiry(token_data: TokenData, threshold_minutes: int = REFRESH_THRESHOLD_MINUTES) -> bool:
    """Check if token is near expiry"""
    exp_timestamp = token_data.exp
    now_timestamp = int(datetime.now(timezone.utc).timestamp())
    return (exp_timestamp - now_timestamp) < (threshold_minutes * 60)


# ==========================================
# FastAPI Dependencies
# ==========================================

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    x_telegram_init_data: Optional[str] = Header(None, alias="X-Telegram-Init-Data"),
    token: Optional[str] = Query(None)
) -> TelegramUser:
    """
    Get current user from JWT token (header or query param for SSE) or Telegram initData.
    Priority: Bearer JWT > query token > initData validation
    """
    raw_token = credentials.credentials if credentials else token
    if raw_token:
        token_data = decode_token(raw_token)
        if token_data:
            return TelegramUser(
                id=token_data.user_id,
                first_name=token_data.first_name,
                username=token_data.username,
                language_code=token_data.language_code,
                is_premium=token_data.is_premium
            )

    # Fallback to initData validation
    if x_telegram_init_data:
        init_data = validate_init_data(x_telegram_init_data)
        if init_data.user:
            return init_data.user

    raise HTTPException(status_code=401, detail="Authentication required")


async def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    x_telegram_init_data: Optional[str] = Header(None, alias="X-Telegram-Init-Data"),
    token: Optional[str] = Query(None)
) -> Optional[TelegramUser]:
    """Get current user if authenticated, otherwise return None"""
    try:
        return await get_current_user(credentials, x_telegram_init_data, token)
    except HTTPException:
        return None


async def validate_init_data_dependency(init_data: str) -> InitData:
    """Dependency to validate initData from request body"""
    return validate_init_data(init_data)


# ==========================================
# Admin Check
# ==========================================

def is_admin(user: TelegramUser) -> bool:
    """Check if user is admin (via settings or EADL config)"""
    admin_ids = getattr(settings, 'ADMIN_USER_IDS', [])
    if user.id in admin_ids:
        return True
    try:
        from ..core.eadl import EADLEngine
        return EADLEngine().is_admin(user.id)
    except Exception:
        return False


def is_expert(user: TelegramUser) -> bool:
    """Check if user is expert (via settings or EADL config)"""
    expert_ids = getattr(settings, 'EXPERT_USER_IDS', [])
    if user.id in expert_ids or is_admin(user):
        return True
    try:
        from ..core.eadl import EADLEngine
        return EADLEngine().is_expert(user.id)
    except Exception:
        return False


async def require_admin(user: TelegramUser = Depends(get_current_user)) -> TelegramUser:
    """Require admin privileges"""
    if not is_admin(user):
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


async def require_expert(user: TelegramUser = Depends(get_current_user)) -> TelegramUser:
    """Require expert privileges"""
    if not is_expert(user):
        raise HTTPException(status_code=403, detail="Expert access required")
    return user


# ==========================================
# Token Refresh Endpoint Logic
# ==========================================

async def refresh_token_logic(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    x_telegram_init_data: Optional[str] = Header(None, alias="X-Telegram-Init-Data")
) -> AuthResponse:
    """Refresh access token using refresh token or initData"""
    # Try to use refresh token from Authorization header
    if credentials:
        token_data = decode_refresh_token(credentials.credentials)
        if token_data:
            # Create new access token
            new_access = create_access_token({
                "user_id": token_data.user_id,
                "username": token_data.username,
                "first_name": token_data.first_name,
                "language_code": token_data.language_code,
                "is_premium": token_data.is_premium
            })
            return AuthResponse(
                success=True,
                token=new_access,
                expires_in=JWT_EXPIRATION_HOURS * 3600,
                user=TelegramUser(
                    id=token_data.user_id,
                    first_name=token_data.first_name,
                    username=token_data.username,
                    language_code=token_data.language_code,
                    is_premium=token_data.is_premium
                )
            )

    # Fallback to initData validation
    if x_telegram_init_data:
        init_data = validate_init_data(x_telegram_init_data)
        if init_data.user:
            access_token = create_access_token({
                "user_id": init_data.user.id,
                "username": init_data.user.username,
                "first_name": init_data.user.first_name,
                "language_code": init_data.user.language_code,
                "is_premium": init_data.user.is_premium
            })
            return AuthResponse(
                success=True,
                token=access_token,
                expires_in=JWT_EXPIRATION_HOURS * 3600,
                user=init_data.user
            )

    raise HTTPException(status_code=401, detail="Unable to refresh token")


# ==========================================
# Export
# ==========================================

__all__ = [
    'validate_init_data',
    'create_access_token',
    'create_refresh_token',
    'decode_token',
    'decode_refresh_token',
    'is_token_near_expiry',
    'get_current_user',
    'get_current_user_optional',
    'validate_init_data_dependency',
    'require_admin',
    'require_expert',
    'refresh_token_logic',
    'TelegramUser',
    'InitData',
    'AuthResponse',
    'TokenData',
    'is_admin',
    'is_expert'
]