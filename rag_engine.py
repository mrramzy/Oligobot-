# -*- coding: utf-8 -*-
"""
Main RAG Engine - DEFINITIVE & FULLY RESTORED (v13.0)

This is the definitive, correct, and final version.
It restores ALL original components, including the on-demand specialized
prompt loader and all original imports. The dual-mode RAG search logic.


"""

import os
from atlas_search import COMPARE, search_atlas
from config import HEMATOLOGY_ATLAS, HEMATOLOGY_VISUAL_MANIFEST, HEMATOLOGY_VISUAL_IMAGES
from morphology_atlas import compare_image, comparison_text, observations as atlas_observations
from rank_fusion import fuse_search_results
from routing import image_domain, interleave_providers, text_domain
import asyncio
import json
from collections import defaultdict
from typing import List, Dict, Any, Optional, AsyncGenerator, Tuple
import numpy as np
from PIL import Image
from config import RERANKER_ENABLED, VISUAL_INDEX_PATH, EADL_ENABLED, EADL_IMAGE_SHADOW

# ✅ ALL ORIGINAL CORE COMPONENTS ARE RESTORED.
from redis_cache import RAGCache
from keyword_extractor import KeywordExtractor
from citation_manager import CitationManager
from input_validator import InputValidator
from exceptions import InvalidInputError
from logging_config import setup_logging, get_logger # CORRECT IMPORT

# ✅ ALL ORIGINAL AI, SEARCH, AND UTILITY MODULES ARE RESTORED.
from ai_models import generate_response, generate_response_stream, refine_search_query, analyze_image_for_rag
from embeddings import MyGoogleEmbeddings, LocalEmbeddings, get_rag_embeddings
from async_rag_search import async_text_search, knowledge_base_orchestrator
from utils import detect_clinical_domain, get_time_prompt_hint
from config import ROUTER, RERANKER_MODEL, EMBEDDING_MODEL # Import main heavy model & Reranker
from key_manager import KeyManager # ✅ Key Rotation Manager
from eadl_manager import EADLManager # ✅ EADL Manager
from prompt_provenance import psl_revision
from prompt_builder import build_system_prompt, VIP_SOURCES, GUIDELINE_SOURCES
from entity_extractor import get_entity_extractor
from token_config import (
    RAG_MAX_DOCS, RAG_MAX_DOC_CHARS, ENTITY_TOP_K,
    ENTITY_RELATED_PER_ENTITY, ENTITY_MAX_RELATIONSHIPS,
    MEMORY_MAX_TOPICS, MEMORY_KEYWORDS_PER_TOPIC
)

setup_logging()
logger = get_logger(__name__)


class PromptCache:
    def __init__(self, core_prompt_keys: List[str]):
        self.prompts = {}
        self.core_prompt_keys = core_prompt_keys
        from config import PSL_PATH
        self.psl_path = PSL_PATH
        self._load_core_prompts()

    def _load_core_prompts(self):
        for key in self.core_prompt_keys:
            try:
                path = os.path.join(self.psl_path, f"{key}.md")
                with open(path, "r", encoding="utf-8") as f:
                    self.prompts[key] = f.read()
            except Exception as e:
                logger.error(f"CRITICAL: Failed to cache core prompt '{key}': {e}")

    def get_all_core(self) -> List[str]:
        return [self.prompts.get(key, "") for key in self.core_prompt_keys]

    def get(self, key: str) -> str:
        return self.prompts.get(key, "")


