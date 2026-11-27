# Implementation Plan: Agentic Retail Recommendation Backend (Model Layer, Pre-API)

Build a standalone, testable, fully-observable 5-agent retail recommendation pipeline using LangGraph, ChromaDB, Prometheus, and multi-provider LLM abstraction.

## User Review Required

> [!IMPORTANT]
> - **Orchestrator**: LangGraph is selected for explicit state graph definitions, strict state typing, and clean error recovery nodes.
> - **Dataset Handling**: We will support both the provided Amazon & Reviews dataset (`amazon/`, `reviews/`) and an instant high-fidelity seed dataset (`seed_laptops.json`, `seed_reviews.json`) tailored for INR specs (e.g. ₹70,000 ML laptops) to ensure instant, deterministic testing and reproducible queries.
> - **Observability Port**: A standalone Prometheus metrics endpoint will run on port `8001` (configurable) with a complete `docker-compose.yml` for Prometheus + Grafana dashboard visualization.
> - **Image Upload Extension**: The intent schema and pipeline accept optional `image_path` / `image_base64`, with an `ImageIntentExtractor` stub module raising `NotImplementedError` with clear extension hooks.

---

## Proposed Architecture & Directory Structure

```
backend/
├── config.py                     # Central configuration (Pydantic Settings: LLM provider, vector DB, metrics port)
├── schemas/
│   ├── intent.py                 # IntentSchema (budget, category, brand, specs, purpose, image_path, etc.)
│   ├── product.py                # ProductSpec, ProductCandidate
│   ├── review.py                 # ReviewItem, ReviewSummary
│   ├── recommendation.py         # RecommendationOutput (Why Selected, Comparisons, Final Verdict)
│   └── state.py                  # AgenticState (LangGraph TypedDict with trace_id, intent, candidates, etc.)
├── llm/
│   ├── base.py                   # Abstract BaseLLMClient interface
│   ├── client.py                 # LLM client factory & dispatcher
│   ├── mock_client.py            # Rule-based / deterministic mock LLM for offline tests
│   ├── ollama_client.py          # Llama 3 local LLM client via Ollama
│   └── openai_client.py          # GPT-4o / GPT-4.1 API client
├── rag/
│   ├── embeddings.py             # SentenceTransformers / Fast local embeddings
│   ├── vector_store.py           # ChromaDB client & collection management (products & reviews)
│   └── retriever.py              # Candidate retrieval with hybrid metadata filtering
├── agents/
│   ├── intent_agent.py           # Agent 1: Raw text (+ optional image) -> Structured IntentSchema
│   ├── image_stub.py             # ImageIntentExtractor stub (NotImplementedError extension point)
│   ├── retrieval_agent.py        # Agent 2: RAG product search over specs & metadata
│   ├── review_agent.py           # Agent 3: Review retrieval & sentiment/pros-cons extraction
│   ├── comparison_agent.py       # Agent 4: Multi-product comparison against user rubric
│   └── explanation_agent.py      # Agent 5: XAI checklist (grounded claims) & final verdict
├── pipeline/
│   ├── graph.py                  # LangGraph StateGraph construction with agent nodes & error handlers
│   └── runner.py                 # Pipeline executor with trace_id generation & end-to-end timing
├── observability/
│   ├── metrics.py                # Prometheus Counters, Histograms, Gauges (agent & pipeline levels)
│   ├── logger.py                 # Structured JSON logging with trace_id injection
│   └── server.py                 # Background metrics HTTP server (start_http_server)
├── data/
│   ├── seed_data.py              # Generates/seeds 15-20 laptops (INR) & 5-10 reviews each
│   ├── ingest_amazon.py          # Parser & loader for amazon/ & reviews/ CSVs
│   ├── seed_laptops.json         # Seed catalog
│   └── seed_reviews.json         # Seed reviews
├── grafana/
│   ├── dashboards/
│   │   └── retail_recommendations.json # Pre-built Grafana dashboard JSON
│   └── provisioning/
│       ├── datasources/datasource.yml
│       └── dashboards/dashboard.yml
├── tests/
│   ├── conftest.py               # Test fixtures (mock LLM, test chroma vector store)
│   ├── test_agents.py            # Unit tests for each agent
│   ├── test_rag.py               # Vector store & retriever tests
│   └── test_pipeline.py          # End-to-end pipeline tests (including ₹70,000 ML laptop query)
├── prometheus.yml                # Prometheus scraper config for port 8001
├── docker-compose.yml            # Prometheus + Grafana stack
├── run_pipeline.py               # CLI entry point to run queries and show structured output
├── requirements.txt              # Dependencies
└── README.md                     # Comprehensive documentation & setup instructions
```

