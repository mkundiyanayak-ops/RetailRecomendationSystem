import json
import collections
import re
import os

def audit_products():
    print("Auditing meta_Amazon_Fashion.jsonl...")
    total_records = 0
    unique_pids = set()
    missing_title = 0
    missing_description = 0
    missing_images = 0
    invalid_images = 0
    currencies = collections.Counter()
    price_types = collections.Counter()
    sample_prices = []
    category_counts = collections.Counter()
    main_cat_counts = collections.Counter()
    
    # Specific terms to search for
    term_counts = collections.Counter()
    target_terms = ["kurti", "kurta", "saree", "sari", "shoes", "sneakers", "socks", "dress", "watch", "handbag", "boots", "jeans", "t-shirt"]

    # Stream through meta_Amazon_Fashion.jsonl
    with open("data/meta_Amazon_Fashion.jsonl", "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            total_records += 1
            data = json.loads(line)
            pid = str(data.get("parent_asin") or "").strip()
            if pid:
                unique_pids.add(pid)
            title = str(data.get("title") or "").strip()
            if not title:
                missing_title += 1

            t_low = title.lower()
            for term in target_terms:
                if re.search(r"\b" + re.escape(term) + r"\b", t_low):
                    term_counts[term] += 1

            desc = data.get("description")
            if not desc or (isinstance(desc, list) and len(desc) == 0):
                missing_description += 1

            imgs = data.get("images")
            if not imgs or (isinstance(imgs, list) and len(imgs) == 0):
                missing_images += 1
            elif isinstance(imgs, list):
                # Check first image structure
                first_img = imgs[0]
                if isinstance(first_img, dict):
                    img_url = first_img.get("large") or first_img.get("thumb") or first_img.get("hi_res")
                    if not img_url or not str(img_url).startswith("http"):
                        invalid_images += 1
                elif isinstance(first_img, str):
                    if not first_img.startswith("http"):
                        invalid_images += 1

            cur = data.get("currency")
            currencies[str(cur)] += 1

            p = data.get("price")
            price_types[type(p).__name__] += 1
            if len(sample_prices) < 10 and p is not None:
                sample_prices.append((p, cur))

            main_c = data.get("main_category")
            main_cat_counts[str(main_c)] += 1

            raw_cats = data.get("categories")
            if isinstance(raw_cats, list) and raw_cats:
                for c in raw_cats:
                    category_counts[str(c)] += 1

            if total_records % 100000 == 0:
                print(f"Processed {total_records} records...")

    print(f"Total product records: {total_records}")
    print(f"Unique parent_asin: {len(unique_pids)}")
    print(f"Missing titles: {missing_title}")
    print(f"Missing descriptions: {missing_description}")
    print(f"Missing images: {missing_images}, Invalid image URLs: {invalid_images}")
    print(f"Currencies: {currencies}")
    print(f"Price types: {price_types}")
    print(f"Sample prices: {sample_prices}")
    print(f"Target term counts in titles: {term_counts}")
    print(f"Top 10 main categories: {main_cat_counts.most_common(10)}")
    print(f"Top 15 raw categories: {category_counts.most_common(15)}")
    return unique_pids

def audit_reviews(known_pids):
    print("\nAuditing Amazon_Fashion.jsonl...")
    total_reviews = 0
    matched_reviews = 0
    unmatched_reviews = 0
    sample_ratings = collections.Counter()
    
    with open("data/Amazon_Fashion.jsonl", "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            total_reviews += 1
            data = json.loads(line)
            pid = str(data.get("parent_asin") or "").strip()
            asin = str(data.get("asin") or "").strip()
            rating = data.get("rating")
            sample_ratings[str(rating)] += 1
            if pid in known_pids or asin in known_pids:
                matched_reviews += 1
            else:
                unmatched_reviews += 1

            if total_reviews % 200000 == 0:
                print(f"Processed {total_reviews} reviews...")

    print(f"Total reviews: {total_reviews}")
    print(f"Reviews mapped to known parent_asin: {matched_reviews} ({matched_reviews/total_reviews*100:.1f}%)")
    print(f"Reviews with unmapped asin: {unmatched_reviews}")
    print(f"Ratings distribution: {sample_ratings}")

if __name__ == "__main__":
    pids = audit_products()
    audit_reviews(pids)
