# OLIGOBOT V10 — Product Roadmap & Technical Strategy

[چک‌لیست اجرایی ۱۵ مرحله‌ای و وضعیت نسخهٔ ۱۰٫۵](docs/OLIGOBOT-CHECKLIST.fa.md)

**Last Updated:** 2026-12-08  
**Current Version:** V10 Beta  
**Target:** Production-ready SaaS for Clinical Laboratory Sciences

---

## 🎯 Vision
**بیشترین دقت تشخیصی + بهترین تجربه کاربری + مدل درآمدی مقیاس‌پذیر** برای متخصصین علوم آزمایشگاهی، باتولوژی، و باله‌نیز.

---

## 📋 Phase Overview

| Phase | Focus | Timeline | Priority | Status |
|-------|-------|----------|----------|--------|
| **0** | Infrastructure Hardening | 1-2 weeks | 🔴 Critical | 🔄 In Progress |
| **1** | **Telegram WebApp PWA** | 2-3 weeks | 🔴 Critical | 🟢 **THIS SESSION** |
| **2** | Payment Gateway (ZarinPal/IDPay) | 1-2 weeks | 🔴 Critical | 📋 Planned |
| **3** | Admin Dashboard (React + Recharts) | 2-3 weeks | 🟠 High | 📋 Planned |
| **4** | Public API (B2B Integration) | 1-2 weeks | 🟠 High | 📋 Planned |
| **5** | Multi-Tenancy Infrastructure | 3-4 weeks | 🟡 Medium | 📋 Planned |
| **6** | Killer Features (Diff Dx, QC, Calculator) | 4-6 weeks | 🟡 Medium | 📋 Planned |
| **7** | White-label / Enterprise | 6-8 weeks | 🟢 Low | 📋 Planned |

---

## 🏗️ Phase 0: Infrastructure Hardening (Foundation)

### 0.1 Database Migration: JSON → PostgreSQL
```sql
-- Core tables needed
CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    telegram_id BIGINT UNIQUE NOT NULL,
    username VARCHAR(255),
    first_name VARCHAR(255),
    display_name VARCHAR(255),
    career VARCHAR(100),           -- MLS, Pathologist, Student, etc.
    tier VARCHAR(20) DEFAULT 'free',
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE subscriptions (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id),
    tier VARCHAR(20) NOT NULL,
    started_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    is_active BOOLEAN DEFAULT true,
    payment_id VARCHAR(255),
    admin_notes TEXT
);

CREATE TABLE usage_logs (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id),
    query_text TEXT,
    intent VARCHAR(50),
    mode VARCHAR(20),              -- text, image, document
    tokens_used INT,
    latency_ms INT,
    cache_hit BOOLEAN,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE eadl_cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id BIGINT REFERENCES users(id),
    domain VARCHAR(50),
    query_text TEXT,
    bot_response TEXT,
    keywords JSONB,
    status VARCHAR(20) DEFAULT 'pending',  -- pending, approved, rejected
    confidence_score FLOAT,
    expert_id BIGINT REFERENCES users(id),
    expert_verdict VARCHAR(20),      -- APPROVE, REJECT, CORRECT
    expert_comment TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);

CREATE TABLE payments (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id),
    amount BIGINT,                   -- Toman
    tier VARCHAR(20),
    gateway VARCHAR(50),             -- zarinpal, idpay, nextpay
    authority VARCHAR(255),
    status VARCHAR(20) DEFAULT 'pending',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    verified_at TIMESTAMPTZ
);

-- Indexes for performance
CREATE INDEX idx_usage_user_date ON usage_logs(user_id, created_at);
CREATE INDEX idx_eadl_status ON eadl_cases(status);
CREATE INDEX idx_subscriptions_user_active ON subscriptions(user_id, is_active);
```