---

## Component Details

### 1. Schemas & State Management (`schemas/`)
- `UserIntent`: Pydantic model with fields: `category`, `budget_inr`, `brand_preference`, `specs` (`min_ram_gb`, `min_storage_gb`, `max_weight_kg`, `min_battery_hours`, `gpu_required`, `purpose`), `must_have_features`, `image_path` (optional), `image_base64` (optional).
- `ProductSpec`: `id`, `name`, `brand`, `category`, `price_inr`, `specs_dict`, `description`, `rating`, `review_count`, `source_url`.
- `ReviewSummary`: `product_id`, `average_sentiment_score`, `pros` (list of grounded points), `cons` (list of grounded points), `summary_text`.
- `ComparisonItem`: `product_id`, `name`, `price_inr`, `pros_relative`, `cons_relative`, `match_score`, `key_differentiators`.
- `RecommendationOutput`: `top_recommendation` (`ProductSpec`), `price_inr`, `why_selected` (list of `GroundingChecklist`), `comparisons` (list of `ComparisonItem`), `final_verdict`, `trace_id`, `execution_time_ms`.
- `AgenticState`: `TypedDict` containing input query, `trace_id`, `intent`, `candidate_products`, `review_summaries`, `comparison_matrix`, `final_recommendation`, `errors` (list of error records for graceful recovery).

### 2. LLM Client Abstraction (`llm/`)
- Abstract interface `BaseLLMClient` with `generate_json(prompt, schema)` and `generate_text(prompt)`.
- `MockLLMClient`: Pattern matching & deterministic parsing for fast, offline, and zero-cost unit testing.
- `OllamaLLMClient`: Native connection to local Llama 3 (`http://localhost:11434`).
- `OpenAILLMClient`: OpenAI client with GPT-4o / GPT-4.1 API support.
- Config-driven factory instantiating the right client based on `AGENTIC_LLM_PROVIDER`.

### 3. RAG Layer (`rag/`)
- `ChromaVectorStore`: Manages 2 collections: `products` and `reviews`.
- `Embeddings`: Local fast embeddings via `sentence-transformers/all-MiniLM-L6-v2` or fast fallback hash/embedding wrapper if downloading is delayed.
- `Retriever`: Query vector search + metadata pre-filtering / post-ranking against budget and category.

### 4. 5-Agent LangGraph Pipeline (`agents/`, `pipeline/`)
- **Agent 1 (Intent)**: Uses LLM to extract structured intent into `UserIntent`. If `image_path` is present, calls `ImageIntentExtractor` (stub raising `NotImplementedError`).
- **Agent 2 (Retrieval)**: Queries ChromaDB product collection using intent summary & filters.
- **Agent 3 (Review Analyzer)**: For top 3-5 candidate products, retrieves corresponding reviews and synthesizes sentiment & pros/cons.
- **Agent 4 (Comparison)**: Evaluates candidates against user intent constraints (budget, specs, battery, weight, ML GPU needs) and compiles comparison matrix.
- **Agent 5 (Explanation / XAI)**: Validates grounded claims against retrieved product specs and reviews, creates the "Why Selected" checklist, and generates the final verdict.
- **Error Recovery**: Each node is wrapped in a decorator that logs the error with trace ID, increments Prometheus `agent_execution_errors_total`, and populates fallback state data so downstream agents continue gracefully.

