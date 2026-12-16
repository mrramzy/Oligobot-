"""
OLIGOBOT WebApp - Subscription Service
Wraps root SubscriptionManager with async-friendly API and clean JSON fallback.
"""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


FALLBACK_SUBS_FILE = Path(__file__).resolve().parent.parent.parent / "subscription_data.json"

TIER_DEFINITIONS = {
    "free": {
        "id": "free",
        "label": "رایگان",
        "label_en": "Free",
        "daily_queries": 10,
        "monthly_price": 0,
        "features": ["text_queries", "basic_rag"],
        "description": "۱۰ سوال در روز - ویژگی‌های پایه",
    },
    "basic": {
        "id": "basic",
        "label": "پایه",
        "label_en": "Basic",
        "daily_queries": 50,
        "monthly_price": 150000,
        "features": ["text_queries", "image_analysis", "document_analysis", "full_rag", "references"],
        "description": "۵۰ سوال در روز - تمام ویژگی‌ها",
    },
    "pro": {
        "id": "pro",
        "label": "حرفه‌ای",
        "label_en": "Pro",
        "daily_queries": 200,
        "monthly_price": 350000,
        "features": ["text_queries", "image_analysis", "document_analysis", "full_rag", "references", "priority_support", "expert_panel"],
        "description": "۲۰۰ سوال در روز - اولویت پشتیبانی",
    },
    "enterprise": {
        "id": "enterprise",
        "label": "سازمانی",
        "label_en": "Enterprise",
        "daily_queries": -1,
        "monthly_price": 800000,
        "features": ["text_queries", "image_analysis", "document_analysis", "full_rag", "references", "priority_support", "expert_panel", "api_access", "custom_kb"],
        "description": "نامحدود - تمام ویژگی‌ها + API",
    },
}