### 0.2 Redis Structure Standardization
```python
# redis_schema.py
REDIS_KEYS = {
    # Session & State
    "user:history:{uid}": "List[Dict]",           # Chat history (max 50)
    "user:state:{uid}": "Dict",                   # Current FSM state
    "user:lock:{uid}": "Lock",                    # Processing semaphore
    
    # Cache
    "rag:cache:{hash}": "Dict",                   # RAG response cache (TTL 1h)
    "embedding:cache:{hash}": "List[float]",      # Embedding cache (TTL 24h)
    
    # Rate Limiting
    "ratelimit:user:{uid}": "Counter",            # Sliding window
    "ratelimit:ip:{ip}": "Counter",
    
    # Queues
    "queue:rag:high": "Stream",                   # High priority RAG tasks
    "queue:rag:normal": "Stream",                 # Normal RAG tasks
    "queue:vision": "Stream",                     # Vision analysis tasks
    "queue:notifications": "Stream",              # Outbound notifications
    
    # Real-time
    "ws:user:{uid}": "PubSub",                    # WebSocket channels
    "presence:user:{uid}": "String",              # Online/offline status
    
    # Analytics (aggregated)
    "stats:daily:queries": "Counter",
    "stats:daily:users": "HyperLogLog",
    "stats:daily:errors": "Counter",
}
```

### 0.3 Observability Stack
```yaml
# docker-compose.observability.yml
services:
  prometheus:
    image: prom/prometheus:v2.48
    volumes: [./prometheus.yml:/etc/prometheus/prometheus.yml]
    ports: ["9090:9090"]
  
  grafana:
    image: grafana/grafana:10.2
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_PASS}
    volumes: [grafana_data:/var/lib/grafana]
    ports: ["3000:3000"]
  
  jaeger:
    image: jaegertracing/all-in-one:1.50
    ports: ["16686:16686", "6831:6831/udp"]
  
  loki:
    image: grafana/loki:2.9
    volumes: [./loki-config.yml:/etc/loki/local-config.yaml]
    ports: ["3100:3100"]
  
  promtail:
    image: grafana/promtail:2.9
    volumes: [./logs:/var/log, ./promtail-config.yml:/etc/promtail/config.yml]
```

**Key Metrics to Track:**
- `rag_latency_seconds` (histogram: p50, p95, p99)
- `rag_tokens_used` (histogram)
- `cache_hit_rate` (gauge)
- `active_users` (gauge)
- `subscription_conversion_rate` (gauge)
- `eadl_consensus_rate` (gauge)
- `error_rate_by_type` (counter)

### 0.4 CI/CD Pipeline
```yaml
# .github/workflows/ci-cd.yml
name: CI/CD
on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16-alpine
        env: {POSTGRES_DB: test, POSTGRES_USER: test, POSTGRES_PASSWORD: test}
        ports: [5432:5432]
      redis:
        image: redis:7-alpine
        ports: [6379:6379]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.11'}
      - run: pip install -r requirements.txt -r requirements-test.txt
      - run: pytest tests/ -v --cov=. --cov-report=xml
      - uses: codecov/codecov-action@v3

  build:
    needs: test
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - uses: actions/checkout@v4
      - uses: docker/build-push-action@v5
        with:
          context: .
          push: true
          tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
          cache-from: type=gha
          cache-to: type=gha,mode=max

  deploy-staging:
    needs: build
    runs-on: ubuntu-latest
    environment: staging
    steps:
      - run: echo "Deploy to staging via SSH/ArgoCD"
      
  deploy-production:
    needs: deploy-staging
    runs-on: ubuntu-latest
    environment: production
    steps:
      - run: echo "Manual approval required"
      - run: echo "Deploy to production via ArgoCD"
```

---

## 📱 Phase 1: Telegram WebApp PWA (THIS SESSION)

### 1.1 Architecture
```
┌─────────────────────────────────────────────────────────────┐
│                    Telegram WebApp (PWA)                     │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │  Sidebar    │  │   Chat      │  │  Input Area         │  │
│  │  - Topics   │  │   - Messages│  │  - Text input       │  │
│  │  - History  │  │   - Refs    │  │  - 📷 Camera        │  │
│  │  - Subs     │  │   - Streaming│ │  - 📄 File upload   │  │
│  │  - Settings │  │   - EADL    │  │  - Voice (future)   │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                          │
                    HTTPS + WebApp API
                          │
                    ┌─────┴─────┐
                    ▼           ▼
            ┌───────────┐ ┌───────────┐
            │  FastAPI  │ │  Telegram │
            │  Backend  │ │  Bot API  │
            └───────────┘ └───────────┘
```

