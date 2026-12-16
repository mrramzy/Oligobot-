"""
OLIGOBOT WebApp - RAG Engine Adapter
Provides hybrid search, image/document analysis, and file storage backed by OLIGOBOT V10 modules.
"""

import io
import os
import uuid
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional


UPLOAD_ROOT = Path(__file__).resolve().parent.parent / "data" / "uploads"
IMAGE_DIR = UPLOAD_ROOT / "images"
DOC_DIR = UPLOAD_ROOT / "documents"
IMAGE_DIR.mkdir(parents=True, exist_ok=True)
DOC_DIR.mkdir(parents=True, exist_ok=True)


class RAGEngine:
    """Adapter around OLIGOBOT's retrieval, vision, and document pipelines."""

    def __init__(self):
        self._rag_system = None
        self._rag_init_attempted = False

    def _get_rag_system(self):
        if self._rag_init_attempted:
            return self._rag_system
        self._rag_init_attempted = True
        try:
            from rag_engine import RAGSystem
            self._rag_system = RAGSystem()
        except Exception:
            self._rag_system = None
        return self._rag_system

    async def hybrid_search(
        self,
        query: str,
        intent: Any = None,
        career_context: Optional[str] = None,
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant knowledge chunks using async_text_search or safe fallback."""
        intent_name = getattr(intent, "intent", str(intent or ""))
        if intent_name == "CASUAL":
            return []

        try:
            from async_rag_search import async_text_search
            docs = await async_text_search(query=query, k=top_k)
            results: List[Dict[str, Any]] = []
            for idx, doc in enumerate(docs[:top_k], 1):
                if isinstance(doc, dict):
                    meta = {k: v for k, v in doc.items() if k not in {"content", "page_content", "metadata"}}
                    meta.update(doc.get("metadata") or {})
                    content = doc.get("content") or doc.get("page_content") or ""
                else:
                    meta = getattr(doc, "metadata", {}) or {}
                    content = getattr(doc, "page_content", "") or str(doc)
                results.append({
                    "id": idx,
                    "title": meta.get("title") or meta.get("source") or f"مرجع {idx}",
                    "source": meta.get("source", "Knowledge Base"),
                    "page": meta.get("page"),
                    "url": meta.get("url", ""),
                    "content": content,
                    "score": meta.get("score", meta.get("hybrid_score")),
                    "type": meta.get("type", "document"),
                    "metadata": meta,
                })
            return results
        except Exception:
            return []

    async def search(
        self,
        q: str,
        doc_type: Optional[str] = None,
        limit: int = 10,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        results = await self.hybrid_search(query=q, top_k=limit)
        if doc_type:
            results = [r for r in results if r.get("type") == doc_type]
        return {"query": q, "results": results, "total": len(results)}

    async def store_image(self, content: bytes, mime_type: str, user_id: int) -> str:
        ext_map = {
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "image/heic": ".heic",
        }
        ext = ext_map.get(mime_type, ".bin")
        image_id = f"img_{user_id}_{uuid.uuid4().hex[:12]}{ext}"
        target = IMAGE_DIR / image_id
        target.write_bytes(content)
        return image_id

    def get_image_path(self, image_id: str) -> Optional[Path]:
        safe_name = os.path.basename(image_id)
        target = IMAGE_DIR / safe_name
        return target if target.exists() and target.is_file() else None

    async def store_document(self, content: bytes, mime_type: str, filename: str, user_id: int) -> str:
        ext = Path(filename or "file.txt").suffix or ".txt"
        doc_id = f"doc_{user_id}_{uuid.uuid4().hex[:12]}{ext}"
        target = DOC_DIR / doc_id
        target.write_bytes(content)
        return doc_id

    def get_document_path(self, doc_id: str) -> Optional[Path]:
        safe_name = os.path.basename(doc_id)
        target = DOC_DIR / safe_name
        return target if target.exists() and target.is_file() else None

    @staticmethod
    def extract_document_text(file_data: bytes, mime_type: str, filename: str = "") -> str:
        ext = Path(filename or "").suffix.lower()
        if mime_type == "text/plain" or ext == ".txt":
            return file_data.decode("utf-8", errors="replace")

        if ext == ".docx" or "wordprocessingml" in (mime_type or ""):
            try:
                with zipfile.ZipFile(io.BytesIO(file_data)) as zf:
                    if "word/document.xml" in zf.namelist():
                        xml_bytes = zf.read("word/document.xml")
                        root = ET.fromstring(xml_bytes)
                        texts = [elem.text for elem in root.iter() if elem.text]
                        return "\n".join(texts)
            except Exception:
                pass

        if mime_type == "application/pdf" or ext == ".pdf":
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(file_data))
                return "\n".join(page.extract_text() or "" for page in reader.pages)
            except Exception:
                try:
                    import fitz  # PyMuPDF
                    doc = fitz.open(stream=file_data, filetype="pdf")
                    return "\n".join(page.get_text() for page in doc)
                except Exception:
                    return ""

        return ""

    async def analyze_image(
        self,
        image_data: bytes,
        mime_type: str,
        expected_category: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        image_id = await self.store_image(image_data, mime_type, user_id or 0)
        vision_result: Dict[str, Any] = {
            "category": expected_category or "OTHER",
            "keywords": "",
            "findings": "",
        }
        analysis_text = ""

        try:
            from PIL import Image
            from ai_models import analyze_image_for_rag

            pil_img = Image.open(io.BytesIO(image_data))
            vision_result = await analyze_image_for_rag(pil_img, expected_category=expected_category)
            rag = self._get_rag_system()
            if rag is not None:
                answer, _, _ = await rag.process_query(
                    user_id=user_id or 0,
                    user_query="تحلیل تصویر آزمایشگاهی",
                    chat_history=[],
                    strategy={
                        "use_rag": True, "mode": "image", "show_references": True,
                        "language": "fa", "vision_result": vision_result,
                    },
                    image_obj=pil_img,
                )
                analysis_text = answer
        except Exception as e:
            findings = vision_result.get("findings") or ""
            analysis_text = (
                findings
                or f"تصویر با موفقیت دریافت و ذخیره شد (شناسه: `{image_id}`). "
                f"برای تحلیل خودکار بینایی، مدل‌های Vision و کتابخانه PIL باید پیکربندی شده باشند. ({type(e).__name__})"
            )

        return {
            "success": True,
            "image_id": image_id,
            "file_id": image_id,
            "url": f"/api/v1/images/{image_id}",
            "category": vision_result.get("category", "OTHER"),
            "keywords": vision_result.get("keywords", ""),
            "findings": vision_result.get("findings", ""),
            "analysis": analysis_text or vision_result.get("findings", ""),
        }

    async def analyze_document(
        self,
        file_data: bytes,
        mime_type: str,
        filename: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        doc_id = await self.store_document(file_data, mime_type, filename or "document", user_id or 0)
        extracted = self.extract_document_text(file_data, mime_type, filename or "")
        preview = extracted[:4000]
        return {
            "success": True,
            "document_id": doc_id,
            "file_id": doc_id,
            "filename": filename,
            "url": f"/api/v1/documents/{doc_id}",
            "extracted_text": preview,
            "char_count": len(extracted),
            "analysis": (
                f"فایل **{filename or doc_id}** پردازش شد ({len(extracted)} کاراکتر استخراج شد).\n\n"
                + (f"پیش‌نمایش محتوا:\n\n{preview[:800]}" if preview else "متن قابل استخراج در فایل یافت نشد.")
            ),
        }