class SubscriptionService:
    """Manages user subscription tiers, daily quotas, overrides, and stats."""

    def __init__(self):
        self._manager = None
        self._initialized = False

    async def initialize(self):
        if self._initialized:
            return
        self._initialized = True
        try:
            from subscription_manager import SubscriptionManager
            self._manager = SubscriptionManager()
        except Exception:
            self._manager = None

    def _ensure_init(self):
        if not self._initialized:
            try:
                from subscription_manager import SubscriptionManager
                self._manager = SubscriptionManager()
            except Exception:
                self._manager = None
            self._initialized = True

    def _load_fallback(self) -> Dict[str, Any]:
        if FALLBACK_SUBS_FILE.exists():
            try:
                return json.loads(FALLBACK_SUBS_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"users": {}, "payments": [], "overrides": {}}

    def _save_fallback(self, data: Dict[str, Any]) -> None:
        tmp = FALLBACK_SUBS_FILE.with_suffix(f".tmp.{os.getpid()}")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, FALLBACK_SUBS_FILE)

    async def get_subscription(self, user_id: int) -> Dict[str, Any]:
        self._ensure_init()
        if self._manager is not None:
            sub = self._manager.get_user_subscription(user_id)
            tier_id = sub.get("tier", "free")
            tier_cfg = TIER_DEFINITIONS.get(tier_id, TIER_DEFINITIONS["free"])
            remaining = self._manager.get_remaining_queries(user_id)
            limit = tier_cfg["daily_queries"]
            used = sub.get("daily_queries_used", 0)
            payload = {
                "tier": tier_id,
                "label": tier_cfg["label"],
                "daily_queries": limit,
                "query_limit": limit,
                "used_queries": used,
                "remaining_queries": remaining,
                "expires_at": sub.get("expires_at"),
                "is_active": self._manager.is_subscription_active(user_id),
                "bonus_queries": sub.get("bonus_queries", 0),
                "features": tier_cfg["features"],
            }
            return {"success": True, "subscription": payload, **payload}

        data = self._load_fallback()
        uid = str(user_id)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        sub = data["users"].get(uid)
        if not sub:
            sub = {
                "tier": "free",
                "started_at": datetime.now(timezone.utc).isoformat(),
                "expires_at": None,
                "daily_queries_used": 0,
                "last_query_date": today,
                "bonus_queries": 0,
            }
            data["users"][uid] = sub
            self._save_fallback(data)

        if sub.get("last_query_date") != today:
            sub["daily_queries_used"] = 0
            sub["last_query_date"] = today
            self._save_fallback(data)

        tier_id = sub.get("tier", "free")
        tier_cfg = TIER_DEFINITIONS.get(tier_id, TIER_DEFINITIONS["free"])
        limit = tier_cfg["daily_queries"]
        used = sub.get("daily_queries_used", 0)
        remaining = -1 if limit == -1 else max(0, limit - used + sub.get("bonus_queries", 0))
        payload = {
            "tier": tier_id,
            "label": tier_cfg["label"],
            "daily_queries": limit,
            "query_limit": limit,
            "used_queries": used,
            "remaining_queries": remaining,
            "expires_at": sub.get("expires_at"),
            "is_active": True,
            "bonus_queries": sub.get("bonus_queries", 0),
            "features": tier_cfg["features"],
        }
        return {"success": True, "subscription": payload, **payload}

    def increment_usage(self, user_id: int) -> None:
        self._ensure_init()
        if self._manager is not None:
            self._manager.increment_usage(user_id)
            return

        data = self._load_fallback()
        uid = str(user_id)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        sub = data["users"].setdefault(uid, {"tier": "free", "daily_queries_used": 0, "last_query_date": today})
        if sub.get("last_query_date") != today:
            sub["daily_queries_used"] = 0
            sub["last_query_date"] = today
        sub["daily_queries_used"] = sub.get("daily_queries_used", 0) + 1
        self._save_fallback(data)

    async def get_tiers(self) -> Dict[str, Any]:
        return {"success": True, "tiers": list(TIER_DEFINITIONS.values())}

    async def set_user_tier(
        self,
        user_id: int,
        tier: str,
        duration_days: int = 30,
        note: str = "",
        admin_id: int = 0,
    ) -> Dict[str, Any]:
        self._ensure_init()
        norm_tier = "basic" if tier == "trial" else tier
        if norm_tier not in TIER_DEFINITIONS:
            norm_tier = "free"

        if self._manager is not None:
            from subscription_manager import SubscriptionTier
            tier_enum = SubscriptionTier(norm_tier)
            self._manager.set_tier(user_id, tier_enum, duration_days=duration_days, admin_id=admin_id, note=note)
            return await self.get_subscription(user_id)

        data = self._load_fallback()
        uid = str(user_id)
        now = datetime.now(timezone.utc)
        data["users"][uid] = {
            **data["users"].get(uid, {}),
            "tier": norm_tier,
            "started_at": now.isoformat(),
            "expires_at": (now + timedelta(days=duration_days)).isoformat() if norm_tier != "free" else None,
            "daily_queries_used": 0,
            "last_query_date": now.strftime("%Y-%m-%d"),
        }
        self._save_fallback(data)
        return await self.get_subscription(user_id)

    async def set_override(
        self,
        user_id: int,
        override_type: str,
        expires_days: int = 30,
        note: str = "",
        bonus_queries: int = 0,
        admin_id: int = 0,
    ) -> Dict[str, Any]:
        self._ensure_init()
        if self._manager is not None:
            from subscription_manager import OverrideType
            if override_type == "bonus_queries":
                self._manager.grant_bonus_queries(user_id, bonus_queries, admin_id, note)
            else:
                mapped = OverrideType.TEST_MODE if override_type == "extended_trial" else OverrideType.FREE_ACCESS
                self._manager.set_override(user_id, mapped, expires_days=expires_days, note=note, admin_id=admin_id)
            return {"success": True}

        data = self._load_fallback()
        uid = str(user_id)
        if override_type == "bonus_queries":
            user_sub = data["users"].setdefault(uid, {"tier": "free", "bonus_queries": 0})
            user_sub["bonus_queries"] = user_sub.get("bonus_queries", 0) + bonus_queries
        else:
            data["overrides"][uid] = {
                "type": override_type,
                "expires_at": (datetime.now(timezone.utc) + timedelta(days=expires_days)).isoformat(),
                "note": note,
                "admin_id": admin_id,
            }
        self._save_fallback(data)
        return {"success": True}

    async def get_stats(self) -> Dict[str, Any]:
        self._ensure_init()
        if self._manager is not None:
            return self._manager.get_platform_stats()
        data = self._load_fallback()
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        queries_today = sum(
            u.get("daily_queries_used", 0)
            for u in data.get("users", {}).values()
            if u.get("last_query_date") == today
        )
        return {"total_subscriptions": len(data.get("users", {})), "queries_today": queries_today}

    async def get_revenue_stats(self) -> Dict[str, Any]:
        self._ensure_init()
        data = self._manager.snapshot() if self._manager is not None else self._load_fallback()
        payments = data.get("payments", [])
        verified = [p for p in payments if p.get("status") == "verified"]
        return {
            "total_toman": sum(p.get("amount", 0) for p in verified),
            "verified_count": len(verified),
        }
