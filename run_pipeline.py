"""Single-shot and Batch CLI entry point for 5-Agent Retail Recommendation Pipeline."""
import argparse
import io
import sys
import time
from typing import Optional

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from config import settings
from llm.client import get_llm_client
from models.data_loader import FashionDataLoader
from models.recommendation_core import get_recommendation_engine
from observability.logger import get_logger
from observability.server import start_metrics_server
from pipeline.runner import RetailRecommendationPipeline
from pipeline.conversational import ConversationalCLI
from rag.vector_store import ChromaVectorStore
from schemas.product import ProductSpec

logger = get_logger("cli_runner")


def seed_vector_store(vector_store: ChromaVectorStore, max_items: int = 500):
    """Seeds Chroma vector database from Amazon Fashion dataset."""
    loader = FashionDataLoader()
    df = loader.load_and_preprocess_products(sample_limit=max_items)
    if df.empty:
        return

    products = []
    for _, row in df.iterrows():
        try:
            p = ProductSpec(
                product_id=str(row["product_id"]),
                name=str(row["title"]),
                brand=str(row["brand"]),
                category=str(row["category_name"]),
                price_inr=float(row["price"]),
                list_price_inr=float(row.get("listPrice") or row["price"]),
                rating=float(row["rating"]),
                reviews_count=int(row["reviews_count"]),
                description=str(row.get("description") or ""),
                specs=row.get("specs") if isinstance(row.get("specs"), dict) else {},
                is_best_seller=bool(row.get("isBestSeller", False)),
                image_url=str(row.get("imgUrl") or ""),
                product_url=str(row.get("productURL") or ""),
            )
            products.append(p)
        except Exception:
            continue

    if products:
        vector_store.add_products(products)
        logger.info(f"Seeded Chroma vector database with {len(products)} products.")


def print_formatted_recommendation(rec):
    """Formats the recommendation in a clear explainable layout with image links and citations."""
    print("\n" + "=" * 76)
    print("       AMAZON FASHION AGENTIC RECOMMENDATION (EXPLAINABLE AI)")
    print("=" * 76)
    top = rec.top_recommendation
    print(f"\nTop Recommendation: {top.name}")
    print(f"Price: ₹{rec.price_inr:,.2f}")
    if top.rating > 0:
        print(f"Rating: {top.rating} ★ ({top.reviews_count} reviews)")
    if top.image_url:
        print(f"Image Link: {top.image_url}")
    if top.product_url:
        print(f"Catalog URL: {top.product_url}")

    print("\nWhy Selected (Evidence-Backed):")
    for evidence in rec.why_selected:
        check = "[✓]" if evidence.verified else "[!]"
        print(f"  {check} {evidence.criterion}: {evidence.claimed_value}")
        print(f"      Evidence: {evidence.source_chunk_or_spec}")

    if rec.comparisons:
        print("\nComparison with Alternatives:")
        for idx, alt in enumerate(rec.comparisons, start=1):
            diff_str = " | ".join(alt.key_differentiators) if alt.key_differentiators else "Comparable alternative"
            print(f"  {idx}. {alt.product_name}")
            print(f"     Price: ₹{alt.price_inr:,.2f} | Rating: {alt.rating}★ | Brand: {alt.brand}")
            if alt.image_url:
                print(f"     Image Link: {alt.image_url}")
            if alt.product_url:
                print(f"     Catalog URL: {alt.product_url}")
            print(f"     Key Differentiators: {diff_str}")
            print(f"     Tradeoff: {alt.relative_tradeoff}")

    if rec.citations:
        print("\nGrounded Citations & Verification Sources:")
        for c in rec.citations:
            url_str = f" -> {c.url}" if c.url else ""
            print(f"  [Citation] {c.source_type} (ASIN: {c.product_id}):")
            print(f"             {c.verification_snippet}{url_str}")

    print(f"\nFinal Verdict:\n  {rec.final_verdict}")
    print("\n" + "-" * 76)
    print(f"Cascading Route Path:  {rec.route_type.upper()} ({len(rec.executed_agents)} agent(s): {', '.join(rec.executed_agents)})")
    if rec.router_reason:
        print(f"Router Rationale:      {rec.router_reason}")
    print(f"Observability Trace ID: {rec.trace_id}")
    print(f"Execution Latency:      {rec.execution_time_ms:.1f} ms")
    print("=" * 76 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Amazon Fashion 5-Agent Retail Recommendation CLI")
    parser.add_argument(
        "--query",
        "-q",
        type=str,
        default=None,
        help="Natural language shopping query (e.g. 'casual cotton t-shirt under 500 inr for Men')",
    )
    parser.add_argument(
        "--interactive",
        "-i",
        action="store_true",
        help="Launch interactive conversational mode",
    )
    parser.add_argument(
        "--provider",
        type=str,
        choices=["mock", "ollama", "openai", "gemini", "google"],
        default=settings.llm_provider,
        help="LLM provider to use (default: mock)",
    )
    parser.add_argument(
        "--metrics-port",
        type=int,
        default=settings.metrics_port,
        help="Prometheus metrics port (default: 8001)",
    )
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Seed Chroma vector database with Amazon Fashion products",
    )
    parser.add_argument(
        "--image-path",
        type=str,
        default=None,
        help="Optional image path for visual intent extraction",
    )

    args = parser.parse_args()

    # 1. Prometheus Metrics Server
    if settings.enable_metrics_server:
        start_metrics_server(port=args.metrics_port)
        print(f"[*] Prometheus metrics exposed at http://localhost:{args.metrics_port}/metrics")

    # 2. Vector DB Check / Seed
    vs = ChromaVectorStore()
    if args.seed or vs.count_products() == 0:
        print("[*] Seeding Chroma vector database with Amazon Fashion catalog...")
        seed_vector_store(vector_store=vs, max_items=500)

    # 3. Mode selection
    if args.interactive or args.query is None:
        cli = ConversationalCLI(provider=args.provider)
        cli.start(initial_query=args.query)
        return

    # 4. Single-Shot Pipeline Execution
    print(f"[*] Initializing 5-agent LangGraph pipeline with LLM provider: '{args.provider}'...")
    llm = get_llm_client(provider=args.provider)
    pipeline = RetailRecommendationPipeline(llm_client=llm, vector_store=vs)

    print(f"[*] Executing pipeline for query:\n---\n{args.query}\n---")
    recommendation = pipeline.run(
        query=args.query,
        image_path=args.image_path,
    )
    print_formatted_recommendation(recommendation)


if __name__ == "__main__":
    main()
