# Walkthrough: Agentic Retail Recommendation Backend (Model Layer, Pre-API)

The **Agentic Retail Recommendation System (Model Layer, Pre-API)** has been built and tested end-to-end. It features a 5-agent LangGraph architecture, ChromaDB vector store, multi-provider LLM abstraction (Llama 3 via Ollama, GPT-4o/4.1 via OpenAI, and deterministic Mock LLM), Prometheus observability with Grafana dashboard configuration, and future image-search extension hooks.

---

## 🛠 What was built

### 1. 5-Agent LangGraph Pipeline (`agents/`, `pipeline/`)
- [intent_agent.py](file:///d:/Desktop/SDC-2/Agentic/backend/agents/intent_agent.py): Agent 1 extracts structured constraints into a validated [UserIntent](file:///d:/Desktop/SDC-2/Agentic/backend/schemas/intent.py) schema (budget, category, purpose, RAM, GPU, battery, weight).
- [image_stub.py](file:///d:/Desktop/SDC-2/Agentic/backend/agents/image_stub.py): Clean extension point (`ImageIntentExtractor`) raising `NotImplementedError` for future visual search without restructuring.
- [retrieval_agent.py](file:///d:/Desktop/SDC-2/Agentic/backend/agents/retrieval_agent.py): Agent 2 queries ChromaDB with hybrid semantic search and constraint scoring.
- [review_agent.py](file:///d:/Desktop/SDC-2/Agentic/backend/agents/review_agent.py): Agent 3 analyzes customer reviews, extracting sentiment score, pros, cons, and thermal/battery insights.
- [comparison_agent.py](file:///d:/Desktop/SDC-2/Agentic/backend/agents/comparison_agent.py): Agent 4 builds comparative tradeoff matrices against user constraints and alternatives.
- [explanation_agent.py](file:///d:/Desktop/SDC-2/Agentic/backend/agents/explanation_agent.py): Agent 5 produces grounded "Why Selected" checklists with verifiable data citations and final verdicts.
- [graph.py](file:///d:/Desktop/SDC-2/Agentic/backend/pipeline/graph.py) & [runner.py](file:///d:/Desktop/SDC-2/Agentic/backend/pipeline/runner.py): LangGraph state graph with trace ID propagation, latency tracking, and error recovery.

### 2. Multi-Provider LLM Abstraction (`llm/`)
- [base.py](file:///d:/Desktop/SDC-2/Agentic/backend/llm/base.py): Abstract `BaseLLMClient`.
- [mock_client.py](file:///d:/Desktop/SDC-2/Agentic/backend/llm/mock_client.py): Fast, deterministic mock LLM for offline tests and predictable runs.
- [ollama_client.py](file:///d:/Desktop/SDC-2/Agentic/backend/llm/ollama_client.py): Local Llama 3 connection via Ollama (`http://localhost:11434`).
- [openai_client.py](file:///d:/Desktop/SDC-2/Agentic/backend/llm/openai_client.py): OpenAI GPT-4o / GPT-4.1 API client.
- [client.py](file:///d:/Desktop/SDC-2/Agentic/backend/llm/client.py): Factory configuring the active provider dynamically.

### 3. RAG Layer & Vector Store (`rag/`, `data/`)
- [vector_store.py](file:///d:/Desktop/SDC-2/Agentic/backend/rag/vector_store.py): ChromaDB client managing `products` and `reviews` collections.
- [embeddings.py](file:///d:/Desktop/SDC-2/Agentic/backend/rag/embeddings.py): Fast semantic embedding engine with SentenceTransformers support.
- [seed_data.py](file:///d:/Desktop/SDC-2/Agentic/backend/data/seed_data.py): Realistic laptop seed catalog in INR (15-20 laptops + 5-10 reviews each).
- [ingest_amazon.py](file:///d:/Desktop/SDC-2/Agentic/backend/data/ingest_amazon.py): Loader for `amazon/amazon_products.csv` and `reviews/7817_1.csv`.

### 4. Observability Stack (`observability/`, `grafana/`, `docker-compose.yml`)
- [metrics.py](file:///d:/Desktop/SDC-2/Agentic/backend/observability/metrics.py): Prometheus counters for agent invocations, error counts by type, latency histograms, LLM token usage, and RAG hits/misses.
- [server.py](file:///d:/Desktop/SDC-2/Agentic/backend/observability/server.py): Standalone background HTTP server on port `8001` exposing `/metrics`.
- [logger.py](file:///d:/Desktop/SDC-2/Agentic/backend/observability/logger.py): Structured JSON logger with `trace_id` injection across all 5 agent steps.
- [docker-compose.yml](file:///d:/Desktop/SDC-2/Agentic/backend/docker-compose.yml) & [prometheus.yml](file:///d:/Desktop/SDC-2/Agentic/backend/prometheus.yml): One-command stack spinning up Prometheus & Grafana.
- [agentic_retail_dashboard.json](file:///d:/Desktop/SDC-2/Agentic/backend/grafana/dashboards/agentic_retail_dashboard.json): Pre-provisioned Grafana dashboard with request rates, p50/p95 latency, agent breakdown, error tracking, and LLM stats.

---

## 🧪 Validation & Test Results

### 1. Pytest Test Suite
Ran `pytest tests/ -v`:
- **14 of 14 tests PASSED** in **0.92s**:
  - `test_image_intent_stub_raises_not_implemented`: PASSED
  - `test_intent_agent_parses_ml_query`: PASSED
  - `test_retrieval_agent_returns_candidates`: PASSED
  - `test_review_agent_synthesizes_reviews`: PASSED
  - `test_comparison_agent_matrix`: PASSED
  - `test_explanation_agent_grounded_output`: PASSED
  - `test_trace_id_and_agent_context`: PASSED
  - `test_metrics_instrumentation_on_pipeline_run`: PASSED
  - `test_pipeline_ml_laptop_example_query`: PASSED
  - `test_pipeline_coding_ultrabook_query`: PASSED
  - `test_pipeline_budget_student_query`: PASSED
  - `test_embeddings_generation`: PASSED
  - `test_vector_store_upsert_and_count`: PASSED
  - `test_retriever_constraint_scoring`: PASSED

### 2. End-to-End CLI Run
Executed query:
```powershell
python run_pipeline.py --query "Need a laptop
Budget: ₹70,000
Purpose: Machine Learning
Brand: Any
Weight: Less than 2 kg
Battery: More than 8 hours" --metrics-port 8001
```

#### Output:
```text
========================================================================
           AGENTIC RETAIL RECOMMENDATION (EXPLAINABLE AI)
========================================================================

Top Recommendation: Lenovo IdeaPad Slim 5 Pro (AMD Ryzen 7 7735HS, 16GB RAM, 512GB SSD, RTX 3050 6GB)
Price: ₹68,990
Rating: 4.6 ★ (312 reviews)

Why Selected:
  [✓] Budget Match: ₹68,990 <= ₹70,000 budget
      Evidence: metadata.price_inr: 68990.0
  [✓] Purpose (Machine Learning): Optimized for Machine Learning with NVIDIA GeForce RTX 3050 6GB GDDR6 and 16GB RAM
      Evidence: specs.gpu: NVIDIA GeForce RTX 3050 6GB GDDR6, specs.ram_gb: 16
  [✓] Weight / Portability: 1.9 kg (<= 2.0 kg limit)
      Evidence: specs.weight_kg: 1.9
  [✓] Battery Endurance: 8.5 hours (>= 8.0 hours requirement)
      Evidence: specs.battery_hours: 8.5
  [✓] Review Consensus: 88% positive sentiment: Fast compilation and efficient execution for programming
      Evidence: reviews.pros[0]: 'Fast compilation and efficient execution for programming'

Comparison with Alternatives:
  1. Lenovo ThinkPad E14 Gen 5 (AMD Ryzen 5 7530U, 16GB RAM, 512GB SSD)
     Price: ₹56,990
     Key Differentiators: ₹12,000 cheaper than Lenovo (Lenovo IdeaPad Slim ...) | Lighter (1.41 kg vs 1.9 kg) | Longer battery (9.0h vs 8.5h) | Lacks dedicated NVIDIA CUDA GPU (AMD Radeon Graphics) | User praise: Verified customer rating of 4.7/5.0 with solid reliability
     Tradeoff: Lower price (₹56,990) but compromises on key specs for Machine Learning.
  2. Acer Swift Go 14 (Intel Core i5-13500H, 16GB LPDDR5, 512GB SSD, Intel Iris Xe)
     Price: ₹64,990
     Key Differentiators: ₹4,000 cheaper than Lenovo (Lenovo IdeaPad Slim ...) | Lighter (1.25 kg vs 1.9 kg) | Longer battery (10.5h vs 8.5h) | Lacks dedicated NVIDIA CUDA GPU (Intel Iris Xe Graphics (Integrated)) | User praise: Fast compilation and efficient execution for programming
     Tradeoff: Lower price (₹64,990) but compromises on key specs for Machine Learning.
  3. Asus TUF Gaming A15 (AMD Ryzen 7 7435HS, 16GB DDR5, 512GB SSD, RTX 4050 6GB)
     Price: ₹72,990
     Key Differentiators: ₹4,000 more expensive | Heavier (2.2 kg vs 1.9 kg) | Shorter battery (5.5h vs 8.5h)
     Tradeoff: Solid alternative with 4.5* rating and balanced specs.

Final Verdict:
  The Lenovo IdeaPad Slim 5 Pro (AMD Ryzen 7 7735HS, 16GB RAM, 512GB SSD, RTX 3050 6GB) is the top grounded recommendation for Machine Learning, delivering dedicated NVIDIA GeForce RTX 3050 6GB GDDR6 compute within a ₹68,990 price point while maintaining portable 1.9kg chassis and 8.5+ hours battery life.

------------------------------------------------------------------------
Observability Trace ID: 76156fd6-2652-4eb6-97c5-656c9cfd2c17
Execution Latency:      17.8 ms
========================================================================
```

---

## 📖 How to Run and Observe

1. **Run CLI query**:
   ```bash
   python run_pipeline.py
   ```
2. **Switch to Llama 3 or OpenAI GPT-4.1**:
   ```bash
   python run_pipeline.py --provider ollama
   python run_pipeline.py --provider openai
   ```
3. **Ingest Amazon & Reviews datasets**:
   ```bash
   python run_pipeline.py --ingest-amazon
   ```
4. **Start Prometheus & Grafana**:
   ```bash
   docker-compose up -d
   ```
   Open Prometheus at [http://localhost:9090](http://localhost:9090) and Grafana at [http://localhost:3000](http://localhost:3000).
5. **Run test suite**:
   ```bash
   pytest tests/ -v
   ```
