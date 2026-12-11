"""
OLIGOBOT WebApp - Payment Service (ZarinPal REST v4 + Sandbox/Dev Mode)
Handles subscription upgrades, ZarinPal gateway requests, verification, and history.
"""

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

from ..backend.config import settings
from .subscription_service import SubscriptionService, TIER_DEFINITIONS


FALLBACK_PAYMENTS_FILE = Path(__file__).resolve().parent.parent / "data" / "payments.json"
FALLBACK_PAYMENTS_FILE.parent.mkdir(parents=True, exist_ok=True)


class PaymentService:
    """Payment creation & verification service."""

    def __init__(self):
        self.sub_service = SubscriptionService()

    def _load_payments(self) -> List[Dict[str, Any]]:
        if FALLBACK_PAYMENTS_FILE.exists():
            try:
                return json.loads(FALLBACK_PAYMENTS_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return []

    def _save_payments(self, payments: List[Dict[str, Any]]) -> None:
        tmp = FALLBACK_PAYMENTS_FILE.with_suffix(f".tmp.{os.getpid()}")
        tmp.write_text(json.dumps(payments, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, FALLBACK_PAYMENTS_FILE)

    async def create_payment(self, user_id: int, tier_id: str) -> Dict[str, Any]:
        tier = TIER_DEFINITIONS.get(tier_id)
        if not tier or tier["monthly_price"] <= 0:
            return {"success": False, "message": "پلن انتخابی نیاز به پرداخت ندارد یا نامعتبر است"}

        amount_toman = tier["monthly_price"]
        amount_rial = amount_toman * 10
        simulated = False
        if settings.ZARINPAL_MERCHANT_ID:
            authority = ""
            payment_url = ""
            try:
                import httpx
                base = "https://sandbox.zarinpal.com" if settings.ZARINPAL_SANDBOX else "https://api.zarinpal.com"
                pg_base = "https://sandbox.zarinpal.com/pg/StartPay" if settings.ZARINPAL_SANDBOX else "https://www.zarinpal.com/pg/StartPay"
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(
                        f"{base}/pg/v4/payment/request.json",
                        json={
                            "merchant_id": settings.ZARINPAL_MERCHANT_ID,
                            "amount": amount_rial,
                            "callback_url": settings.ZARINPAL_CALLBACK_URL,
                            "description": f"ارتقاء اشتراک الیگوبات به پلن {tier['label']} (کاربر {user_id})",
                        },
                    )
                    data = resp.json()
                    if data.get("data", {}).get("code") == 100:
                        authority = data["data"]["authority"]
                        payment_url = f"{pg_base}/{authority}"
                    else:
                        logger.error("ZarinPal payment request rejected: %s", data)
                        return {"success": False, "message": "درگاه پرداخت تراکنش را رد کرد"}
            except Exception:
                logger.exception("ZarinPal payment request failed")
                return {"success": False, "message": "اتصال به درگاه پرداخت برقرار نشد"}
        elif settings.ENVIRONMENT != "production" and settings.ZARINPAL_SANDBOX:
            # Local development simulation only — never available in production
            authority = f"SANDBOX-{uuid.uuid4().hex[:16].upper()}"
            payment_url = f"/?payment_callback=1&Authority={authority}&Status=OK"
            simulated = True
        else:
            return {"success": False, "message": "سرویس پرداخت پیکربندی نشده است (ZARINPAL_MERCHANT_ID تنظیم نشده)"}

        payments = self._load_payments()
        payments.append({
            "id": str(uuid.uuid4())[:12],
            "user_id": user_id,
            "tier": tier_id,
            "amount": amount_toman,
            "gateway": "zarinpal",
            "authority": authority,
            "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "verified_at": None,
        })
        self._save_payments(payments)

        return {
            "success": True,
            "authority": authority,
            "payment_url": payment_url,
            "amount": amount_toman,
            "tier": tier_id,
            "sandbox": simulated,
        }

    async def verify_payment(self, user_id: int, authority: str) -> Dict[str, Any]:
        payments = self._load_payments()
        record = next((p for p in payments if p["authority"] == authority and p["user_id"] == user_id), None)
        if not record:
            return {"success": False, "message": "تراکنش یافت نشد"}

        if record["status"] == "verified":
            return {"success": True, "already_verified": True, "tier": record["tier"]}

        ref_id = f"REF-{uuid.uuid4().hex[:8].upper()}"

        if authority.startswith("SANDBOX-"):
            if settings.ENVIRONMENT == "production" or not settings.ZARINPAL_SANDBOX:
                record["status"] = "failed"
                self._save_payments(payments)
                return {"success": False, "message": "پرداخت شبیه‌سازی‌شده در این محیط مجاز نیست"}
            verified_ok = True
        elif not settings.ZARINPAL_MERCHANT_ID:
            record["status"] = "failed"
            self._save_payments(payments)
            return {"success": False, "message": "سرویس پرداخت پیکربندی نشده است (ZARINPAL_MERCHANT_ID تنظیم نشده)"}
        else:
            verified_ok = False
            try:
                import httpx
                base = "https://sandbox.zarinpal.com" if settings.ZARINPAL_SANDBOX else "https://api.zarinpal.com"
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(
                        f"{base}/pg/v4/payment/verify.json",
                        json={
                            "merchant_id": settings.ZARINPAL_MERCHANT_ID,
                            "amount": record["amount"] * 10,
                            "authority": authority,
                        },
                    )
                    data = resp.json()
                    code = data.get("data", {}).get("code")
                    if code in (100, 101):
                        verified_ok = True
                        ref_id = str(data["data"].get("ref_id", ref_id))
            except Exception:
                verified_ok = False

        if not verified_ok:
            record["status"] = "failed"
            self._save_payments(payments)
            return {"success": False, "message": "تایید پرداخت با خطا مواجه شد"}

        record["status"] = "verified"
        record["ref_id"] = ref_id
        record["verified_at"] = datetime.now(timezone.utc).isoformat()
        self._save_payments(payments)

        await self.sub_service.set_user_tier(user_id, record["tier"], duration_days=30, note=f"ZarinPal {ref_id}")
        return {
            "success": True,
            "tier": record["tier"],
            "ref_id": ref_id,
            "message": "پرداخت با موفقیت تایید و اشتراک شما فعال شد",
        }

    async def get_history(self, user_id: int, limit: int = 20) -> Dict[str, Any]:
        payments = [p for p in self._load_payments() if p["user_id"] == user_id]
        payments.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return {"success": True, "payments": payments[:limit]}