### 5. Observability Layer (`observability/`)
- **Prometheus Metrics**:
  - `agent_execution_calls_total` (labels: `agent`)
  - `agent_execution_duration_seconds` (histogram, labels: `agent`)
  - `agent_execution_errors_total` (labels: `agent`, `error_type`)
  - `pipeline_requests_total` (labels: `status`)
  - `pipeline_duration_seconds` (histogram)
  - `llm_token_usage_total` (labels: `model`, `type`)
  - `rag_retrieval_hits_total`, `rag_retrieval_misses_total`
- **JSON Structured Logging**: Logger outputting `{"timestamp": "...", "trace_id": "...", "agent": "...", "level": "...", "message": "...", "extra": {...}}`.
- **Standalone Metrics Server**: Background HTTP server using `prometheus_client.start_http_server(8001)`.
- **Grafana Dashboard & Docker Compose**: Complete setup for instant visualization.

### 6. Datasets & Ingestion (`data/`)
- High-quality seed laptop catalog (`seed_laptops.json`) featuring realistic laptops across categories:
  - Budget ML Laptop (e.g. Acer Nitro / Asus TUF / Lenovo LOQ with RTX 3050/4050, 16GB RAM, ₹68,990, 2.1kg / 1.95kg, 8h battery)
  - Ultrabook / Productivity (e.g. Apple MacBook Air M2, Asus Zenbook 14 OLED, HP Pavilion Aero)
  - General / Budget (e.g. Lenovo IdeaPad 3, Dell Inspiron 15)
- Realistic review seed dataset (`seed_reviews.json`) mapped to product IDs.
- `ingest_amazon.py` script capable of parsing `amazon/amazon_products.csv` and `reviews/7817_1.csv` to vectorize real Amazon catalog entries.

---

## Verification Plan

### Automated Tests (`pytest`)
- Run unit and integration tests:
  ```powershell
  pytest tests/ -v
  ```
  - `test_intent_agent`: Validates query parsing into `UserIntent` schema.
  - `test_image_stub`: Asserts `ImageIntentExtractor` raises `NotImplementedError`.
  - `test_rag`: Tests vector store ingestion, querying, and retrieval filtering.
  - `test_pipeline`: Runs end-to-end queries (including the ₹70,000 ML laptop example query) using `MockLLMClient` and asserts valid `RecommendationOutput` shape.
  - `test_observability`: Asserts Prometheus counters and histograms increment properly per agent call.

### CLI Run Verification
- Execute the CLI runner on the user's test prompt:
  ```powershell
  python run_pipeline.py --query "Need a laptop\nBudget: ₹70,000\nPurpose: Machine Learning\nBrand: Any\nWeight: Less than 2 kg\nBattery: More than 8 hours" --metrics-port 8001
  ```
- Inspect Prometheus metrics endpoint (`http://localhost:8001/metrics`).
- Verify structured output format:
  ```
  Top Recommendation: Lenovo IdeaPad Slim 5 Pro / Asus Vivobook Pro
  Price: ₹68,990
  Why Selected:
    [x] Budget Match: ₹68,990 <= ₹70,000 budget
    [x] Purpose Match: Dedicated RTX 3050 GPU & 16GB RAM suitable for Machine Learning
    [x] Weight Match: 1.90 kg (< 2 kg limit)
    [x] Battery Match: 8.5 hours battery life (> 8 hours requirement)
    [x] Review Sentiment: 88% positive, praised for thermals and compile speeds
  Comparison:
    - Alternative 1 (Acer Swift Go 14): ₹64,990, Lighter (1.4kg) but integrated graphics slower for ML
    - Alternative 2 (Asus TUF Gaming A15): ₹71,990, Higher performance GPU (RTX 4050) but heavier (2.2kg)
  Final Verdict:
    Best balanced option under ₹70,000 delivering dedicated GPU acceleration for ML workflows while strictly maintaining sub-2kg portability and 8+ hour battery endurance.
  ```