### 1.2 Tech Stack
- **Frontend:** Vanilla JS / Alpine.js / Vue 3 (no build step for simplicity)
- **Styling:** Tailwind CSS (CDN) + CSS Variables for theming
- **PWA:** Service Worker (Workbox) + Web App Manifest
- **Real-time:** Server-Sent Events (SSE) for streaming
- **Auth:** Telegram WebApp initData validation (HMAC-SHA256)

### 1.3 Features Checklist
- [ ] **Chat Interface** — Streaming responses, markdown rendering, copy button
- [ ] **Image Upload** — Camera capture, gallery, drag-drop, preview
- [ ] **File Upload** — PDF, DOCX, TXT with progress
- [ ] **Sidebar** — Topics, History, Subscription, Settings, Career
- [ ] **References Panel** — Expandable citations with page/visual info
- [ ] **EADL Panel** — Expert feedback UI (for authorized users)
- [ ] **PWA** — Install prompt, offline queue, background sync
- [ ] **Theming** — Light/Dark/System, custom brand colors per tenant
- [ ] **i18n** — Persian/English RTL support
- [ ] **Accessibility** — WCAG 2.1 AA, keyboard nav, screen readers

---

## 💳 Phase 2: Payment Gateway

### 2.1 Supported Gateways (Iran)
| Gateway | API Type | Settlement | Fees | Status |
|---------|----------|------------|------|--------|
| **ZarinPal** | REST + SOAP | T+1 | 1.5% + 1000 T | ✅ Priority 1 |
| **IDPay** | REST | T+1 | 2.5% + 1000 T | 📋 Planned |
| **NextPay** | REST | Instant | 2% + 500 T | 📋 Planned |
| **Zibal** | REST | T+1 | 1.5% | 📋 Planned |

### 2.2 Payment Flow
```mermaid
sequenceDiagram
    participant User
    participant WebApp
    participant Backend
    participant Gateway
    participant Telegram
    
    User->>WebApp: Click "Upgrade to PRO"
    WebApp->>Backend: POST /api/payment/create {tier: "pro"}
    Backend->>Gateway: Create payment request
    Gateway-->>Backend: {authority, payment_url}
    Backend-->>WebApp: {payment_url}
    WebApp->>User: Redirect to payment_url
    User->>Gateway: Complete payment
    Gateway->>Backend: Webhook / Callback {authority, status}
    Backend->>Backend: Verify + Activate subscription
    Backend->>Telegram: Send notification "Subscription activated!"
    Backend->>WebApp: SSE event "subscription_updated"
    WebApp->>User: Update UI
```

### 2.3 Database Schema Addition
```sql
CREATE TABLE payment_transactions (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id),
    gateway VARCHAR(50) NOT NULL,
    authority VARCHAR(255) UNIQUE NOT NULL,
    amount BIGINT NOT NULL,           -- Toman
    tier VARCHAR(20) NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    callback_url TEXT,
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    verified_at TIMESTAMPTZ
);
```

---

## 📊 Phase 3: Admin Dashboard (React + Recharts)

### 3.1 Tech Stack
- **Framework:** React 18 + Vite + TypeScript
- **UI:** shadcn/ui + Tailwind CSS
- **Charts:** Recharts / Tremor
- **State:** TanStack Query + Zustand
- **Real-time:** WebSocket / SSE
- **Auth:** JWT + Telegram WebApp initData

