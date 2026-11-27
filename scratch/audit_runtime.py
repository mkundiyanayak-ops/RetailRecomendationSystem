import sys
import os
sys.path.insert(0, os.path.abspath("."))
import json
import collections
import re
from models.data_loader import FashionDataLoader
import chromadb

def audit_runtime_data():
    print("--- Auditing FashionDataLoader(50000) ---")
    loader = FashionDataLoader()
    df = loader.load_and_preprocess_products(sample_limit=50000)
    print(f"Loaded DataFrame shape: {df.shape}")
    print(f"Columns: {list(df.columns)}")
    print(f"Categories distribution:")
    print(df["category_name"].value_counts())
    print(f"\nItem type distribution:")
    print(df["item_type"].value_counts())
    print(f"\nDepartment distribution:")
    print(df["department"].value_counts())
    
    # Check terms in df
    print("\nCheck target terms in 50k df:")
    for term in ["kurti", "kurta", "saree", "shoes", "sneakers", "socks", "dress", "watch", "handbag", "boots", "tuxedo", "kimono"]:
        count = df["title"].str.lower().str.contains(r"\b" + re.escape(term) + r"\b", regex=True).sum()
        print(f"  {term}: {count}")

    # Inspect images in df
    print("\nImage check in df:")
    missing_img = df["image_url"].isna() | (df["image_url"] == "")
    print(f"Missing images in 50k df: {missing_img.sum()}")
    print("Sample image URLs:")
    for url in df["image_url"].dropna().head(5):
        print(f"  {url}")

    # Inspect prices in df
    print("\nPrice check in df:")
    print(f"Price min: {df['price'].min()}, max: {df['price'].max()}, mean: {df['price'].mean()}")

    # Inspect ChromaDB 500 items
    print("\n--- Auditing ChromaDB 500 products ---")
    client = chromadb.PersistentClient(path="data/chroma_db")
    coll = client.get_collection("products")
    results = coll.get(include=["metadatas"])
    chroma_cats = collections.Counter()
    chroma_prices = []
    chroma_missing_img = 0
    chroma_term_counts = collections.Counter()
    for meta in results["metadatas"]:
        chroma_cats[meta.get("category", "Unknown")] += 1
        chroma_prices.append(meta.get("price_inr", 0))
        img = meta.get("image_url")
        if not img or not img.startswith("http"):
            chroma_missing_img += 1
        name = meta.get("name", "").lower()
        for term in ["kurti", "kurta", "saree", "shoes", "sneakers", "socks", "dress", "watch", "handbag", "boots"]:
            if re.search(r"\b" + re.escape(term) + r"\b", name):
                chroma_term_counts[term] += 1

    print(f"Chroma categories: {chroma_cats}")
    print(f"Chroma prices: min={min(chroma_prices)}, max={max(chroma_prices)}")
    print(f"Chroma missing images: {chroma_missing_img}")
    print(f"Chroma term counts: {chroma_term_counts}")

if __name__ == "__main__":
    audit_runtime_data()
