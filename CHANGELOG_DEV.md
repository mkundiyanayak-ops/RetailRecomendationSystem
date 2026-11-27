# Development Changelog — Amazon Fashion Multi-Agent AI Recommendation System

## Phase 1 — Project and Dataset Audit (Completed)

### 1. Codebase Architecture & Execution Flow
- **Frameworks**: FastAPI, LangGraph, Pydantic v2, ChromaDB, Sentence Transformers (`all-MiniLM-L6-v2`), Scikit-Learn TF-IDF, Prometheus.
- **Frontend**: Vanilla HTML5, CSS3, JavaScript (ES6+), dual theme, interactive modals, comparison drawers, voice synthesis/recognition.
- **Databases**:
  - `data/chroma_db`: Contains 500 vector-embedded products; 0 reviews in reviews collection.
  - `data/chroma_db_v2`: Empty (0 products, 0 reviews).
  - `retail_recommendations.db`: SQLite database storing `users` (12), `user_queries` (53), `recommendation_history` (53), and `agent_execution_history` (205).
- **Existing Test Suite**: Exactly 31 tests across 9 test modules (`test_agents.py`, `test_conversational.py`, `test_data_loader.py`, `test_image_search.py`, `test_observability.py`, `test_pipeline.py`, `test_rag.py`, `test_recommendation_core.py`, `test_router.py`). Baseline status: **31 passed, 0 failed**.

### 2. Dataset Audit Findings (Streaming & Sampling Audit)
- **`meta_Amazon_Fashion.jsonl`**:
  - Total records: **826,107**
  - Unique `parent_asin`: **826,107** (100% unique primary keys, 0 duplicate ASINs).
  - Missing titles: 58 (0.007%).
  - Missing descriptions: 766,818 (Apparel attributes are in `features`, `details`, and `title`).
  - Missing images: 1 (99.9999% coverage).
  - Invalid image URLs: 0 (All valid Amazon CDN `https://m.media-amazon.com/images/...`).
  - Price format: Integer prices (e.g. ₹349, ₹799, ₹1105, ₹1199, ₹2499) with currency `INR`.
- **`Amazon_Fashion.jsonl`**:
  - Total customer reviews: **2,500,939**.
  - Product-to-review mapping: **2,500,930** reviews map directly to catalog `parent_asin` (100.0% match rate).
  - Ratings distribution: 5.0 (57.0%), 4.0 (14.1%), 1.0 (12.1%), 3.0 (9.8%), 2.0 (6.9%).
- **Runtime Sample (50,000 Products in RecommendationCore)**:
  - 16 distinct categories: Tops & Shirts (9,433), Jewelry & Watches (8,219), Fashion Accessories (6,510), Dresses & Jumpsuits (4,690), Apparel & Fashion (4,380), Pants & Leggings (3,312), Shoes & Footwear (2,587), Women's Fashion (1,913), Outerwear & Jackets (1,730), Underwear & Sleepwear (1,708), Bags & Luggage (1,611), Costumes & Novelty (1,174), Socks & Hosiery (1,066), Swimwear (814), Men's Fashion (598), Activewear & Athletic (255).
  - Specific product items: dresses (6,227), shoes/footwear (1,219), socks (1,002), watches (1,472), boots (512), sneakers (291), handbags (323), kurtis (6), kurtas (18), sarees (5).

### 3. Critical Root Causes Identified
1. **Unrelated Recommendations on Unavailable Products**:
   - In `models/recommendation_core.py` lines 280-283: `if len(filtered_indices) == 0: filtered_indices = np.arange(len(self.products_df))` — when 0 items match, it resets filters to all products and returns irrelevant items!
   - In `agents/retrieval_agent.py` lines 132-140: If candidates < 5, it calls ChromaDB fallback which returns top embedding matches from the 500 Chroma items regardless of category.
   - In `pipeline/graph.py`: Downstream agents run even if retrieval returns no valid items.
2. **Product and Image Mismatches**:
   - `frontend/app.js` lines 188, 240, 1167, 2293 had a hardcoded Unsplash fallback (`https://images.unsplash.com/photo-1521572267360-ee0c2909d518...`) which showed an unrelated t-shirt whenever an image was missing or failed.
   - ChromaDB fallback substituted unrelated items (e.g. socks) for shoe queries.
3. **Price & Currency Comparison Issue**:
   - Natural language queries like "under $30" extracted budget as 30, which was then compared as ₹30 against products priced at ₹349 or ₹1105.
   - ChromaDB had USD prices (e.g., 29.99) stored under `price_inr` while catalog had INR prices.
4. **Slow Review Streaming**:
   - `FashionDataLoader.stream_reviews_for_asin` scanned the entire 1.0 GB `Amazon_Fashion.jsonl` file per product lookup.

---

## Phase 2 — Implementation & Defect Resolution (Completed)

### 1. Product Availability Detection & Structured No-Results Handling
- **Non-Fashion Query Detection (`schemas/intent.py`)**:
  - Expanded `NON_FASHION_KEYWORDS` and `NON_FASHION_COMPOUND_PHRASES` with comprehensive non-apparel terms across electronics, home appliances, automotive, sports gear, tools, groceries, books, and cosmetics.
  - Added token-boundary and phrase-level detection in `detect_non_fashion_query()`.
