# Amazon Fashion Multi-Agent Recommendation Backend (Model Layer)

An **Explainable AI (XAI) Multi-Agent Retail Recommendation Pipeline** for **Amazon Fashion** built with **LangGraph**, **ChromaDB**, and **Prometheus Observability** (inspired by Amazon Rufus).

This backend is grounded directly in the **Amazon Fashion Dataset** (`data/fashion/data/meta_Amazon_Fashion.jsonl` and `Amazon_Fashion.jsonl`), supporting real clothing, shoes, athletic wear, dresses, accessories, customer reviews, and zero-hallucination explainable recommendations.

---

## 🏛 Architecture & 5-Agent Pipeline

![System Architecture Diagram](architecture_diagram.jpg)

```
                              [ User Shopping Query ]
                                (Text + Optional Image)
                                          │
                                          ▼
                         ┌─────────────────────────────────┐
                         │   Agent 1: Intent Understanding │
                         │   (Pydantic UserIntent Schema)  │
                         └────────────────┬────────────────┘
                                          │
                                          ▼
                         ┌─────────────────────────────────┐
                         │   Agent 2: Product Retrieval    │
                         │   (Fashion Recommendation Core) │
                         └────────────────┬────────────────┘
                                          │
                                          ▼
                         ┌─────────────────────────────────┐
                         │   Agent 3: Review Analyzer      │
                         │   (Aspect Sentiment & Sizing)   │
                         └────────────────┬────────────────┘
                                          │
                                          ▼
                         ┌─────────────────────────────────┐
                         │   Agent 4: Comparison Agent     │
                         │   (Rubric & Tradeoff Matrix)    │
                         └────────────────┬────────────────┘
                                          │
                                          ▼
                         ┌─────────────────────────────────┐
                         │   Agent 5: Explanation (XAI)    │
                         │   (Grounded Checklist & Verdict)│
                         └────────────────┬────────────────┘
                                          │
                                          ▼
                       [ RecommendationOutput + Observability ]
```

---

## 📁 Project Structure

```
backend/
├── agents/                      # 5 Agent nodes & Image Stub
│   ├── intent_agent.py          # Agent 1: Natural language query -> UserIntent
│   ├── retrieval_agent.py       # Agent 2: Fashion Core retrieval + metadata matching
│   ├── review_agent.py          # Agent 3: Customer review analysis & sentiment/pros-cons
│   ├── comparison_agent.py      # Agent 4: Multi-candidate fashion comparison matrix
│   ├── explanation_agent.py     # Agent 5: Grounded 'Why Selected' checklist & final verdict
│   └── image_stub.py            # ImageIntentExtractor visual extension point
├── rag/                         # Vector database & embeddings
│   ├── embeddings.py            # SentenceTransformers / local embedding engine
│   ├── vector_store.py          # ChromaDB client managing products & reviews collections
│   └── retriever.py             # Hybrid retriever with constraint scoring
├── llm/                         # Provider-agnostic LLM interface
│   ├── base.py                  # BaseLLMClient abstract class
│   ├── client.py                # LLM factory & dispatcher
│   ├── mock_client.py           # Fast, deterministic mock LLM for offline testing
│   ├── ollama_client.py         # Local Llama 3 client via Ollama
│   ├── openai_client.py         # OpenAI GPT-4o / GPT-4.1 client
│   └── gemini_client.py         # Google Gemini client
├── models/                      # Fashion Recommendation Core & Data Loaders
│   ├── data_loader.py           # FashionDataLoader streaming meta_Amazon_Fashion & reviews
│   ├── recommendation_core.py   # TF-IDF + Quality/Popularity + Constraint Recommender
│   ├── recommender_core.py      # Functional recommendation interface
│   └── serializer.py            # Model artifact persistence
├── data/                        # Ingestion & Seed scripts
│   ├── ingest_fashion.py        # Streaming loader from data/fashion to ChromaDB
│   ├── ingest_amazon.py         # Backward-compatible proxy
│   └── seed_data.py             # Curated fashion seed collection & fallback generator
├── observability/               # Prometheus instrumentation & logging
│   ├── metrics.py               # Counters, Histograms, Gauges
│   ├── logger.py                # Structured JSON logging with trace_id propagation
│   └── server.py                # Standalone Prometheus /metrics HTTP server
├── schemas/                     # Pydantic data schemas
│   ├── intent.py                # UserIntent & SpecRequirements
│   ├── product.py               # ProductSpec & ProductCandidate
│   ├── review.py                # ReviewItem & ReviewSummary
│   ├── recommendation.py        # RecommendationOutput, GroundingEvidence, ComparisonItem
│   └── state.py                 # LangGraph AgenticState
├── pipeline/                    # Multi-agent graph & runner
│   ├── graph.py                 # LangGraph StateGraph builder
│   └── runner.py                # Pipeline execution wrapper
├── tests/                       # Pytest automated test suite
├── run_pipeline.py              # Standalone CLI entry point
├── sample_tests.py              # Verification scripts across fashion categories
├── config.py                    # Central configuration
└── requirements.txt             # Python dependencies
```

---

## 🚀 Quick Start

### 1. Run Pipeline via CLI

Execute the pipeline on an Amazon Fashion query:
```bash
python run_pipeline.py --query "Need comfortable men's moisture control athletic crew socks under $30"
```

### 2. Run Comprehensive Sample Scenarios

```bash
python sample_tests.py
```

### 3. Ingest Fashion Dataset into ChromaDB

```bash
python run_pipeline.py --ingest-fashion
```

---

## 🧪 Automated Testing

Run the test suite:
```bash
python -m pytest -v
```
