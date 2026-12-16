"""
OLIGOBOT WebApp - SSE (Server-Sent Events) Streaming
Real-time token streaming for chat responses
"""

import asyncio
import json
import uuid
from pathlib import Path

from prompt_builder import TEXT_GUIDANCE
from datetime import datetime
from dataclasses import dataclass
from typing import AsyncGenerator, Dict, Any, List, Optional

from fastapi import Request
from fastapi.responses import StreamingResponse
try:
    from sse_starlette.sse import EventSourceResponse
except ImportError:
    EventSourceResponse = None

from .config import settings
from ..core.rag_engine import RAGEngine
from ..core.eadl import EADLEngine
from ..core.router import LLMRouter
from ..core.entity_graph import EntityGraph


# ==========================================
# Data Classes
# ==========================================

@dataclass
class StreamChunk:
    type: str  # token, complete, error, metadata
    content: str = ""
    meta: Optional[Dict[str, Any]] = None


@dataclass
class StreamMetadata:
    intent: str = ""
    domain: str = ""
    confidence: float = 0.0
    references: List[Dict[str, Any]] = None
    eadl_meta: Optional[Dict[str, Any]] = None
    usage: Optional[Dict[str, int]] = None


# ==========================================
# Streaming Engine
# ==========================================

class StreamingEngine:
    """Handles SSE streaming for chat responses"""

    def __init__(self):
        self.rag_engine = RAGEngine()
        self.eadl_engine = EADLEngine()
        self.llm_router = LLMRouter()
        self.entity_graph = EntityGraph()

    async def stream_query(
        self,
        query: str,
        context: List[Dict[str, Any]] = None,
        show_references: bool = True,
        career_context: Optional[str] = None,
        language: str = "fa",
        user_id: Optional[int] = None
    ) -> AsyncGenerator[str, None]:
        """
        Stream query response via SSE

        Yields SSE-formatted events
        """
        message_id = str(uuid.uuid4())
        full_content = ""
        metadata = StreamMetadata()

        try:
            # Send initial metadata
            yield self._format_sse("metadata", "", {
                "message_id": message_id,
                "status": "started"
            })

            # Step 1: Analyze query intent and route
            intent_result = await self.llm_router.analyze_intent(query, context, career_context)
            metadata.intent = intent_result.intent
            metadata.domain = intent_result.domain
            metadata.confidence = intent_result.confidence

            # Step 2: Retrieve relevant documents (hybrid search)
            search_results = await self.rag_engine.hybrid_search(
                query=query,
                intent=intent_result,
                career_context=career_context,
                top_k=10
            )

            # Step 3: Build entity graph context
            entity_context = await self.entity_graph.get_context(query, search_results)

            # Step 4: Generate response with streaming
            async for chunk in self._stream_generation(
                query=query,
                context=context,
                search_results=search_results,
                entity_context=entity_context,
                intent_result=intent_result,
                career_context=career_context,
                language=language
            ):
                if chunk.type == "token":
                    full_content += chunk.content
                    yield self._format_sse("token", chunk.content)
                elif chunk.type == "metadata":
                    if chunk.meta:
                        # Update metadata
                        if "references" in chunk.meta:
                            metadata.references = chunk.meta["references"]
                        if "eadl_meta" in chunk.meta:
                            metadata.eadl_meta = chunk.meta["eadl_meta"]
                        if "usage" in chunk.meta:
                            metadata.usage = chunk.meta["usage"]
                    yield self._format_sse("metadata", "", chunk.meta or {})
                elif chunk.type == "error":
                    yield self._format_sse("error", chunk.content)
                    return

            # Step 5: EADL check (if applicable)
            if metadata.confidence < settings.EADL_CONFIDENCE_THRESHOLD or intent_result.requires_expert_review:
                eadl_case = await self.eadl_engine.create_case(
                    query=query,
                    response=full_content,
                    metadata={
                        "intent": metadata.intent,
                        "domain": metadata.domain,
                        "confidence": metadata.confidence,
                    },
                    user_id=user_id
                )
                metadata.eadl_meta = {
                    "case_id": eadl_case.id,
                    "status": "pending",
                    "requires_review": True,
                    "confidence_score": metadata.confidence,
                }

            # Record usage
            if user_id:
                try:
                    from ..services.user_service import UserService
                    await UserService().record_query_usage(user_id, "query")
                except Exception:
                    pass

            # Step 6: Format references if requested
            references = []
            if show_references and search_results:
                references = self._format_references(search_results)

            # Final completion event
            yield self._format_sse("complete", "", {
                "message_id": message_id,
                "content": full_content,
                "references": references,
                "eadl_meta": metadata.eadl_meta,
                "usage": metadata.usage,
                "intent": metadata.intent,
                "domain": metadata.domain,
                "confidence": metadata.confidence
            })

        except Exception as e:
            yield self._format_sse("error", f"Stream error: {str(e)}")
        finally:
            # Cleanup if needed
            pass

    async def _stream_generation(
        self,
        query: str,
        context: List[Dict[str, Any]],
        search_results: List[Dict[str, Any]],
        entity_context: Dict[str, Any],
        intent_result: Any,
        career_context: Optional[str],
        language: str
    ) -> AsyncGenerator[StreamChunk, None]:
        """
        Stream response tokens from LLM
        This is where the actual token-by-token streaming happens
        """
        # Prepare prompt with context
        prompt = self._build_prompt(
            query=query,
            context=context,
            search_results=search_results,
            entity_context=entity_context,
            intent_result=intent_result,
            career_context=career_context,
            language=language
        )

        # Send references metadata early
        references_data = self._format_references(search_results)
        yield StreamChunk(type="metadata", meta={"references": references_data})

        # Stream from LLM
        async for token in self.llm_router.stream_generate(prompt, intent_result.model_preference):
            yield StreamChunk(type="token", content=token)

        # Send usage metadata at the end
        yield StreamChunk(type="metadata", meta={
            "usage": {
                "prompt_tokens": len(prompt.split()),
                "completion_tokens": 0,  # Will be updated by router
                "total_tokens": 0
            }
        })

    def _build_prompt(
        self,
        query: str,
        context: List[Dict[str, Any]],
        search_results: List[Dict[str, Any]],
        entity_context: Dict[str, Any],
        intent_result: Any,
        career_context: Optional[str],
        language: str
    ) -> str:
        """Build the complete prompt for LLM"""
        # System prompt based on career
        system_prompts = {
            "lab_technician": "شما یک تکنیکشن آزمایشگاه مجرب هستید. پاسخ‌های فنی، دقیق و بر اساس استانداردهای آزمایشگاهی دهید.",
            "pathologist": "شما یک متخصص پاتولوژی هستید. تحلیل‌های عمیق و تشریحی ارائه دهید.",
            "clinician": "شما یک پزشک بالینی هستید. تمرکز بر کاربرد بالینی و درمان بیمار.",
            "student": "شما یک مشاور آموزشی هستید. توضیحات ساده، مثال‌های آموزشی و منابع یادگیری ارائه دهید.",
            "researcher": "شما یک پژوهشگر هستید. ارجاعات دقیق، متدولوژی و تحلیل‌های عمیق ارائه دهید.",
            "general": "شما یک دستیار هوشمند آزمایشگاهی هستید. پاسخ‌های دقیق، کاربردی و با استناد ارائه دهید."
        }

        system_prompt = system_prompts.get(career_context, system_prompts["general"])
        if intent_result.intent in {"DIAGNOSTIC", "EDUCATIONAL"} and intent_result.domain in TEXT_GUIDANCE:
            from config import PSL_PATH

            fallback = TEXT_GUIDANCE[intent_result.domain]
            try:
                custom = (Path(PSL_PATH) / f"{intent_result.domain}.md").read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                custom = ""
            system_prompt += "\n\n" + (custom.strip() or fallback)


        # Build context from search results
        context_text = ""
        if search_results:
            context_text = "\n\nمراجع و منابع:\n"
            for i, result in enumerate(search_results[:5], 1):
                context_text += f"\n[{i}] {result.get('title', 'بدون عنوان')}\n"
                context_text += f"منبع: {result.get('source', 'نامشخص')}\n"
                if result.get('content'):
                    context_text += f"محتوا: {result['content'][:500]}...\n"

        # Build conversation context
        conv_context = ""
        if context:
            conv_context = "\n\nمکالمه قبلی:\n"
            for msg in context[-5:]:
                role = "کاربر" if msg.get("type") == "user" else "دستیار"
                conv_context += f"{role}: {msg.get('content', '')[:200]}\n"

        # Entity context
        entity_text = ""
        if entity_context.get("entities"):
            entity_text = "\n\nموجودیت‌های مرتبط:\n"
            for entity in entity_context["entities"][:10]:
                entity_text += f"- {entity['name']} ({entity['type']}): {entity.get('description', '')[:100]}\n"

        # Language instruction
        lang_instruction = "پاسخ به زبان فارسی" if language == "fa" else "Answer in English"

        prompt = f"""<|system|>
{system_prompt}
{lang_instruction}.
از اطلاعات مراجع بالا برای پاسخ دقیق استفاده کنید.
در صورت عدم اطمینان، بوضوح بیان کنید.
{entity_text}
{context_text}
{conv_context}
<|user|>
{query}
<|assistant|>
"""

        return prompt

    def _format_references(self, search_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Format search results as references"""
        references = []
        for i, result in enumerate(search_results[:10], 1):
            references.append({
                "id": i,
                "title": result.get("title", "بدون عنوان"),
                "source": result.get("source", "نامشخص"),
                "url": result.get("url", ""),
                "snippet": result.get("content", "")[:300] + "..." if len(result.get("content", "")) > 300 else result.get("content", ""),
                "page": result.get("page"),
                "score": result.get("score"),
                "type": result.get("type", "document"),
                "metadata": result.get("metadata", {})
            })
        return references

    def _format_sse(self, event_type: str, data: str = "", meta: Dict[str, Any] = None) -> str:
        """Format data as SSE event"""
        payload = {"type": event_type}
        if data:
            payload["content"] = data
            if event_type == "error":
                payload["message"] = data
        if meta:
            payload["meta"] = meta
            if event_type == "complete":
                payload.update(meta)

        return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


# ==========================================
# Streaming Response Helper
# ==========================================

async def create_streaming_response(
    request: Request,
    query: str,
    context: List[Dict[str, Any]] = None,
    show_references: bool = True,
    career_context: Optional[str] = None,
    language: str = "fa",
    user_id: Optional[int] = None
) -> StreamingResponse:
    """
    Create SSE streaming response for FastAPI endpoint
    """
    engine = StreamingEngine()

    async def event_generator():
        try:
            async for event in engine.stream_query(
                query=query,
                context=context,
                show_references=show_references,
                career_context=career_context,
                language=language,
                user_id=user_id
            ):
                # Check if client disconnected
                if await request.is_disconnected():
                    break
                yield event
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )


# ==========================================
# EventSourceResponse Alternative (using sse-starlette)
# ==========================================

async def create_event_source_response(
    request: Request,
    query: str,
    context: List[Dict[str, Any]] = None,
    show_references: bool = True,
    career_context: Optional[str] = None,
    language: str = "fa",
    user_id: Optional[int] = None
):
    """
    Create EventSourceResponse using sse-starlette (falls back to StreamingResponse).
    """
    if EventSourceResponse is None:
        return await create_streaming_response(
            request=request,
            query=query,
            context=context,
            show_references=show_references,
            career_context=career_context,
            language=language,
            user_id=user_id,
        )
    engine = StreamingEngine()

    async def event_publisher():
        try:
            async for event in engine.stream_query(
                query=query,
                context=context,
                show_references=show_references,
                career_context=career_context,
                language=language,
                user_id=user_id
            ):
                if await request.is_disconnected():
                    break
                # Parse the SSE event to extract data
                if event.startswith("data: "):
                    data_str = event[6:].strip()
                    if data_str:
                        try:
                            data = json.loads(data_str)
                            yield data
                        except json.JSONDecodeError:
                            yield {"type": "token", "content": data_str}
        except Exception as e:
            yield {"type": "error", "content": str(e)}

    return EventSourceResponse(event_publisher())


# ==========================================
# Export
# ==========================================

__all__ = [
    'StreamingEngine',
    'StreamChunk',
    'StreamMetadata',
    'create_streaming_response',
    'create_event_source_response'
]