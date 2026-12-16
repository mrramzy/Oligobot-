"""
OLIGOBOT WebApp - EADL (Experience-Aware Diagnostic Layer) Adapter
Bridges WebApp EADL endpoints with the root EADLManager.
"""

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from ..backend.config import settings


@dataclass
class EADLCaseObj:
    id: str
    query: str
    response: str
    domain: str = "OTHER"
    status: str = "pending"
    keywords: List[str] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)


def _normalize_case(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize root EADLManager case schema to WebApp frontend expectations."""
    ts = raw.get("timestamp") or raw.get("created_at") or time.time()
    status_raw = str(raw.get("status", "PENDING")).lower()
    if status_raw == "reviewed":
        verdict = str(raw.get("verdict", "")).upper()
        if verdict == "APPROVE":
            status = "approved"
        elif verdict == "REJECT":
            status = "rejected"
        else:
            status = "needs_revision"
    elif status_raw == "disputed":
        status = "disputed"
    else:
        status = "pending"

    return {
        "id": raw.get("id", ""),
        "user_id": raw.get("user_id"),
        "query": raw.get("query", ""),
        "response": raw.get("response", ""),
        "domain": raw.get("domain", "OTHER"),
        "keywords": raw.get("keywords", []),
        "meta": raw.get("meta", {}),
        "status": status,
        "verdict": raw.get("verdict"),
        "comment": raw.get("comment", ""),
        "created_at": int(ts * 1000) if isinstance(ts, (int, float)) and ts < 1e12 else ts,
        "timestamp": ts,
    }


def _normalize_verdict(verdict: str) -> str:
    v = verdict.strip().upper()
    mapping = {
        "APPROVED": "APPROVE",
        "APPROVE": "APPROVE",
        "REJECTED": "REJECT",
        "REJECT": "REJECT",
        "NEEDS_REVISION": "CORRECT",
        "CORRECT": "CORRECT",
    }
    return mapping.get(v, "INVALID")


class EADLEngine:
    """Adapter around OLIGOBOT's EADLManager."""

    def __init__(self):
        self._manager = None
        self._init_manager()

    def _init_manager(self):
        try:
            from eadl_manager import EADLManager
            self._manager = EADLManager()
            self._manager.extra_reviewers = set(getattr(settings, "EXPERT_USER_IDS", []) or []) | set(getattr(settings, "ADMIN_USER_IDS", []) or [])
        except Exception:
            self._manager = None

    def is_expert(self, user_id: int) -> bool:
        if user_id in getattr(settings, "EXPERT_USER_IDS", []) or user_id in getattr(settings, "ADMIN_USER_IDS", []):
            return True
        if self._manager:
            return self._manager.is_authorized(user_id)
        return False

    def is_admin(self, user_id: int) -> bool:
        if user_id in getattr(settings, "ADMIN_USER_IDS", []):
            return True
        if self._manager:
            return self._manager.is_admin(user_id)
        return False

    async def create_case(
        self,
        query: str,
        response: str,
        metadata: Dict[str, Any],
        user_id: Optional[int] = None,
    ) -> EADLCaseObj:
        domain = metadata.get("domain", "OTHER") or "OTHER"
        keywords = metadata.get("keywords", []) or []
        case_meta = {
            "confidence_score": metadata.get("confidence", 0.0),
            "intent": metadata.get("intent", ""),
        }
        if self._manager:
            case_id = await self._manager.submit_case(
                user_id=user_id or 0,
                query_text=query,
                response_text=response,
                domain=domain,
                keywords=keywords,
                meta=case_meta,
            )
            return EADLCaseObj(
                id=case_id,
                query=query,
                response=response,
                domain=domain,
                keywords=keywords,
                meta=case_meta,
            )
        return EADLCaseObj(
            id=f"local-{int(time.time())}",
            query=query,
            response=response,
            domain=domain,
            keywords=keywords,
            meta=case_meta,
        )

    async def get_pending_cases(self, expert_id: int, limit: int = 20) -> Dict[str, Any]:
        if not self._manager:
            return {"cases": [], "total": 0}
        pending = await self._manager.get_pending_cases(expert_id)
        normalized = [_normalize_case(c) for c in pending[:limit]]
        return {"cases": normalized, "total": len(pending)}

    async def get_case(self, case_id: str) -> Optional[Dict[str, Any]]:
        if not self._manager:
            return None
        raw = await self._manager.get_case(case_id)
        if not raw:
            return None
        return {"case": _normalize_case(raw), **_normalize_case(raw)}

    async def submit_review(
        self,
        case_id: str,
        expert_id: int,
        verdict: str,
        comment: str = "",
    ) -> Dict[str, Any]:
        norm_verdict = _normalize_verdict(verdict)
        if not self._manager:
            return {"success": False, "message": "EADL manager unavailable"}

        case = await self._manager.get_case(case_id)
        if not case:
            return {"success": False, "message": "Case not found"}

        if comment and self._manager.semantic_store is None:
            from config import EADL_ENABLED
            if EADL_ENABLED:
                from eadl_semantic_store import get_semantic_store
                self._manager.semantic_store = get_semantic_store()
        status = await self._manager.resolve_case(
            case_id=case_id,
            reviewer_id=expert_id,
            verdict=norm_verdict,
            comment=comment or "",
        )
        return {
            "success": status in {"PENDING", "DISPUTED", "REVIEWED"},
            "status": status,
            "case_id": case_id,
            "verdict": norm_verdict,
            "reviewed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def get_expert_stats(self, expert_id: int) -> Dict[str, Any]:
        if not self._manager:
            return {"pending": 0, "reviewed": 0, "consensus": 0}

        pending = await self._manager.get_pending_cases()
        all_cases = self._manager._load_json(self._manager.cases_path, {})
        reviewed = [c for c in all_cases.values() if c.get("status") == "REVIEWED"]
        approved = [c for c in reviewed if c.get("verdict") == "APPROVE"]
        return {
            "pending": len(pending),
            "reviewed": len(reviewed),
            "consensus": len(approved),
        }

    async def get_admin_stats(self) -> Dict[str, Any]:
        stats = await self.get_expert_stats(0)
        requests = await self._manager.get_access_requests() if self._manager else {}
        stats["access_requests"] = len(requests)
        return stats

    async def request_access(self, user_id: int, user_info: Dict[str, Any]) -> Dict[str, Any]:
        if not self._manager:
            return {"success": False, "message": "EADL unavailable"}
        info_str = user_info.get("note") or user_info.get("name") or str(user_info)
        created = await self._manager.request_access(user_id, info_str)
        return {
            "success": created,
            "message": "درخواست شما ثبت شد" if created else "شما قبلاً دسترسی دارید",
        }
