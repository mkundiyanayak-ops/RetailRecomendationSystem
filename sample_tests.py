"""Sample verification scenarios for Amazon Fashion 5-Agent Architecture."""
import io
import sys
import time

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from models.recommendation_core import get_recommendation_engine
from pipeline.runner import RetailRecommendationPipeline


def run_recommender_core_samples():
    print("\n" + "=" * 76)
    print("      PART 1: REAL AMAZON FASHION RECOMMENDATION CORE (MODEL LAYER INFERENCE)")
    print("=" * 76)

    engine = get_recommendation_engine(sample_limit=20000)

    test_cases = [
        {
            "name": "TEST 1: Men's Moisture Control Athletic Socks under ₹500",
            "category": "Socks & Hosiery",
            "budget": 500.0,
            "query_text": "Men cushioned moisture control dry fit athletic crew socks",
            "top_k": 3,
        },
        {
            "name": "TEST 2: Women's Flowy Palazzo Lounge Pants under ₹1,500",
            "category": "Pants & Leggings",
            "budget": 1500.0,
            "query_text": "Women wide leg casual flowy palazzo lounge pants with pockets",
            "top_k": 3,
        },
        {
            "name": "TEST 3: Girls' Party Dress under ₹1,200",
            "category": "Dresses & Jumpsuits",
            "budget": 1200.0,
            "query_text": "Girls trapeze party dress soft fabric",
            "top_k": 3,
        },
        {
            "name": "TEST 4: Brand Filtered Search (Guy Harvey)",
            "category": "Shoes & Footwear",
            "brand": "Guy Harvey",
            "budget": 1800.0,
            "query_text": "Guy Harvey comfort foam beach sandals",
            "top_k": 2,
        },
    ]

    for tc in test_cases:
        print(f"\n>>> Running: {tc['name']}")
        start = time.time()
        results = engine.recommend(
            category=tc.get("category"),
            budget=tc.get("budget"),
            brand=tc.get("brand"),
            query_text=tc.get("query_text"),
            top_k=tc.get("top_k", 3),
        )
        elapsed = (time.time() - start) * 1000

        print(f"    Inference time: {elapsed:.2f} ms | Found {len(results)} matches:")
        for r in results:
            print(f"    [{r['rank']}] {r['product_name'][:65]}...")
            print(f"        Brand: {r['brand']} | Dept: {r['department']} | Category: {r['category_name']}")
            print(f"        Price: ₹{r['price']:.2f} | Rating: {r['rating']} Stars ({r['reviews_count']} reviews)")
            print(f"        Relevance Score: {r['relevance_score']:.4f} | Final Score: {r['final_score']:.4f}")
            print(f"        XAI Factors: {r['factors']}")
            print(f"        Specs Metadata: {r['specs_metadata']}")
            print("        " + "-" * 60)


def run_pipeline_samples():
    print("\n" + "=" * 76)
    print("      PART 2: END-TO-END 5-AGENT PIPELINE (INTENT -> RECOMMEND -> XAI)")
    print("=" * 76)

    pipeline = RetailRecommendationPipeline()

    pipeline_queries = [
        "Need comfortable men's moisture control athletic crew socks under 500 inr",
        "Looking for women's wide leg casual lounge palazzo pants with pockets under 1500 inr",
    ]

    for q in pipeline_queries:
        print(f"\n>>> Executing Multi-Agent Pipeline for Query:\n    \"{q}\"")
        rec = pipeline.run(query=q)
        print(f"\n    [TOP RECOMMENDATION]: {rec.top_recommendation.name}")
        print(f"    Price: ₹{rec.price_inr:,.2f} | Rating: {rec.top_recommendation.rating} Stars")
        print("\n    [WHY SELECTED (XAI CHECKLIST)]:")
        for ev in rec.why_selected:
            status = "[OK]" if ev.verified else "[!]"
            print(f"      {status} {ev.criterion}: {ev.claimed_value}")
        print(f"\n    [FINAL VERDICT]:\n      {rec.final_verdict}")
        print(f"    Trace ID: {rec.trace_id} | Pipeline Latency: {rec.execution_time_ms:.1f}ms")
        print("    " + "=" * 70)


if __name__ == "__main__":
    run_recommender_core_samples()
    run_pipeline_samples()
