# -*- coding: utf-8 -*-
"""
Centralized retry/backoff utilities for all external API calls.
Uses tenacity for consistent retry policies across the codebase.
"""
import asyncio
import logging
import re
from functools import wraps
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception,
    before_sleep_log,
)

logger = logging.getLogger(__name__)


# HTTP status codes that are worth retrying (transient / server-side).
_RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}
# Matches a bare numeric code on word boundaries, never inside "1500" or "5000".
_CODE_RE = re.compile(r"\b(408|409|425|429|500|502|503|504)\b")
_KEYWORDS = (
    "quota", "resource_exhausted", "resourceexhausted", "rate limit", "ratelimit",
    "too many requests", "timeout", "timed out", "connection", "temporarily unavailable",
    "overloaded", "service unavailable", "internal server error", "bad gateway",
)
_QUOTA_KEYWORDS = ("quota", "resource_exhausted", "resourceexhausted",
                   "rate limit", "ratelimit", "too many requests")


def _extract_status(error):
    """Best-effort structured HTTP status extraction from common exception shapes."""
    for attr in ("status_code", "status", "code"):
        v = getattr(error, attr, None)
        if isinstance(v, bool):  # bool is a subclass of int; skip
            continue
        if isinstance(v, int):
            return v
        if isinstance(v, str):
            m = re.search(r"\d{3}", v)
            if m:
                iv = int(m.group())
                if 100 <= iv <= 599:
                    return iv
    resp = getattr(error, "response", None)
    if resp is not None:
        v = getattr(resp, "status_code", None)
        if isinstance(v, int):
            return v
    return None


def _is_retryable_error(error):
    """Check if an error is retryable (quota, rate limit, connection, server)."""
    if isinstance(error, (ConnectionError, TimeoutError, asyncio.TimeoutError)):
        return True
    status = _extract_status(error)
    if status is not None:
        return status in _RETRYABLE_STATUS or status >= 500
    s = str(error).lower()
    if any(k in s for k in _KEYWORDS):
        return True
    return bool(_CODE_RE.search(s))


def _is_quota_error(error):
    """Check if an error is a quota/rate limit error."""
    status = _extract_status(error)
    if status == 429:
        return True
    if status is not None and status != 429:
        # Structured, and not 429: not a quota error (but may still be retryable 5xx).
        return False
    s = str(error).lower()
    if any(k in s for k in _QUOTA_KEYWORDS):
        return True
    return bool(re.search(r"\b429\b", s))


def gemini_retry(func):
    """
    Retry decorator for Google Gemini API calls.
    - 3 attempts, exponential backoff (2^attempt seconds)
    - Retries on: 429/quota, connection errors, 500+ errors
    - Rotates API key on quota errors
    """
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception(_is_retryable_error),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            if _is_quota_error(e):
                logger.warning(f"Gemini rate limited, rotating key: {e}")
                try:
                    from key_manager import KeyManager
                    KeyManager.get_instance().rotate()
                except Exception:
                    pass
            raise
    return wrapper


def deepseek_retry(func):
    """
    Retry decorator for DeepSeek API calls.
    - 3 attempts, exponential backoff
    - Retries on: connection errors, 500+ errors, timeouts
    """
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception(_is_retryable_error),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            logger.warning(f"DeepSeek API error, retrying: {e}")
            raise
    return wrapper


def openai_retry(func):
    """
    Retry decorator for OpenAI API calls.
    - 3 attempts, exponential backoff
    - Retries on: 429, 500+, connection errors
    """
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception(_is_retryable_error),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            logger.warning(f"OpenAI API error, retrying: {e}")
            raise
    return wrapper


def arvan_retry(func):
    """
    Retry decorator for ArvanCloud API calls.
    - 4 attempts, exponential backoff
    - Retries on: 429, 5xx, connection errors
    """
    @retry(
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception(_is_retryable_error),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.warning(f"ArvanCloud API error, retrying: {e}")
            raise
    return wrapper


def generic_retry(max_attempts=3, min_wait=2, max_wait=20):
    """
    Generic retry decorator factory for any external API call.
    
    Usage:
        @generic_retry(max_attempts=3)
        async def my_api_call():
            ...
    """
    def decorator(func):
        @retry(
            stop=stop_after_attempt(max_attempts),
            wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
            retry=retry_if_exception(_is_retryable_error),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True,
        )
        @wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                logger.warning(f"API call failed, retrying: {e}")
                raise
        return wrapper
    return decorator