### 3.2 Pages & Components
```
src/
├── pages/
│   ├── Dashboard.tsx           # Overview metrics
│   ├── Users.tsx               # User management table
│   ├── Subscriptions.tsx       # Tier distribution, revenue
│   ├── Analytics.tsx           # Query volume, latency, errors
│   ├── EADL.tsx                # Expert panel management
│   ├── Payments.tsx            # Transaction history, reconciliation
│   ├── Tenants.tsx             # Multi-tenant management (future)
│   └── Settings.tsx            # System config, prompts, models
├── components/
│   ├── charts/                 # Recharts wrappers
│   ├── tables/                 # DataTable with sort/filter/export
│   ├── forms/                  # React Hook Form + Zod
│   └── layout/                 # Sidebar, Header, Breadcrumbs
└── hooks/
    ├── useWebSocket.ts
    ├── useAuth.ts
    └── useApi.ts
```

### 3.3 Key Metrics Dashboard
- **Real-time:** Active users, queries/min, avg latency, error rate
- **Business:** MRR, ARR, churn, LTV, CAC, conversion funnel
- **Technical:** Cache hit rate, token usage/cost, model distribution
- **Quality:** EADL consensus rate, user satisfaction (feedback)

---

## 🌐 Phase 4: Public API (B2B Integration)

### 4.1 API Specification (OpenAPI 3.1)
```yaml
openapi: 3.1.0
info:
  title: OLIGOBOT Medical RAG API
  version: 1.0.0
  description: AI-powered clinical laboratory knowledge engine

servers:
  - url: https://api.oligobot.ir/v1
    description: Production
  - url: https://staging-api.oligobot.ir/v1
    description: Staging

security:
  - ApiKeyAuth: []

paths:
  /query:
    post:
      summary: Process medical query with RAG
      security: [{ApiKeyAuth: []}]
      requestBody:
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/QueryRequest'
      responses:
        '200':
          description: Successful response
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/QueryResponse'
        '429':
          description: Rate limited
        '402':
          description: Quota exceeded

  /analyze-image:
    post:
      summary: Analyze medical microscope image
      security: [{ApiKeyAuth: []}]
      requestBody:
        content:
          multipart/form-data:
            schema:
              $ref: '#/components/schemas/ImageAnalysisRequest'
      responses:
        '200':
          description: Analysis result
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ImageAnalysisResponse'

  /webhooks:
    post:
      summary: Register webhook for async results
      security: [{ApiKeyAuth: []}]
      requestBody:
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/WebhookRegistration'

components:
  securitySchemes:
    ApiKeyAuth:
      type: apiKey
      in: header
      name: X-API-Key
  
  schemas:
    QueryRequest:
      type: object
      required: [query]
      properties:
        query:
          type: string
          maxLength: 4000
        context:
          type: array
          items:
            type: object
            properties:
              role: {type: string, enum: [user, assistant]}
              content: {type: string}
        options:
          type: object
          properties:
            show_references: {type: boolean, default: true}
            career_context: {type: string}
            language: {type: string, enum: [fa, en], default: fa}
            stream: {type: boolean, default: false}
    
    QueryResponse:
      type: object
      properties:
        answer: {type: string}
        references:
          type: array
          items:
            type: object
            properties:
              source: {type: string}
              page: {type: integer}
              visual: {type: string}
              snippet: {type: string}
        eadl_meta:
          type: object
          properties:
            confidence_score: {type: number}
            status: {type: string, enum: [TRUSTED, CAUTION, NEUTRAL]}
            total_cases: {type: integer}
        usage:
          type: object
          properties:
            tokens: {type: integer}
            latency_ms: {type: integer}
            cache_hit: {type: boolean}
    
    ImageAnalysisRequest:
      type: object
      required: [image]
      properties:
        image:
          type: string
          format: binary
        expected_category:
          type: string
          enum: [HEMATOLOGY, URINALYSIS, PARASITOLOGY, PATHOLOGY, OTHER]
        options:
          $ref: '#/components/schemas/QueryRequest/properties/options'
    
    ImageAnalysisResponse:
      type: object
      properties:
        category: {type: string}
        keywords: {type: string}
        findings: {type: string}
        parasite_stage: {type: string}
        count_estimate: {type: string}
        references:
          $ref: '#/components/schemas/QueryResponse/properties/references'
```