- **Recommendation Core Availability Architecture (`models/recommendation_core.py`)**:
  - **Category Availability**: If requested category or non-fashion term is not present in the Amazon Fashion dataset, immediately sets `last_no_results_info = {"reason": "category_unavailable", ...}` and returns `[]` without falling back to unrelated products.
  - **Budget Mismatch**: When items exist for the category/department but none fit the user's budget, calculates the actual catalog minimum price (`min_price`) and returns `last_no_results_info = {"reason": "budget_mismatch", "message": f"...starts at ₹{min_price:,.2f}"}`.
  - **Candidate Filtering for Free-Text Queries**: Fixed `item_matched` calculation so `req_item_type is None` does not bypass relevance filtering. Added strict candidate filtering requiring substantive query word overlap (`overlap_cnt >= 2` or `overlap_ratio >= 0.35` for 4+ terms, and `overlap_cnt >= 1` for shorter queries) to reject spurious single-word accidental matches (e.g. spacesuit queries matching Tree of Life barbell or support sports bras).
- **LangGraph State Propagation (`schemas/state.py` & `pipeline/graph.py`)**:
  - Added `no_results_info: Optional[Dict[str, Any]]` to `AgenticState` TypedDict, ensuring structured no-results metadata returned by `RetrievalAgent` propagates cleanly into `full_path_no_results_node`.

### 2. Strict Category Separation & Purging
- **Shoes vs. Socks Strict Separation**:
  - Shoe queries (`shoes`, `sneakers`, `boots`, `sandals`) strictly filter by `category_name == "Shoes & Footwear"` and purge socks, hosiery, and compression sleeves (`~category_name.isin(["Socks & Hosiery"])`).
  - Sock queries (`socks`, `crew socks`, `tube socks`) strictly filter by `category_name == "Socks & Hosiery"` and purge footwear (`~category_name.isin(["Shoes & Footwear"])`).
- **Formal Shirts vs. Casual T-Shirts Strict Separation**:
  - Formal shirt queries filter by `item_type == "shirt"` and explicitly purge `t-shirt`, `tank`, `nightwear`, `graphic tee`, and casual tees from titles and specs.

### 3. Product-to-Image & Review Integrity
- **Real Image URL Preservation (`models/data_loader.py`)**:
  - Added `_is_valid_image_url()` filtering out `transparent-pixel.gif`, `no-img`, and placeholders during loading, preserving genuine Amazon CDN URLs (`https://m.media-amazon.com/images/...`).
- **Elimination of Hardcoded Unsplash Fallbacks (`frontend/app.js`)**:
  - Replaced all static Unsplash t-shirt URLs with `getFashionPlaceholderImage(category, itemType, title)` generating category-grounded SVG data URIs (footwear, dresses, tops, hosiery, jewelry, bags).
- **Fast Review Mapping & Disk Caching (`models/data_loader.py`)**:
  - Integrated persistent review disk cache (`data/reviews_cache.json`) and capped review streaming iteration limits (150k lines if reviews found, 300k lines max) to prevent blocking queries while scanning `Amazon_Fashion.jsonl`.
- **Frontend No-Results UI (`frontend/index.html`, `frontend/style.css`, `frontend/app.js`)**:
  - Added `#no-results-panel` with custom SVG icons, badge, clear explanation, unmatched criteria pills, and interactive category/budget suggestion chips.

---

## Phase 3 — Test Suite Verification & Regression Results (Completed)

### 1. Targeted Recommendation Core Unit Tests (`tests/test_recommendation_core.py`)
- `test_recommendation_engine_retrieval`: **PASSED** (retrieval within budget and format verification)
- `test_category_availability_detection_non_fashion`: **PASSED** (returns `category_unavailable` for iPhone query)
- `test_category_availability_nonexistent_category`: **PASSED** (returns `category_unavailable` for Automotive)
- `test_unavailable_product_query`: **PASSED** (returns 0 items and `product_not_found` for spacesuit query)
- `test_budget_mismatch_unavailable_detection`: **PASSED** (returns `budget_mismatch` with minimum catalog price)
- `test_strict_category_filtering_shoes_vs_socks`: **PASSED** (shoes exclude socks; socks exclude shoes)
- `test_strict_shirt_filtering_purges_tshirts`: **PASSED** (formal shirt searches exclude t-shirts and tees)
- **Subtotal**: **7/7 PASSED** (100%)

### 2. Full Regression Suite Results (`pytest -v`)
- `tests/test_agents.py` (5/5 PASSED)
- `tests/test_conversational.py` (1/1 PASSED)
- `tests/test_data_loader.py` (3/3 PASSED)
- `tests/test_image_search.py` (11/11 PASSED)
- `tests/test_observability.py` (2/2 PASSED)
- `tests/test_pipeline.py` (3/3 PASSED)
- `tests/test_rag.py` (3/3 PASSED)
- `tests/test_recommendation_core.py` (7/7 PASSED)
- `tests/test_router.py` (4/4 PASSED)
- **Grand Total**: **39/39 PASSED (100% PASS RATE, 0 FAILURES)**