# --- The Definitive, Correctly Restored RAG System ---
class RAGSystem:
    def __init__(self):
        self.cache = RAGCache()
        self.citation_manager = CitationManager()
        self.validator = InputValidator()
        self.keyword_extractor = KeywordExtractor()
        core_prompts = ["system_core", "human_interaction", "prompt_injection_shield", "diagnostic_protocol"]
        self.prompt_cache = PromptCache(core_prompt_keys=core_prompts)
        self.eadl = EADLManager() # ✅ Initialize EADL
        from eadl_semantic_store import get_semantic_store
        self.eadl_store = get_semantic_store() if EADL_ENABLED else None
        self.eadl.semantic_store = self.eadl_store
        from config import PSL_PATH
        self.psl_path = PSL_PATH

        # Entity extraction for enhanced retrieval
        self.entity_extractor = get_entity_extractor()

        # Initialize Cross-Encoder for Advanced Reranking
        self.reranker = None
        if RERANKER_ENABLED:
            import torch
            from sentence_transformers import CrossEncoder
            device = "cuda" if torch.cuda.is_available() else "cpu"
            self.reranker = CrossEncoder(RERANKER_MODEL, device=device)

        # 🧠 Initialize models for semantic grouping
        # ✅ منبع واحد امبدینگ: FAISS با همان مدلی که ایندکس را ساخته (آروان bge-m3) گروه‌بندی می‌شود،
        #    نه مدل مرده‌ی گوگل. وگرنه dedup با وکتورهای ناهماهنگ/۴۰۳ خراب می‌شود.
        # ⚠️ ChromaDB فعلاً غیرفعال است (PROVIDER_PRIORITY=["FAISS"])، پس embedderِ لوکالِ آن
        #    لود نمی‌شود تا مدلِ سنگینِ ~۲GB بیخود در رم نیاید. وقتی Chroma پر و فعال شد،
        #    یک ردیف "ChromaDB": LocalEmbeddings("BAAI/bge-m3") به این dict برگردان.
        rag_embedder = get_rag_embeddings()
        self.embedding_models = {
            "FAISS": rag_embedder,
        }
        
        # ✅ ORIGINAL INIT MESSAGE RESTORED.
        logger.info("RAG initialized, reranker enabled=%s", self.reranker is not None)

    # ✅ SPECIALIZED PROMPT LOADER METHOD RESTORED.
    def _load_specialized_prompt(self, domain: str) -> Optional[str]:
        """Loads a single specialized prompt file from disk ON-DEMAND for images."""
        try:
            path = os.path.join(self.psl_path, f"{domain}.md")
            with open(path, "r", encoding="utf-8") as f:
                logger.info(f"✅ On-Demand Load: Reading specialized prompt for image domain: {domain}")
                return f.read()
        except FileNotFoundError:
            logger.info(f"No specialized image prompt file found for domain: {domain}")
            return None
        except Exception as e:
            logger.error(f"❌ Failed to load specialized prompt for {domain}: {e}")
            return None

    async def parallel_searches(self, queries: List[str], k: int = 5) -> List[Any]:
        """Search distinct queries concurrently and fuse their ranked results."""
        unique = list(dict.fromkeys(query.strip() for query in queries if query.strip()))
        tasks = [async_text_search(query=query, k=k) for query in unique]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        rankings = []
        for result in results:
            if isinstance(result, Exception):
                logger.warning("Parallel search failed (%s)", type(result).__name__)
                rankings.append([])
            elif isinstance(result, BaseException):
                raise result
            else:
                rankings.append(result)
        return fuse_search_results(rankings)

    def _calculate_authority_score(self, source_name: str, query: str = "") -> float:
        """
        Calculates authority boost dynamically based on query intent.
        If query asks for 'treatment/protocol', Guidelines get extra boost.
        """
        if not source_name:
            return 0.0
        
        source_lower = str(source_name).lower()
        query_lower = query.lower()
        score = 0.0

        # 1. Base VIP Boost (Gold Standard Textbooks)
        for vip in VIP_SOURCES:
            if vip in source_lower:
                score += 2.0
                break

        # 2. Dynamic Guideline Boost (Context-Aware)
        # If query implies need for standards/protocols, boost Guidelines significantly
        guideline_triggers = ["guideline", "protocol", "treatment", "criteria", "algorithm", "درمان", "پروتکل", "معیار", "استاندارد", "دستورالعمل"]
        
        is_guideline_query = any(t in query_lower for t in guideline_triggers)
        is_guideline_source = any(g in source_lower for g in GUIDELINE_SOURCES)

        if is_guideline_query and is_guideline_source:
             score += 3.0 # 🚀 Extra boost: Guidelines > Textbooks for protocols
             logger.info(f"⚖️ Dynamic Boost: Guideline preferred for '{source_name}' due to query intent.")
        
        return score

    async def _select_diverse_candidates(self, docs: List[Any], similarity_threshold: float = 0.95, max_candidates: int = 8) -> List[Any]:
        """
        Groups documents by semantic similarity and selects a representative from each group.
        This implements the "Semantic Grouping" and "Representative Selection" stages.
        """
        if not docs or len(docs) <= max_candidates:
            return docs

        logger.info(f"🧠 Starting semantic grouping on {len(docs)} initial candidates...")

        # 1. Group documents by their provider
        docs_by_provider = defaultdict(list)
        for doc in docs:
            provider_name = doc.get('provider_source', 'Unknown')
            docs_by_provider[provider_name].append(doc)

        all_representatives = []

        # 2. Process each group independently
        for provider, doc_list in docs_by_provider.items():
            provider_key = "FAISS" if "FAISS" in provider else "ChromaDB" if "ChromaDB" in provider else None
            if not provider_key or provider_key not in self.embedding_models:
                # Keep retrieval order when semantic grouping is unavailable.
                all_representatives.extend(doc_list[:max_candidates])
                continue

            embedding_model = self.embedding_models[provider_key]
            doc_contents = [d.get('content', '') or d.get('page_content', '') for d in doc_list]
            
            try:
                stored = getattr(knowledge_base_orchestrator.provider, "stored_embeddings", None)
                vectors = stored(doc_contents) if provider_key == "FAISS" and stored else None
                if vectors is None:
                    vectors = await asyncio.to_thread(embedding_model.embed_documents, doc_contents)
                doc_embeddings = np.asarray(vectors, dtype=float)
                if (doc_embeddings.ndim != 2 or doc_embeddings.shape[0] != len(doc_list)
                        or not np.isfinite(doc_embeddings).all()):
                    raise ValueError("Invalid embedding batch for candidate grouping")
            except Exception as e:
                logger.error(f"Failed to embed documents for grouping ({provider_key}): {e}")
                all_representatives.extend(doc_list[:max_candidates])
                continue

            # 3. Iterative Grouping and Selection for this provider's docs
            representatives = []
            representative_embeddings = []
            for i, doc in enumerate(doc_list):
                embedding = np.array(doc_embeddings[i])
                if np.linalg.norm(embedding) == 0:
                    representatives.append(doc)
                    continue

                is_similar = False
                for rep_embedding in representative_embeddings:
                    sim = np.dot(embedding, rep_embedding) / (np.linalg.norm(embedding) * np.linalg.norm(rep_embedding))
                    if sim > similarity_threshold:
                        is_similar = True
                        break
                
                if not is_similar:
                    representatives.append(doc)
                    representative_embeddings.append(embedding)

            all_representatives.extend(representatives)

        final_candidates = interleave_providers(all_representatives, max_candidates)
        logger.info(f"   ↳ Selected {len(final_candidates)} diverse candidates for reranking (from {len(all_representatives)} groups).")
        return final_candidates

    def _rerank_documents(self, docs: List[Any], query: str, search_queries: List[str]) -> List[Any]:
        """
        🏆 ADVANCED RERANKING SYSTEM (Cross-Encoder + Authority)
        Applies expensive reranking ONLY to the pre-selected diverse candidates.
        """
        if not docs:
            return []

        if self.reranker is None:
            return docs

        # Prepare inputs for CrossEncoder
        doc_contents = []
        for doc in docs:
            if isinstance(doc, dict):
                doc_contents.append(doc.get('content', '') or doc.get('page_content', ''))
            else:
                doc_contents.append(getattr(doc, 'page_content', ''))
        
        # Create pairs [Query, Document Text]
        pairs = [[query, content] for content in doc_contents]
        
        # Predict scores (Logits) - Higher is better
        ce_scores = self.reranker.predict(pairs, show_progress_bar=False)
        
        scored_docs = []
        for i, doc in enumerate(docs):
            # Extract metadata
            if isinstance(doc, dict):
                metadata = doc
            else:
                metadata = getattr(doc, 'metadata', {})
            
            # 1. Cross-Encoder Score (Semantic Relevance)
            ce_score = float(ce_scores[i])
            
            # 2. Authority Score (Trust)
            source_name = metadata.get('source', '')
            auth_score = self._calculate_authority_score(source_name, query) # ✅ Pass query for context-aware boosting
            
            # 3. Final Score = Semantic + Authority
            final_score = ce_score + auth_score
            
            # Attach score for debugging transparency
            if isinstance(doc, dict):
                doc['rerank_score'] = final_score
                doc['debug_info'] = f"CE:{ce_score:.2f} | Auth:{auth_score:.1f}"
            
            scored_docs.append((final_score, doc))
            
        # Sort by Final Score descending
        scored_docs.sort(key=lambda x: x[0], reverse=True)
        
        # Log the winner for debugging
        if scored_docs:
            top_doc = scored_docs[0][1]
            top_meta = top_doc.get('metadata', {}) if isinstance(top_doc, dict) else getattr(top_doc, 'metadata', {})
            top_source = top_meta.get('source', 'Unknown')
            debug_str = top_doc.get('debug_info', 'N/A') if isinstance(top_doc, dict) else "N/A"
            logger.info(f"🏆 Top Doc after Cross-Encoder: {debug_str} | Source={top_source}")
            
        return [doc for score, doc in scored_docs]

    async def _prepare_llm_payload(
        self, user_id: int, user_query: str, chat_history: List[Dict[str, str]],
        strategy: Dict[str, Any], image_obj: Optional[Image.Image] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Tuple[list, List[Any], Dict[str, Any]]:
        # This private method contains all the logic to prepare the data for the LLM

        # STEP 1: VALIDATE INPUT (Original)
        self.validator.validate_query(user_query)

        # STEP 2: EXTRACT KEYWORDS & DOMAIN (Original)
        # Run fast offline operations concurrently with each other
        keywords_task = asyncio.to_thread(self.keyword_extractor.enrich_query, user_query)
        router = detect_clinical_domain if image_obj or strategy.get("mode") == "image" else text_domain
        domain_task = asyncio.to_thread(router, user_query)
        keywords, domain = await asyncio.gather(keywords_task, domain_task, return_exceptions=True)
        # Handle exceptions from either task
        if isinstance(keywords, Exception):
            logger.warning(f"⚠️ Keyword extraction failed: {keywords}")
            keywords = []
        if isinstance(domain, Exception):
            logger.warning(f"⚠️ Domain detection failed: {domain}")
            domain = ""

        if metadata:
            metadata['detected_domain'] = domain

        # STEP 3: PERFORM RAG SEARCH (The only new part)
        retrieved_docs = []
        img_keywords = ""
        img_findings = ""
        img_morphology = {}
        morphology_features = {}
        atlas_example = None
        img_parasite_stage = ""
        img_count_estimate = ""
        domain_conflict = False
        img_category = "OTHER"

        if strategy.get("use_rag", False):
            mode = strategy.get("mode")
            if mode == "image" and image_obj:
                try:
                    analysis_result = strategy.get("vision_result")
                    if analysis_result is None:
                        analysis_result = await analyze_image_for_rag(
                            image_obj, expected_category=domain.upper() if domain else None
                        )
                    if not isinstance(analysis_result, dict):
                        analysis_result = {}
                except Exception:
                    logger.warning("Vision analysis unavailable", exc_info=True)
                    analysis_result = {}

                # 2. Vision-to-Text RAG (Enhanced with domain-specific findings)
                def as_text(value):
                    if isinstance(value, list):
                        return ", ".join(map(str, value))
                    return str(value or "")

                img_keywords = as_text(analysis_result.get("keywords"))
                img_category = analysis_result.get("category", "OTHER")
                domain, domain_conflict = image_domain(domain, img_category)
                if metadata is not None:
                    metadata["detected_domain"] = domain
                img_findings = as_text(analysis_result.get("findings"))
                if img_category == "HEMATOLOGY" and not domain_conflict:
                    img_morphology = analysis_result.get("morphology", {})
                    morphology_features = atlas_observations(analysis_result.get("atlas_morphology"))
                    if morphology_features.get("specimen") == "peripheral_blood" and HEMATOLOGY_VISUAL_MANIFEST:
                        atlas_example = await asyncio.to_thread(
                            compare_image, image_obj, HEMATOLOGY_VISUAL_MANIFEST,
                            HEMATOLOGY_VISUAL_IMAGES, morphology_features["specimen"],
                        )
                img_parasite_stage = analysis_result.get("parasite_stage", "")
                img_count_estimate = analysis_result.get("count_estimate", "")

                text_rag_docs = []
                search_queries = []

                if domain_conflict:
                    logger.info("Image reference search skipped because the caption and vision category disagree")
                elif img_keywords:
                    # Primary: combined category + keywords
                    search_queries.append(f"{img_category} {img_keywords}")

                    # Split keywords for broader coverage
                    kw_list = [k.strip() for k in img_keywords.replace(",", " ").split() if len(k.strip()) > 2]
                    for kw in kw_list:
                        search_queries.append(f"{img_category} {kw}")

                    # Add findings as additional search terms (e.g. "Döhle bodies", "ring stage")
                    if img_findings:
                        finding_terms = [f.strip() for f in img_findings.replace(",", " ").split() if len(f.strip()) > 3]
                        search_queries.extend([f"{img_category} {ft}" for ft in finding_terms[:3]])

                    # Add parasite stage if present
                    if img_parasite_stage:
                        search_queries.append(f"{img_category} {img_parasite_stage}")

                    # Deduplicate
                    search_queries = list(dict.fromkeys(search_queries))
                    logger.info(f"🔍 Image-derived search queries: {len(search_queries)} queries")

                    # Execute Parallel Search
                    text_rag_docs = await self.parallel_searches(search_queries, k=10)
                else:
                    logger.warning("⚠️ Vision analysis returned no keywords.")

                description = f"{img_keywords} {img_findings}".strip()
                if domain == "hematology" and not domain_conflict:
                    atlas = await asyncio.to_thread(search_atlas, description, HEMATOLOGY_ATLAS)
                else:
                    atlas = []
                candidates = {}
                for doc in atlas + text_rag_docs:
                    key = (doc.get("source"), doc.get("page"), doc.get("visuals"))
                    if not all(key):
                        key = doc.get("content", "")
                    candidates.setdefault(str(key), doc)
                if candidates:
                    retrieved_docs = await asyncio.to_thread(
                        self._rerank_documents, list(candidates.values()),
                        f"{img_category} {description}", search_queries)
                    retrieved_docs = retrieved_docs[:RAG_MAX_DOCS]
                if atlas_example:
                    reference, _ = atlas_example
                    retrieved_docs = retrieved_docs[:max(0, RAG_MAX_DOCS - 1)] + [{
                        "source": reference["source"], "page": reference["page"],
                        "visuals": reference["figure"], "provider_source": "Visual atlas",
                        "content": json.dumps(reference["observations"], ensure_ascii=False),
                    }]

            elif mode in ["text", "document"]:
                # Skip query refinement API for non-RAG intents (saves 2+ seconds)
                intent_name = strategy.get("intent", "")
                refined_query = None
                if intent_name not in ("CASUAL", "IRRELEVANT"):
                    # PARALLEL SEARCH STRATEGY (Cross-Domain Aware)
                    refined_query = await refine_search_query(user_query, chat_history)

                search_queries = []
                # Priority 1: Refined English Query (e.g., "normal range of bilirubin")
                if refined_query and refined_query != "SKIP":
                    # Support multiple queries separated by || (Multi-Query Strategy)
                    for q in refined_query.split("||"):
                        if q.strip():
                            search_queries.append(q.strip())

                # Priority 2: Original Query
                search_queries.append(user_query)

                # Priority 3: Specific Keywords (Filter out generic noise)
                if keywords:
                    if isinstance(keywords, list):
                        # Filter generics like "normal range" to avoid noise
                        safe_keywords = [k for k in keywords if len(k.split()) < 3 and k.lower() not in ["normal range", "رنج نرمال", "reference values", "محدوده طبیعی"]]
                        search_queries.extend(safe_keywords[:2])
                    else:
                        search_queries.append(f"{keywords}")

                # Priority 4: TABLE-PRIORITY SEARCH for reference range / criteria queries
                ref_keywords = ["reference range", "normal range", "رنج نرمال", "محدوده طبیعی",
                               "reference values", "crit", "criteria", "criteria for",
                               "WHO classification", "classification", "grading", "staging"]
                is_ref_query = any(k in user_query.lower() for k in ref_keywords)
                if is_ref_query:
                    # Add table-specific search terms
                    search_queries.append(f"{user_query} reference range table")
                    search_queries.append(f"{user_query} g/dL mg/dL normal")

                # Deduplicate
                search_queries = list(dict.fromkeys(search_queries))

                logger.info(f"⚡ Dispatching PARALLEL searches: {len(search_queries)} queries")
                candidates = await self.parallel_searches(search_queries, k=15)
                if len(candidates) <= 20:
                    golden_candidates = candidates
                else:
                    golden_candidates = await self._select_diverse_candidates(candidates)

                # 4️⃣ Adaptive Reranking (on golden candidates)
                if golden_candidates:
                    # ✅ FIX: Use the English refined query for the Cross-Encoder so it matches the English textbooks!
                    rerank_q = search_queries[0] if search_queries else user_query
                    reranked_docs = await asyncio.to_thread(self._rerank_documents, golden_candidates, rerank_q, search_queries)
                    # 📉 TOKEN OPTIMIZATION: Keep only top K docs after reranking
                    # This prevents sending too much context (e.g. 10 docs) to the LLM
                    retrieved_docs = reranked_docs[:RAG_MAX_DOCS]
                else:
                    retrieved_docs = []

        # STEP 4: BUILD PROMPT - Intent-Aware & Mode-Specific
        llm_chat_history = []
        intent = strategy.get("intent", "EDUCATIONAL") # Default to educational if not passed
        # Normalize unexpected/unknown intents to a safe default so prompt selection
        # always hits a valid branch (prevents malformed returns downstream).
        if intent not in ("DIAGNOSTIC", "EDUCATIONAL", "CASUAL"):
            logger.warning(f"Unknown intent '{intent}' received; defaulting to EDUCATIONAL.")
            intent = "EDUCATIONAL"
        mode = strategy.get("mode", "text")
        
        logger.info(f"🔍 Intent: {intent} | Mode: {mode}")
        
        # ✅ INJECT TIME CONTEXT (Fixes "Wrong Time" Hallucination)
        if metadata and "time_meta" in metadata:
            time_hint = get_time_prompt_hint(metadata["time_meta"])
            llm_chat_history.append({"role": "system", "content": f"CURRENT TIME & CONTEXT: {time_hint}"})

        # ✅ INJECT USER MEMORY (Cross-conversation topic memory)
        try:
            from user_memory import get_user_memory
            user_memory = get_user_memory()
            memory_context = user_memory.get_context(user_id, max_topics=MEMORY_MAX_TOPICS)
            if memory_context:
                llm_chat_history.append({"role": "system", "content": memory_context})
                logger.info(f"🧠 User memory injected for user {user_id}")
        except Exception as e:
            logger.warning(f"⚠️ User memory injection skipped: {e}")

        # ✅ STEP 4.5: EADL INJECTION (Experience-Aware Diagnostic Layer)
        # "Science is Static, Experience is Dynamic"
        eadl_meta = {} # ✅ FIX: Initialize to prevent NameError
        # ✅ حلقه‌ی یادگیری: domain/keywords واقعی را برای ثبت درستِ کیس برگردان (مستقل از intent).
        #    قبلاً handlers مقدار غلط "DIAGNOSTIC"/[] ذخیره می‌کرد و آمار هرگز match نمی‌شد.
        eadl_meta["domain"] = domain
        if mode == "image":
            eadl_meta["domain_conflict"] = domain_conflict
            if EADL_ENABLED and EADL_IMAGE_SHADOW and image_obj and domain == "hematology" and not domain_conflict:
                try:
                    eadl_meta["image_memory_shadow"] = await self.eadl.image_guide_candidates(img_morphology)
                except (OSError, ValueError, TypeError) as exc:
                    logger.warning("Image guide matching unavailable (%s)", type(exc).__name__)
            if VISUAL_INDEX_PATH and image_obj and domain == "hematology" and not domain_conflict:
                from visual_index import shadow
                eadl_meta["visual_shadow"] = await asyncio.to_thread(
                    shadow, image_obj, VISUAL_INDEX_PATH)
        eadl_meta["keywords"] = keywords if isinstance(keywords, list) else [keywords]

        # 🧠 STEP 4.5a: SEMANTIC CORRECTION INJECTION (مستقل از intent)
        #    مرتبط‌ترین اصلاحیه‌های متخصص برای این سوال را معنایی بازیابی و تزریق کن.
        #    توکن ثابت می‌ماند چون فقط top-K بالای آستانه می‌آید، نه همه‌ی اصلاحیه‌ها.
        try:
            from config import EADL_TOP_K, EADL_SIM_THRESHOLD
            if mode == "text" and intent == "DIAGNOSTIC" and EADL_ENABLED and getattr(self, "eadl_store", None) and self.eadl_store.enabled:
                corrections = await self.eadl_store.retrieve(
                    user_query, k=EADL_TOP_K, threshold=EADL_SIM_THRESHOLD
                )
                injection = self.eadl_store.build_injection_text([c for c in corrections if c["domain"] == domain])
                if injection:
                    logger.info(f"🧠 EADL Correction injection: {len(corrections)} اصلاحیه‌ی مرتبط")
                    llm_chat_history.append({"role": "system", "content": injection})
        except Exception as e:
            logger.warning(f"⚠️ EADL correction retrieval skipped: {e}")

        if intent == "DIAGNOSTIC":
            # Use self.eadl instead of passed case_store
            eadl_stats = await self.eadl.get_stats(domain, keywords if isinstance(keywords, list) else [keywords])
            eadl_meta.update(eadl_stats)
            if eadl_stats["status"] == "CAUTION":
                llm_chat_history.append({"role": "system", "content":
                    "Prior reviews in this domain flagged errors. Double-check evidence independently."})

        # ✅ STEP 4.6: CONSTRUCT RAG CONTEXT & CITATION INSTRUCTIONS
        context_str_parts = []
        
        if retrieved_docs:
            # Instruct the LLM based on user's preference
            if strategy.get("show_references", True):
                # 🎯 دستورِ فرمتِ رفرنس از منبع واحد (book_aliases.json) می‌آید — نه هاردکد.
                context_str_parts.append(self.citation_manager.get_citation_instruction(lang='fa'))
                context_str_parts.append(
                    "5. **FALLBACK:** If the answer is NOT in the references, you MAY use your internal medical knowledge, "
                    "BUT you MUST explicitly state: '⚠️ (این بخش بر اساس دانش عمومی پزشکی است و در منابع جستجو شده یافت نشد)'."
                )
            else:
                context_str_parts.append(
                    "You MUST NOT mention any books, sources, or references in your answer."
                )

            if mode == "image":
                context_str_parts.append(COMPARE)
            context_str_parts.append("\n--- RETRIEVED REFERENCES (RAG CORE) ---")
            for i, doc in enumerate(retrieved_docs):
                # Handle dict vs object & Flattened Metadata
                if isinstance(doc, dict):
                    content = doc.get('content') or doc.get('page_content', 'No content available.')
                    # If flattened (from async_rag_search), doc IS the metadata container
                    metadata = doc.get('metadata', doc)
                else:
                    content = getattr(doc, 'page_content', 'No content available.')
                    metadata = getattr(doc, 'metadata', {})
                    
                source_key = str(metadata.get("source", "Unknown")).lower()
                page = metadata.get("page")
                # شماره‌ی جدول/شکلِ این چانک (اگر داشته باشد) — منبع ساختاریافته برای ارجاع به جدول
                visual = metadata.get("visuals")

                # Use alias from citation manager
                source_display = self.citation_manager.get_display_name(source_key)

                context_str_parts.append(f"\n--- Ref [{i+1}] ---")
                context_str_parts.append(f"Source: {source_display}")
                if page:
                    context_str_parts.append(f"Page: {page}")
                if visual and str(visual).strip().lower() not in ("none", "", "null"):
                    context_str_parts.append(f"Visual: {visual}")
                context_str_parts.append(f"Content: {content}")
            context_str_parts.append("\n--- END OF REFERENCES ---")

            # Entity-enhanced context: search entity index for related entities
            try:
                entity_context_parts = []
                # Search for entities mentioned in the query
                query_entities = self.entity_extractor.search_entities(user_query, top_k=ENTITY_TOP_K)
                for ent in query_entities:
                    ctx = self.entity_extractor.get_entity_context(ent["name"])
                    if ctx:
                        entity_context_parts.append(ctx)
                # Search for related entities of found entities
                for ent in query_entities[:ENTITY_RELATED_PER_ENTITY]:
                    related = self.entity_extractor.get_related_entities(ent["name"])
                    for rel in related[:ENTITY_MAX_RELATIONSHIPS]:
                        entity_context_parts.append(
                            f"Relationship: {rel['source']} → [{rel['type']}] → {rel['target']}"
                        )
                if entity_context_parts:
                    entity_text = "\n".join(entity_context_parts)
                    context_str_parts.append(f"\n--- ENTITY CONTEXT ---\n{entity_text}\n--- END ENTITY CONTEXT ---")
            except Exception as e:
                logger.warning(f"Entity context injection skipped: {e}")
        else:
            # Fallback Mode
            # ✅ FIX: Do not add warning for CASUAL or CONCEPTUAL intents
            conceptual_keywords = ["best", "بهترین", "opinion", "بنظرت", "compare", "مقایسه", "which is better", "کدومه"]
            is_conceptual = any(kw in user_query.lower() for kw in conceptual_keywords)

            if intent != "CASUAL" and not is_conceptual and not domain_conflict:
                logger.warning("⚠️ No RAG documents retrieved. Forcing fallback mode.")
                context_str_parts.append(
                    "**NOTICE:** No internal library references were found for this specific query.\n"
                    "**INSTRUCTION:** Answer using your general medical knowledge.\n"
                    "**MANDATORY:** You MUST explicitly state at the start: '⚠️ (این بخش بر اساس دانش عمومی پزشکی است و در منابع جستجو شده یافت نشد)'."
                )
            elif is_conceptual:
                 logger.info("ℹ️ Conceptual query detected. RAG fallback will be seamless (no warning).")
            

        # Only add the context if there's something to add
        if context_str_parts:
            final_context_str = "\n".join(context_str_parts)
            # Prepend this to the chat history so it's a high-priority system message
            llm_chat_history.insert(0, {"role": "system", "content": final_context_str})

        # --- DYNAMIC PROMPT SELECTION STRATEGY (delegated to prompt_builder) ---
        psl_sources = []
        prompt_messages = build_system_prompt(
            intent=intent,
            prompt_cache=self.prompt_cache,
            career_context=strategy.get('career_context', ''),
            mode=mode,
            domain=domain,
            load_specialized_prompt=self._load_specialized_prompt,
            psl_sources=psl_sources,
            domain_conflict=domain_conflict
        )
        eadl_meta["psl_revision"] = psl_revision(psl_sources)
        llm_chat_history.extend(prompt_messages)

        llm_chat_history.extend(chat_history)

        # Append the current user query to the structured history
        llm_chat_history.append({"role": "user", "content": user_query})

        # For text mode, the payload is the structured list of messages.
        if image_obj:
            # Inject vision analysis findings into the prompt for the LLM
            if not domain_conflict and (img_keywords or img_findings):
                vision_context_parts = [f"VISION ANALYSIS RESULT (category: {img_category}):"]
                if img_keywords:
                    vision_context_parts.append(f"Keywords: {img_keywords}")
                if img_findings:
                    vision_context_parts.append(f"Findings: {img_findings}")
                if img_parasite_stage:
                    vision_context_parts.append(f"Parasite stage: {img_parasite_stage}")
                if img_count_estimate:
                    vision_context_parts.append(f"Cell count estimate: {img_count_estimate}")
                vision_context = "\n".join(vision_context_parts)
                llm_chat_history.insert(1, {"role": "system", "content": vision_context})

            if morphology_features:
                llm_chat_history.append({"role": "system", "content":
                    "Preliminary morphology observations, to recheck against the original image: "
                    + json.dumps(morphology_features, ensure_ascii=False)})
            if atlas_example:
                reference, reference_image = atlas_example
                llm_chat_history.append({"role": "system", "content":
                    comparison_text(reference, strategy.get("show_references", True))})
                eadl_meta["atlas_reference_id"] = reference["id"]

            # For image mode, flatten the text parts for multimodal input
            text_parts = [msg['content'] for msg in llm_chat_history if isinstance(msg, dict)]
            full_text_prompt = "\n\n".join(text_parts)
            api_payload = [full_text_prompt, image_obj]
            if atlas_example:
                api_payload.append(reference_image)
        else:
            # For text-only, pass the structured history
            api_payload = llm_chat_history
        
        return api_payload, retrieved_docs, eadl_meta

    async def process_query(
        self, user_id: int, user_query: str, chat_history: List[Dict[str, str]],
        strategy: Dict[str, Any], image_obj: Optional[Image.Image] = None,
        metadata: Optional[Dict[str, Any]] = None,
        case_store: Optional[Any] = None  # Deprecated
    ) -> Tuple[str, str, Dict[str, Any]]:
        try:
            api_payload, retrieved_docs, eadl_meta = await self._prepare_llm_payload(
                user_id, user_query, chat_history, strategy, image_obj, metadata
            )

            llm_response_text = await generate_response(
                user_id=user_id,
                api_payload=api_payload,
                admin_id=0,
                model=ROUTER["text_gen"]
            )

            final_answer = self.citation_manager.format_answer_with_citations(
                retrieved_docs=retrieved_docs, llm_response=llm_response_text,
                show_references=strategy.get("show_references", True)
            )
            if eadl_meta.get("visual_shadow") and final_answer:
                from visual_index import review_flag
                eadl_meta["visual_review"] = review_flag(final_answer, eadl_meta["visual_shadow"])
            sources_text = ""

            # ✅ FIX BUG-001: Cache is managed centrally in app.py to prevent per-user isolation issues.
            # Do NOT cache here to avoid duplicate caching and shared-response security vulnerability.

            return final_answer, sources_text, eadl_meta
        except InvalidInputError as e:
            logger.warning(f"Invalid input detected: {e}")
            return str(e), "", {}
        except Exception as e:
            logger.critical(f"CRITICAL ERROR in RAG pipeline: {e}", exc_info=True)
            return ("متاسفانه یک خطای داخلی بسیار جدی در سیستم رخ داده است.", "", {})

    async def process_query_stream(
        self, user_id: int, user_query: str, chat_history: List[Dict[str, str]],
        strategy: Dict[str, Any], image_obj: Optional[Image.Image] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Tuple[AsyncGenerator[str, None], List[Any], Dict[str, Any]]:
        """
        Streaming version of process_query. Returns a generator and metadata.
        """
        try:
            api_payload, retrieved_docs, eadl_meta = await self._prepare_llm_payload(
                user_id, user_query, chat_history, strategy, image_obj, metadata
            )

            llm_stream = generate_response_stream(
                user_id=user_id,
                api_payload=api_payload,
                admin_id=0,
                model=ROUTER["text_gen"]
            )

            return llm_stream, retrieved_docs, eadl_meta
        except Exception as e:
            logger.critical(f"CRITICAL ERROR in streaming RAG pipeline: {e}", exc_info=True)
            async def _error_stream():
                yield "متاسفانه خطایی در پردازش درخواست رخ داد."
            return _error_stream(), [], {}