### 4.2 Rate Limiting & Quotas
| Tier | Requests/day | Concurrent | Burst | Price |
|------|-------------|------------|-------|-------|
| Free | 100 | 2 | 5 | 0 |
| Basic | 1,000 | 5 | 10 | 500K/mo |
| Pro | 10,000 | 10 | 20 | 2M/mo |
| Enterprise | Custom | Custom | Custom | Negotiated |

---

## 🏢 Phase 5: Multi-Tenancy Infrastructure

### 5.1 Tenant Isolation Model
```
Shared Infrastructure          │  Per-Tenant Isolation
──────────────────────────────┼──────────────────────────────
PostgreSQL (shared)           │  Row-level security (RLS)
Redis (shared, namespaced)    │  Key prefix: "tenant:{id}:*"
FAISS Index (shared)          │  Partition by tenant_id
ChromaDB (shared)             │  Collection per tenant
Object Storage (S3/MinIO)     │  Bucket prefix: "tenant/{id}/"
Model Endpoints (shared)      │  API key per tenant
```

### 5.2 Tenant Configuration
```python
# tenant_config.py
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class TenantConfig:
    id: str
    name: str
    subdomain: str                    # tenant.oligobot.ir
    custom_domain: Optional[str]      # lab.example.com
    
    # Branding
    logo_url: str
    primary_color: str                # Hex
    secondary_color: str
    favicon_url: str
    
    # Features
    enabled_domains: List[str]        # ["HEMATOLOGY", "PATHOLOGY", ...]
    custom_kb_path: Optional[str]     # S3 path to custom knowledge base
    custom_prompts: dict              # Override system prompts
    
    # Limits
    max_users: int
    max_queries_per_day: int
    api_rate_limit: int
    
    # Integrations
    lis_webhook_url: Optional[str]    # LIS integration
    lis_api_key: Optional[str]
    sso_config: Optional[dict]        # SAML/OIDC
    
    # Compliance
    data_residency: str               # "iran", "eu", "us"
    audit_log_retention_days: int
    hipaa_compliant: bool
```

### 5.3 Tenant Provisioning Flow
```mermaid
flowchart TD
    A[Admin creates tenant] --> B[Provision DB schema/RLS]
    B --> C[Create Redis namespace]
    C --> D[Build/customize FAISS index]
    D --> E[Deploy custom prompts]
    E --> F[Configure subdomain + SSL]
    F --> G[Create admin user]
    G --> H[Send onboarding email]
    H --> I[Tenant ready]
```

---

## 🧠 Phase 6: Killer Features (Algorithmic Upgrades)

### 6.1 Differential Diagnosis Generator
```python
# diff_dx_generator.py
class DifferentialDiagnosisGenerator:
    """
    Input: Clinical findings (lab values, morphology, history)
    Output: Ranked differential diagnoses with probabilities
    """
    
    async def generate(
        self,
        findings: List[Finding],
        patient_context: PatientContext,
        domain: str
    ) -> List[DifferentialDiagnosis]:
        """
        1. Entity extraction from findings
        2. Query entity graph for related diseases
        3. RAG retrieval for each candidate disease
        4. LLM scoring with evidence citation
        5. Bayesian updating with patient context (age, sex, history)
        6. Return ranked list with confidence intervals
        """
        pass

@dataclass
class DifferentialDiagnosis:
    disease: str
    icd10_code: str
    probability: float                    # 0-1
    confidence_interval: Tuple[float, float]
    supporting_evidence: List[Evidence]
    opposing_evidence: List[Evidence]
    recommended_tests: List[TestRecommendation]
    urgency: Literal["routine", "urgent", "stat"]
```

