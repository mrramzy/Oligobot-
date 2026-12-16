# -*- coding: utf-8 -*-
"""
Experience-Aware Diagnostic Layer (EADL) Manager.
Manages dynamic feedback and expert authorization.
"""
import json
import os
import asyncio
from filelock import AsyncFileLock
import uuid
import time
from typing import Dict, Any, List
from logging_config import get_logger

logger = get_logger(__name__)

class EADLManager:
    """
    Experience-Aware Diagnostic Layer (EADL) Manager.
    Features:
    1. Dynamic Knowledge: Records feedback on domains/keywords.
    2. Access Control: Only authorized 'experts' can provide feedback.
    """
    def __init__(self, storage_file: str = None, config_file: str = None):
        from config import EADL_MEMORY_PATH, EADL_CONFIG_PATH, EADL_CASES_PATH
        self.storage_path = storage_file or EADL_MEMORY_PATH
        self.config_path = config_file or EADL_CONFIG_PATH
        self.cases_path = EADL_CASES_PATH
        self.lock = asyncio.Lock()
        # لایه‌ی یادگیری معنایی (توسط RAGSystem تزریق می‌شود). اگر None باشد، فقط آمار کار می‌کند.
        self.semantic_store = None
        self.extra_reviewers = set()

        self._ensure_files()
        self._config_stamp = os.stat(self.config_path).st_mtime_ns
        self.config = self._load_json(self.config_path, default={"experts": [], "admins": [], "requests": {}})

    def _ensure_files(self):
        if not os.path.exists(self.storage_path):
            self._write_json_sync(self.storage_path, {"domains": {}, "keywords": {}, "global_stats": {"total_feedback": 0}})
        
        if not os.path.exists(self.config_path):
            # Default config
            self._write_json_sync(self.config_path, {"experts": [], "admins": [], "requests": {}})
            
        if not os.path.exists(self.cases_path):
            self._write_json_sync(self.cases_path, {})

    def _load_json(self, path: str, default: Any) -> Any:
        from json_safe import load_json_safe
        return load_json_safe(path, default)

    def _write_json_sync(self, path: str, data: Any):
        # نوشتن اتمیک: اول به فایل موقت در همان پوشه، سپس os.replace (rename اتمیک).
        # اگر وسط نوشتن کرش شود، فایل اصلی سالم می‌ماند (نه نیمه‌نوشته/خراب).
        from json_safe import atomic_write_json
        atomic_write_json(path, data)

    async def _save_data(self, data: Dict[str, Any], path: str):
        await asyncio.to_thread(self._write_json_sync, path, data)

    # --- AUTHORIZATION ---
    def _refresh_team(self):
        try:
            stamp = os.stat(self.config_path).st_mtime_ns
            if stamp != self._config_stamp:
                self.config = self._load_json(self.config_path, {})
                self._config_stamp = stamp
        except OSError:
            self.config = {}
            self._config_stamp = None

    def is_authorized(self, user_id: int) -> bool:
        self._refresh_team()
        admins = self.config.get("admins", [])
        experts = self.config.get("experts", [])
        from config import ADMIN_USER_IDS
        return user_id in admins or user_id in experts or user_id in ADMIN_USER_IDS or user_id in self.extra_reviewers

    def is_admin(self, user_id: int) -> bool:
        self._refresh_team()
        return user_id in self.config.get("admins", [])

    # --- ACCESS REQUEST MANAGEMENT ---
    async def request_access(self, user_id: int, user_info: str) -> bool:
        """Submits a request for EADL access."""
        async with self.lock, AsyncFileLock(str(self.config_path) + ".lock", timeout=5):
            self.config = await asyncio.to_thread(self._load_json, self.config_path, {"experts": [], "admins": [], "requests": {}})
            
            if user_id in self.config["experts"] or user_id in self.config["admins"]:
                return False # Already authorized
            
            if "requests" not in self.config:
                self.config["requests"] = {}
                
            self.config["requests"][str(user_id)] = {
                "user_info": user_info,
                "timestamp": time.time()
            }
            await self._save_data(self.config, self.config_path)
            return True

    async def get_access_requests(self) -> Dict[str, Dict]:
        """Returns pending access requests."""
        self.config = await asyncio.to_thread(self._load_json, self.config_path, {"experts": [], "admins": [], "requests": {}})
        return self.config.get("requests", {})

    async def process_access_request(self, user_id: int, approved: bool):
        """Approves or rejects a request."""
        async with self.lock, AsyncFileLock(str(self.config_path) + ".lock", timeout=5):
            self.config = await asyncio.to_thread(self._load_json, self.config_path, {"experts": [], "admins": [], "requests": {}})
            uid_str = str(user_id)
            
            # Remove from requests
            if uid_str not in self.config.get("requests", {}):
                return False
            del self.config["requests"][uid_str]
            
            if approved:
                if user_id not in self.config["experts"]:
                    self.config["experts"].append(user_id)
            
            await self._save_data(self.config, self.config_path)
            return True

    # --- STATISTICS & SCORING ---
    async def get_stats(self, domain: str, keywords: List[str]) -> Dict[str, Any]:
        data = await asyncio.to_thread(self._load_json, self.storage_path, {"domains": {}, "keywords": {}})
        
        # Historical buckets overlap. Count only finalized cases in the new domain bucket.
        stats = data.get("reviewed_domains", {}).get(domain, {})
        total = stats.get("total", 0)
        errors = stats.get("incorrect", 0)
        rate = errors / total if total else None
        return {"total_feedback": total, "error_rate": rate,
                "status": "CAUTION" if errors and rate >= 0.5 else "NEUTRAL"}

    async def record_feedback(self, user_id: int, domain: str, keywords: List[str], feedback_type: str) -> bool:
        if not self.is_authorized(user_id):
            return False

        async with self.lock, AsyncFileLock(str(self.storage_path) + ".lock", timeout=5):
            data = await asyncio.to_thread(self._load_json, self.storage_path, {})
            
            bucket = data.setdefault("reviewed_domains", {}).setdefault(
                domain, {"total": 0, "incorrect": 0})
            bucket["total"] += 1
            bucket["incorrect"] += int(feedback_type == "incorrect")
            # Update Domain
            if domain:
                if domain not in data["domains"]:
                    data["domains"][domain] = {"total": 0, "correct": 0, "incorrect": 0}
                data["domains"][domain]["total"] += 1
                if feedback_type == "correct":
                    data["domains"][domain]["correct"] += 1
                elif feedback_type in ["incorrect", "warning"]:
                    data["domains"][domain]["incorrect"] += 1

            # Update Keywords
            for kw in set(keywords):
                if kw not in data["keywords"]:
                    data["keywords"][kw] = {"total": 0, "correct": 0, "incorrect": 0}
                data["keywords"][kw]["total"] += 1
                if feedback_type == "correct":
                    data["keywords"][kw]["correct"] += 1
                elif feedback_type in ["incorrect", "warning"]:
                    data["keywords"][kw]["incorrect"] += 1
            
            data["global_stats"]["total_feedback"] += 1
            await self._save_data(data, self.storage_path)
            logger.info(f"🧠 EADL Feedback: {feedback_type} | User: {user_id}")
            return True

    # --- CASE MANAGEMENT (NEW ARCHITECTURE) ---
    async def submit_case(self, user_id: int, query_text: str, response_text: str, domain: str, keywords: List[str], meta: Dict) -> str:
        """Submits a new case to the pending review queue."""
        case_id = str(uuid.uuid4())[:8]
        case_data = {
            "id": case_id,
            "user_id": user_id,
            "query": query_text,
            "response": response_text,
            "domain": domain,
            "keywords": keywords,
            "meta": meta,
            "timestamp": time.time(),
            "status": "PENDING"  # PENDING, REVIEWED
        }
        
        async with self.lock, AsyncFileLock(str(self.cases_path) + ".lock", timeout=5):
            all_cases = await asyncio.to_thread(self._load_json, self.cases_path, {})
            all_cases[case_id] = case_data
            await self._save_data(all_cases, self.cases_path)
        
        return case_id

    async def get_pending_cases(self, reviewer_id=None) -> List[Dict]:
        """Retrieves all cases waiting for review."""
        all_cases = await asyncio.to_thread(self._load_json, self.cases_path, {})
        pending = [c for c in all_cases.values() if c["status"] == "PENDING"
                   and str(reviewer_id) not in c.get("reviews", {})]
        return sorted(pending, key=lambda x: (
            bool(x.get("meta", {}).get("visual_review")), x["timestamp"]), reverse=True)

    async def disputed_cases(self) -> List[Dict]:
        cases = await asyncio.to_thread(self._load_json, self.cases_path, {})
        return sorted((case for case in cases.values() if case["status"] == "DISPUTED"),
                      key=lambda case: case["timestamp"])

    async def reopen_dispute(self, case_id: str, admin_id: int):
        """Retire the disputed round and issue a new ID to invalidate old buttons."""
        from config import ADMIN_USER_IDS
        if not (self.is_admin(admin_id) or admin_id in ADMIN_USER_IDS):
            return None
        async with self.lock, AsyncFileLock(str(self.cases_path) + ".lock", timeout=5):
            cases = await asyncio.to_thread(self._load_json, self.cases_path, {})
            old = cases.get(case_id)
            if not old or old["status"] != "DISPUTED":
                return None
            new_id = uuid.uuid4().hex[:16]
            now = time.time()
            new = {key: old[key] for key in ("user_id", "query", "response", "domain", "keywords", "meta")}
            new.update(id=new_id, previous_round=case_id, timestamp=now, status="PENDING")
            old.update(status="SUPERSEDED", next_round=new_id, reopened_by=admin_id, reopened_at=now)
            cases[new_id] = new
            await self._save_data(cases, self.cases_path)
            return new_id

    async def withdraw_image_guide(self, case_id: str, admin_id: int, reason: str):
        """Withdraw a guide without editing the associated review or its votes."""
        from config import ADMIN_USER_IDS, EADL_MIN_CONSENSUS
        from eadl_image_memory import reviewed_image_guide

        if admin_id not in ADMIN_USER_IDS and not self.is_admin(admin_id):
            return "UNAUTHORIZED"
        reason = reason.strip()
        if not 1 <= len(reason) <= 500:
            return "INVALID_REASON"

        async with self.lock, AsyncFileLock(str(self.cases_path) + ".lock", timeout=5):
            cases = await asyncio.to_thread(self._load_json, self.cases_path, {})
            case = cases.get(case_id)
            if case is None:
                return "NOT_FOUND"
            if "image_guide_withdrawal" in case:
                return "WITHDRAWN"
            if reviewed_image_guide(case, EADL_MIN_CONSENSUS) is None:
                return "INELIGIBLE"
            case["image_guide_withdrawal"] = {
                "admin_id": admin_id, "reason": reason, "time": time.time(),
            }
            await self._save_data(cases, self.cases_path)
        return "WITHDRAWN"

    async def image_guide_candidates(self, observed: Dict) -> Dict:
        from config import EADL_MIN_CONSENSUS
        from eadl_image_memory import match_reviewed_guides, observations

        if len(observations(observed)) < 2:
            return {"matches": 0, "conflicting": False}
        cases = await asyncio.to_thread(self._load_json, self.cases_path, {})
        return match_reviewed_guides(cases.values() if isinstance(cases, dict) else (),
                                     observed, EADL_MIN_CONSENSUS)

    async def get_case(self, case_id: str) -> Dict:
        all_cases = await asyncio.to_thread(self._load_json, self.cases_path, {})
        return all_cases.get(case_id)

    async def resolve_case(self, case_id: str, reviewer_id: int, verdict: str, comment: str = "") -> str:
        """One immutable vote per reviewer. Only unanimous, same-case decisions can close."""
        from config import EADL_MIN_CONSENSUS
        if not self.is_authorized(reviewer_id):
            return "UNAUTHORIZED"
        if verdict not in {"APPROVE", "REJECT", "CORRECT", "ENDORSE"}:
            return "INVALID"
        key = str(reviewer_id)
        async with self.lock, AsyncFileLock(str(self.cases_path) + ".lock", timeout=5):
            cases = await asyncio.to_thread(self._load_json, self.cases_path, {})
            case = cases.get(case_id)
            if not case or case["status"] != "PENDING":
                return "CLOSED"
            votes = case.setdefault("reviews", {})
            if key in votes:
                return "DUPLICATE"
            if verdict == "ENDORSE":
                # The initial proposal is immutable and visible in full on the review card.
                comment = next(iter(votes.values()), {}).get("comment", "")
                if not comment:
                    return "INVALID"
            comment = "" if verdict == "APPROVE" else comment.strip()
            if verdict == "CORRECT" and not comment:
                return "INVALID"
            decision = "APPROVE" if verdict == "APPROVE" else "REJECT"
            votes[key] = {"verdict": decision, "comment": comment, "time": time.time()}
            positions = {(v["verdict"], v["comment"]) for v in votes.values()}
            if len(positions) > 1:
                case["status"] = "DISPUTED"
            elif len(votes) >= max(2, EADL_MIN_CONSENSUS):
                case.update(status="REVIEWED", verdict=decision, reviewer_id=reviewer_id,
                            comment=comment, review_time=time.time())
            await self._save_data(cases, self.cases_path)
            if case["status"] != "REVIEWED":
                return case["status"]

        feedback = "correct" if decision == "APPROVE" else "incorrect"
        await self.record_feedback(reviewer_id, case["domain"], case["keywords"], feedback)
        # A caption cannot identify the contents of an image or a document.
        if self.semantic_store and comment and case.get("meta", {}).get("case_type") not in {"IMAGE", "DOC"}:
            try:
                if not await self.semantic_store.add_correction(case):
                    logger.warning("EADL correction not indexed for case %s", case_id)
            except Exception:
                logger.exception("EADL indexing failed")
        await self.prune_old_cases()
        return "REVIEWED"

    async def prune_old_cases(self, retention_days: int = None):
        """کیس‌های REVIEWED قدیمی‌تر از retention_days را از صف JSON حذف می‌کند."""
        if retention_days is None:
            try:
                from config import EADL_CASE_RETENTION_DAYS
                retention_days = EADL_CASE_RETENTION_DAYS
            except Exception:
                retention_days = 30
        cutoff = time.time() - retention_days * 86400
        async with self.lock, AsyncFileLock(str(self.cases_path) + ".lock", timeout=5):
            all_cases = await asyncio.to_thread(self._load_json, self.cases_path, {})
            to_delete = [
                cid for cid, c in all_cases.items()
                if c.get("status") == "REVIEWED" and c.get("review_time", c.get("timestamp", 0)) < cutoff
            ]
            if to_delete:
                for cid in to_delete:
                    del all_cases[cid]
                await self._save_data(all_cases, self.cases_path)
                logger.info(f"🧹 EADL prune: {len(to_delete)} کیس قدیمی حذف شد.")