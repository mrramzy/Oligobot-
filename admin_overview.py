"""Read-only projection of local stores. Never return prompts, case text or credentials."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import pytz

import config
from subscription_manager import SubscriptionTier, TIER_CONFIG


def overview(data):
    warnings = []

    def load(path, name):
        try:
            value = json.loads(Path(path).read_text(encoding="utf-8"))
            if isinstance(value, dict):
                return value
        except (OSError, ValueError):
            pass
        warnings.append(name)
        return {}

    tz = pytz.timezone("Asia/Tehran")
    now = datetime.now(tz)

    def expired(row):
        if not row.get("expires_at"):
            return False
        try:
            dt = datetime.fromisoformat(row["expires_at"])
            return (dt if dt.tzinfo else tz.localize(dt)) <= now
        except (TypeError, ValueError):
            return True

    profiles = load(config.USER_PROFILES_PATH, "profiles")
    cases = load(config.EADL_CASES_PATH, "cases")
    team = load(config.EADL_CONFIG_PATH, "experts")
    users = []
    for key in profiles.keys() | data["users"].keys() | data["overrides"].keys():
        if not key.isdecimal():
            continue
        uid = int(key)
        profile = profiles.get(key, {})
        sub = data["users"].get(key, {})
        override = data["overrides"].get(key, {})
        if expired(override):
            override = {}
        tier = sub.get("tier", "free")
        if tier not in SubscriptionTier._value2member_map_:
            tier = "free"
        limit = TIER_CONFIG[SubscriptionTier(tier)]["daily_queries"]
        today = sub.get("last_query_date") == now.date().isoformat()
        used = sub.get("daily_queries_used", 0) if today else 0
        bonus = sub.get("daily_bonus", 0) if today else 0
        if override.get("type") == "bonus_creds":
            bonus += override.get("bonus_queries", 0)
        unlimited = uid in config.ADMIN_USER_IDS or override.get("type") in {"test_mode", "free_access"}
        active = unlimited or (sub.get("is_active", True) and not expired(sub))
        remaining = None if unlimited or limit == -1 else max(0, limit + bonus - used)
        users.append({
            "id": uid, "name": profile.get("display_name") or profile.get("first_name") or "",
            "username": profile.get("username"), "career": profile.get("career"),
            "created": profile.get("created_at"), "last": sub.get("last_active_at"),
            "statistics": profile.get("statistics", {}), "references": profile.get("show_references"),
            "tier": tier, "active": active, "expires": sub.get("expires_at"),
            "override": override.get("type"), "override_until": override.get("expires_at"),
            "used": used, "remaining": remaining if active else 0, "bonus": bonus,
            "total": sub.get("total_queries_all_time", 0), "notes": sub.get("admin_notes", ""),
        })
    users.sort(key=lambda u: (u["last"] or "", u["id"]), reverse=True)
    experts = set(team.get("experts", [])) | set(team.get("admins", [])) | set(config.ADMIN_USER_IDS)
    queue = [{"id": c.get("id"), "domain": c.get("domain"), "status": c.get("status"),
              "timestamp": c.get("timestamp"), "votes": len(c.get("reviews", {})),
              "visual_review": bool(c.get("meta", {}).get("visual_review")),
              "kind": c.get("meta", {}).get("case_type", "TEXT")} for c in cases.values()]
    queue.sort(key=lambda c: (c["status"] == "PENDING" and c["visual_review"],
                              c["timestamp"] or 0), reverse=True)
    resources = {
        "telegram": bool(config.TELEGRAM_TOKEN),
        "faiss": all((Path(config.FAISS_BRAIN_PATH) / f).is_file() for f in ["index.faiss", "index.pkl"]),
        "chroma": (Path(config.CHROMA_DB_PATH) / "chroma.sqlite3").is_file(),
        "eadl": (Path(config.EADL_INDEX_PATH) / "chroma.sqlite3").is_file(),
        "atlas": Path(config.HEMATOLOGY_ATLAS).is_file(),
        "aliases": Path(config.BOOK_ALIASES_PATH).is_file(),
        "psl": len(list(Path(config.PSL_PATH).glob("*.md"))),
    }
    return {
        "time": now.isoformat(), "users": users, "warnings": warnings,
        "review": {"cases": queue, "counts": dict(Counter(c["status"] for c in queue)),
                   "experts": sorted(map(str, experts)), "requests": len(team.get("requests", {})),
                   "applicants": [{"id": uid, "info": str(row.get("user_info", ""))[:100]}
                                  for uid, row in team.get("requests", {}).items() if uid.isdecimal()],
                   "minimum": config.EADL_MIN_CONSENSUS},
        "resources": resources, "routes": config.ROUTER, "profile": config.LLM_PROFILE,
        "events": [{k: item.get(k) for k in ("timestamp", "user_id", "admin_id", "action",
                                             "tier", "amount", "duration_days", "note")}
                   for item in reversed(data["payments"])],
    }