### 6.2 Reference Range Calculator
```python
# range_calculator.py
class ReferenceRangeCalculator:
    """
    Dynamic reference ranges based on:
    - Age (neonatal, pediatric, adult, geriatric)
    - Sex (male, female, pregnancy trimesters)
    - Altitude, ethnicity, method/instrument
    - Source: CLSI, WHO, IFCC, manufacturer inserts
    """
    
    async def get_range(
        self,
        analyte: str,
        patient: PatientContext,
        method: Optional[str] = None,
        instrument: Optional[str] = None
    ) -> ReferenceRange:
        """
        1. Query knowledge base for all applicable ranges
        2. Filter by patient demographics
        3. Apply method/instrument corrections
        4. Return primary range + alternatives with citations
        """
        pass

@dataclass
class ReferenceRange:
    analyte: str
    unit: str
    lower: float
    upper: float
    source: str
    page: int
    conditions: List[str]                 # ["adult", "male", "serum", "enzymatic"]
    alternatives: List[AlternativeRange]
    interpretation_guide: str             # "Elevated suggests..."
```

### 6.3 Quality Control Tracker (ISO 15189)
```python
# qc_tracker.py
class QCTracker:
    """
    Levey-Jennings charts, Westgard rules, Sigma metrics
    Integration with LIS via HL7/FHIR
    """
    
    async def log_qc_result(
        self,
        analyte: str,
        level: str,                       # "Level 1", "Level 2", "Level 3"
        value: float,
        instrument_id: str,
        lot_number: str,
        timestamp: datetime
    ) -> QCResult:
        pass
    
    async def evaluate_rules(
        self,
        analyte: str,
        level: str,
        recent_values: List[float]
    ) -> List[WestgardViolation]:
        """
        1:2s, 1:3s, 2:2s, R:4s, 4:1s, 10:x
        """
        pass
    
    async def calculate_sigma(
        self,
        analyte: str,
        te_allowed: float,                # Total allowable error
        bias: float,
        cv: float
    ) -> SigmaMetrics:
        """
        Sigma = (TEa - |Bias|) / CV
        """
        pass
```

### 6.4 Slide Comparison Engine
```python
# slide_comparison.py
class SlideComparisonEngine:
    """
    Side-by-side morphological comparison
    - Cell population analysis
    - Feature matching (nucleus, cytoplasm, granules)
    - Quantitative differences (counts, ratios)
    - Diagnostic implication
    """
    
    async def compare(
        self,
        image_a: Image,
        image_b: Image,
        context: str = ""                 # "Pre/post treatment", "Different stains"
    ) -> ComparisonReport:
        pass
```

---

## 🎯 Phase 7: White-label / Enterprise

### 7.1 White-label Package
- Custom domain + SSL
- Branded WebApp (logo, colors, favicon)
- Branded Telegram Bot (custom username, profile)
- Custom knowledge base ingestion
- Dedicated model endpoints
- SLA: 99.9% uptime, <200ms p95 latency
- On-premise deployment option (air-gapped)
- Source code escrow

### 7.2 Enterprise Features
- SSO (SAML 2.0 / OIDC)
- Audit logging (immutable, tamper-evident)
- Data residency controls
- Custom model fine-tuning
- Dedicated support engineer
- Professional services (KB curation, prompt engineering)

---

## 🔬 Algorithmic Improvements for Diagnostic Accuracy

### Current State Analysis
| Component | Current | Target | Gap |
|-----------|---------|--------|-----|
| **Intent Classification** | Rule-based + LLM | Fine-tuned BERT + LLM ensemble | 🟡 Medium |
| **Entity Extraction** | Pattern matching | BioBERT + UMLS linking | 🟡 Medium |
| **RAG Retrieval** | Hybrid (FAISS+BM25) + CrossEncoder | + ColBERT + Query expansion | 🟡 Medium |
| **Reranking** | CrossEncoder + Authority | + LLM-as-judge + Diversity | 🟢 Low |
| **Generation** | Multi-LLM router | + Self-consistency + Verification | 🟡 Medium |
| **EADL Learning** | Semantic similarity | + Active learning + Uncertainty | 🟡 Medium |
| **Vision** | Single-pass LLM | + Multi-crop + Ensemble + Uncertainty | 🔴 High |

