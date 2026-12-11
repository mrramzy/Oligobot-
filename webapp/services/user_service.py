"""
OLIGOBOT WebApp - User Service
Bridges WebApp user profile, preferences, career, feedback, and admin user ops with UserManager.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..backend.config import settings


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
PREFS_FILE = DATA_DIR / "preferences.json"
FEEDBACK_FILE = DATA_DIR / "feedback.json"
FALLBACK_USERS_FILE = Path(__file__).resolve().parent.parent.parent / "user_profiles.json"


def _load_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def _save_json(path: Path, data: Any) -> None:
    tmp = path.with_suffix(f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


class UserService:
    """User profile, preferences, career, and feedback service."""

    def __init__(self):
        self._user_manager = None
        self._sub_service = None
        self._eadl_engine = None
        self._initialized = False

    async def initialize(self):
        if self._initialized:
            return
        self._initialized = True
        try:
            from user_manager import UserManager
            self._user_manager = UserManager()
        except Exception:
            self._user_manager = None

        from .subscription_service import SubscriptionService
        self._sub_service = SubscriptionService()
        await self._sub_service.initialize()

        from ..core.eadl import EADLEngine
        self._eadl_engine = EADLEngine()

    def _ensure_init_sync(self):
        if not self._initialized:
            try:
                from user_manager import UserManager
                self._user_manager = UserManager()
            except Exception:
                self._user_manager = None
            from .subscription_service import SubscriptionService
            self._sub_service = SubscriptionService()
            from ..core.eadl import EADLEngine
            self._eadl_engine = EADLEngine()
            self._initialized = True

    def _get_or_create_raw(self, user_id: int, username: Optional[str] = None, first_name: Optional[str] = None) -> Dict[str, Any]:
        self._ensure_init_sync()
        if self._user_manager is not None:
            if not self._user_manager.exists(user_id):
                self._user_manager.create_user(user_id, username=username, first_name=first_name)
            return self._user_manager.get_user(user_id) or {}

        users = _load_json(FALLBACK_USERS_FILE, {})
        uid = str(user_id)
        if uid not in users:
            now = datetime.now(timezone.utc).isoformat()
            users[uid] = {
                "user_id": user_id,
                "display_name": first_name,
                "first_name": first_name,
                "username": username,
                "created_at": now,
                "last_update": now,
                "show_references": True,
                "career": None,
                "career_enabled": False,
                "statistics": {"total_queries": 0, "total_images": 0, "total_documents": 0},
                "notifications": [],
            }
            _save_json(FALLBACK_USERS_FILE, users)
        return users[uid]

    async def get_or_create_user(self, tg_user: Any) -> Dict[str, Any]:
        uid = getattr(tg_user, "id", None) or tg_user["id"]
        username = getattr(tg_user, "username", None)
        first_name = getattr(tg_user, "first_name", None)
        self._get_or_create_raw(uid, username=username, first_name=first_name)
        return await self.get_profile(uid)

    async def get_profile(self, user_id: int) -> Dict[str, Any]:
        self._ensure_init_sync()
        raw = self._get_or_create_raw(user_id)
        prefs = await self.get_preferences(user_id)
        sub_data = await self._sub_service.get_subscription(user_id)
        is_admin = self._eadl_engine.is_admin(user_id) if self._eadl_engine else (user_id in settings.ADMIN_USER_IDS)
        is_expert = self._eadl_engine.is_expert(user_id) if self._eadl_engine else (user_id in settings.EXPERT_USER_IDS)

        profile = {
            "user_id": user_id,
            "username": raw.get("username"),
            "first_name": raw.get("first_name"),
            "display_name": raw.get("display_name") or raw.get("first_name") or "کاربر",
            "career": raw.get("career"),
            "career_enabled": raw.get("career_enabled", False),
            "show_references": raw.get("show_references", True),
            "statistics": raw.get("statistics", {"total_queries": 0, "total_images": 0, "total_documents": 0}),
            "created_at": raw.get("created_at"),
            "is_admin": is_admin,
            "is_expert": is_expert,
            "role": "admin" if is_admin else ("expert" if is_expert else "user"),
        }
        return {
            "success": True,
            "profile": profile,
            "subscription": sub_data.get("subscription", sub_data),
            "career": raw.get("career"),
            "preferences": prefs,
            "is_admin": is_admin,
            "is_expert": is_expert,
        }

    async def update_profile(self, user_id: int, updates: Dict[str, Any]) -> Dict[str, Any]:
        self._ensure_init_sync()
        raw = self._get_or_create_raw(user_id)
        if self._user_manager is not None:
            if updates.get("first_name"):
                self._user_manager.set_display_name(user_id, updates["first_name"])
            if updates.get("preferences"):
                await self.update_preferences(user_id, updates["preferences"])
        else:
            users = _load_json(FALLBACK_USERS_FILE, {})
            uid = str(user_id)
            if uid in users:
                if updates.get("first_name"):
                    users[uid]["first_name"] = updates["first_name"]
                    users[uid]["display_name"] = updates["first_name"]
                users[uid]["last_update"] = datetime.now(timezone.utc).isoformat()
                _save_json(FALLBACK_USERS_FILE, users)
            if updates.get("preferences"):
                await self.update_preferences(user_id, updates["preferences"])

        return await self.get_profile(user_id)

    async def set_career(self, user_id: int, career: str) -> bool:
        self._ensure_init_sync()
        self._get_or_create_raw(user_id)
        if self._user_manager is not None:
            self._user_manager.set_career(user_id, career)
            self._user_manager.set_career_enabled(user_id, True)
            return True

        users = _load_json(FALLBACK_USERS_FILE, {})
        uid = str(user_id)
        if uid in users:
            users[uid]["career"] = career
            users[uid]["career_enabled"] = True
            users[uid]["last_update"] = datetime.now(timezone.utc).isoformat()
            _save_json(FALLBACK_USERS_FILE, users)
        return True

    async def get_preferences(self, user_id: int) -> Dict[str, Any]:
        all_prefs = _load_json(PREFS_FILE, {})
        defaults = {
            "language": "fa",
            "theme": "system",
            "showReferences": True,
            "compactMode": False,
            "notifications": True,
            "autoScroll": True,
        }
        return {**defaults, **all_prefs.get(str(user_id), {})}

    async def update_preferences(self, user_id: int, preferences: Dict[str, Any]) -> Dict[str, Any]:
        all_prefs = _load_json(PREFS_FILE, {})
        uid = str(user_id)
        current = all_prefs.get(uid, {})
        current.update(preferences)
        all_prefs[uid] = current
        _save_json(PREFS_FILE, all_prefs)

        if "showReferences" in preferences and self._user_manager is not None:
            self._user_manager.set_show_references(user_id, bool(preferences["showReferences"]))
        return current

    async def submit_feedback(self, user_id: int, message_id: str, rating: int, comment: Optional[str] = None) -> None:
        items = _load_json(FEEDBACK_FILE, [])
        items.append({
            "user_id": user_id,
            "message_id": message_id,
            "rating": rating,
            "comment": comment or "",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        _save_json(FEEDBACK_FILE, items[-1000:])

    async def record_query_usage(self, user_id: int, mode: str = "query") -> None:
        self._ensure_init_sync()
        self._get_or_create_raw(user_id)
        if self._user_manager is not None:
            self._user_manager.update_statistics(user_id, mode)
            self._user_manager.flush_if_dirty()
        if self._sub_service is not None:
            self._sub_service.increment_usage(user_id)

    async def get_stats(self) -> Dict[str, Any]:
        self._ensure_init_sync()
        users = self._user_manager.get_all_users() if self._user_manager else _load_json(FALLBACK_USERS_FILE, {})
        return {"total_users": len(users)}

    async def get_queries_today(self) -> int:
        self._ensure_init_sync()
        stats = await self._sub_service.get_stats()
        return stats.get("queries_today", 0)

    async def get_users(self, page: int = 1, limit: int = 20, search: Optional[str] = None, tier: Optional[str] = None) -> Dict[str, Any]:
        self._ensure_init_sync()
        users_dict = self._user_manager.get_all_users() if self._user_manager else _load_json(FALLBACK_USERS_FILE, {})
        rows: List[Dict[str, Any]] = []
        for uid, udata in users_dict.items():
            sub_info = (await self._sub_service.get_subscription(int(uid))).get("subscription", {})
            item = {
                "user_id": int(uid),
                "username": udata.get("username"),
                "display_name": udata.get("display_name") or udata.get("first_name"),
                "career": udata.get("career"),
                "tier": sub_info.get("tier", "free"),
                "used_queries": sub_info.get("used_queries", 0),
                "statistics": udata.get("statistics", {}),
            }
            if search:
                s = search.lower()
                if s not in str(item["user_id"]) and s not in (item["username"] or "").lower() and s not in (item["display_name"] or "").lower():
                    continue
            if tier and item["tier"] != tier:
                continue
            rows.append(item)

        total = len(rows)
        start = (page - 1) * limit
        return {"users": rows[start:start + limit], "total": total, "page": page, "limit": limit}

    async def set_override(
        self,
        user_id: int,
        override_type: str,
        expires_days: int = 30,
        note: str = "",
        bonus_queries: int = 0,
        admin_id: int = 0,
    ) -> Dict[str, Any]:
        self._ensure_init_sync()
        return await self._sub_service.set_override(user_id, override_type, expires_days, note, bonus_queries, admin_id)