### Priority Algorithmic Upgrades

#### 1. Query Understanding Pipeline
```python
# query_understanding.py
class QueryUnderstandingPipeline:
    """
    Multi-stage query analysis for optimal routing
    """
    
    stages = [
        "language_detection",           # fastText / CLD3
        "intent_classification",        # Fine-tuned classifier
        "entity_extraction",            # BioBERT + UMLS
        "domain_classification",        # Hematology/Pathology/...
        "complexity_scoring",           # Simple/Moderate/Complex
        "requires_rag",                 # Binary classifier
        "requires_vision",              # Binary classifier
        "suggested_strategy",           # Router output
    ]
    
    async def process(self, query: str, context: dict) -> QueryAnalysis:
        # Parallel execution of independent stages
        results = await asyncio.gather(*[
            self._run_stage(stage, query, context)
            for stage in self.stages
        ])
        return QueryAnalysis.from_results(results)
```

#### 2. Retrieval Augmentation
```python
# retrieval_augmentation.py
class AugmentedRetriever:
    """
    Multi-strategy retrieval with fusion
    """
    
    strategies = [
        ("dense", "FAISS", {"k": 20}),           # Semantic similarity
        ("sparse", "BM25", {"k": 20}),           # Exact keyword match
        ("entity", "Graph", {"hops": 2}),        # Entity relationships
        ("table", "Structured", {"k": 10}),      # Reference tables
        ("eadl", "Corrections", {"k": 5}),       # Expert corrections
        ("temporal", "Recent", {"days": 30}),    # Recent similar queries
    ]
    
    async def retrieve(self, analysis: QueryAnalysis) -> List[Document]:
        # 1. Parallel retrieval from all strategies
        # 2. Reciprocal Rank Fusion (RRF)
        # 3. Cross-encoder reranking
        # 4. Diversity selection (MMR)
        # 5. Authority boosting
        # 6. Token budget allocation
        pass
```

#### 3. Generation with Verification
```python
# verified_generation.py
class VerifiedGenerator:
    """
    Generate -> Verify -> Refine loop
    """
    
    async def generate_verified(
        self,
        query: str,
        context: List[Document],
        max_iterations: int = 3
    ) -> VerifiedResponse:
        for i in range(max_iterations):
            # 1. Generate candidate answer
            candidate = await self._generate(query, context)
            
            # 2. Verify each claim against sources
            verification = await self._verify_claims(candidate, context)
            
            # 3. If all claims verified -> return
            if verification.all_verified:
                return VerifiedResponse(candidate, verification)
            
            # 4. Refine with failed claims as feedback
            context = self._augment_context(context, verification.failed_claims)
        
        # Fallback: return best attempt with uncertainty markers
        return VerifiedResponse(candidate, verification, uncertain=True)
```

#### 4. Vision Ensemble
```python
# vision_ensemble.py
class VisionEnsemble:
    """
    Multi-model, multi-crop vision analysis
    """
    
    models = [
        ("gemini-2.5-flash", "general", 1.0),
        ("gpt-4o", "detail", 1.2),
        ("gemma-4-31b", "cost", 0.5),
        ("specialized_hematology", "domain", 1.5),
    ]
    
    crops = [
        ("full", 1.0),
        ("center_50%", 1.5),
        ("grid_4x4", 0.8),
    ]
    
    async def analyze(self, image: Image, domain: str) -> EnsembleResult:
        # 1. Generate crops
        # 2. Run all models on all crops (parallel)
        # 3. Aggregate predictions (weighted voting)
        # 4. Uncertainty quantification (entropy)
        # 5. If high uncertainty -> request human review
        pass
```

#### 5. EADL Active Learning
```python
# eadl_active_learning.py
class EADLActiveLearning:
    """
    Intelligent case selection for expert review
    """
    
    selection_strategies = [
        "uncertainty_sampling",       # Low confidence predictions
        "disagreement_sampling",      # Model ensemble disagreement
        "diversity_sampling",         # Cover underrepresented domains
        "impact_sampling",            # High-frequency queries
        "drift_detection",            # Distribution shift detection
    ]
    
    async def select_cases_for_review(
        self,
        budget: int = 10,
        strategy_weights: dict = None
    ) -> List[Case]:
        # Score all pending cases by weighted strategies
        # Return top-k for expert review
        pass
    
    async def update_from_feedback(self, case_id: str, expert_verdict: Verdict):
        # 1. Update semantic store
        # 2. Fine-tune retriever (LoRA)
        # 3. Update authority scores
        # 4. Trigger model retraining if threshold met
        pass
```

---

## 📦 Deliverables This Session (Phase 1)

### Telegram WebApp PWA Structure
```
webapp/
├── public/
│   ├── manifest.json              # PWA manifest
│   ├── sw.js                      # Service Worker (Workbox)
│   ├── icons/                     # 72x72 to 512x512
│   └── offline.html               # Offline fallback
├── src/
│   ├── index.html                 # Entry point
│   ├── css/
│   │   ├── main.css               # Tailwind + custom
│   │   ├── themes.css             # CSS variables for theming
│   │   └── rtl.css                # RTL support
│   ├── js/
│   │   ├── app.js                 # Main initialization
│   │   ├── auth.js                # Telegram WebApp initData validation
│   │   ├── api.js                 # Backend API client (SSE + REST)
│   │   ├── chat.js                # Chat UI logic
│   │   ├── sidebar.js             # Sidebar components
│   │   ├── components/
│   │   │   ├── Message.js         # Message rendering
│   │   │   ├── ReferencePanel.js  # Citations display
│   │   │   ├── ImageUpload.js     # Camera/gallery/upload
│   │   │   ├── FileUpload.js      # PDF/DOCX upload
│   │   │   ├── StreamingResponse.js
│   │   │   └── EADLPanel.js       # Expert feedback UI
│   │   ├── stores/
│   │   │   ├── chatStore.js       # Messages, streaming state
│   │   │   ├── userStore.js       # Profile, subscription, career
│   │   │   └── uiStore.js         # Theme, sidebar, modals
│   │   ├── utils/
│   │   │   ├── markdown.js        # Markdown rendering (marked.js)
│   │   │   ├── date.js            # Persian date (moment-jalaali)
│   │   │   └── helpers.js
│   │   └── i18n/
│   │       ├── fa.js
│   │       └── en.js
│   └── assets/
│       └── styles.css
├── backend/
│   ├── webapp_api.py              # FastAPI endpoints for WebApp
│   ├── auth.py                    # initData verification
│   ├── sse.py                     # Server-Sent Events for streaming
│   └── static_files.py            # Serve static assets
├── Dockerfile.webapp
├── nginx.webapp.conf
└── README.md
```

---

## 🚀 Next Steps (After This Session)

1. **Merge WebApp PR** → Deploy to staging
2. **Phase 2:** Implement ZarinPal payment gateway
3. **Phase 3:** Build Admin Dashboard (React)
4. **Phase 4:** Publish Public API with API keys
5. **Phase 0.1:** Migrate to PostgreSQL (parallel)
6. **Phase 6.1:** Implement Diff Dx Generator
7. **Phase 6.2:** Implement Reference Range Calculator

---

## 📝 Notes & Decisions

- **Decision:** Use vanilla JS + Alpine.js for WebApp (no build step, smaller bundle, easier Telegram integration)
- **Decision:** SSE over WebSocket for streaming (simpler, works through nginx, auto-reconnect)
- **Decision:** PostgreSQL for relational data, keep FAISS/ChromaDB for vectors
- **Decision:** Redis Streams for task queues (simpler than RabbitMQ/Kafka)
- **Decision:** Workbox for PWA (standard, well-maintained)
- **Todo:** Evaluate ColBERT for late-interaction retrieval
- **Todo:** Evaluate RAGAS for automated evaluation
- **Todo:** Set up Langfuse/LangSmith for LLM observability

---

*This roadmap is a living document. Update as priorities shift and learnings emerge.*