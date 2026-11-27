"""Data loader and preprocessing pipeline for Amazon Fashion catalog and reviews."""
import gzip
import json
import os
import re
from typing import Any, Dict, List, Optional
import pandas as pd
from config import settings
from observability.logger import get_logger

logger = get_logger("data_loader")


def _open_jsonl_file(file_path: str):
    """Helper to open plain .jsonl or .gz compressed files."""
    if file_path.endswith(".gz"):
        return gzip.open(file_path, "rt", encoding="utf-8", errors="replace")
    return open(file_path, "r", encoding="utf-8", errors="replace")


def _is_valid_image_url(url: Any) -> bool:
    """Verifies that an image URL is a real, non-placeholder web image."""
    if not isinstance(url, str) or not url.startswith("http"):
        return False
    u = url.lower()
    return not any(bad in u for bad in ["transparent-pixel", "no-img", "no_image", "placeholder.gif", "grey-pixel", "spacer.gif"])


def _infer_fashion_category(title: str, dept: str = "", raw_categories: Optional[List[str]] = None) -> str:
    """Infers a standardized fashion category from title and metadata."""
    t = title.lower()
    d = dept.lower()

    if raw_categories and isinstance(raw_categories, list):
        for c in raw_categories:
            if isinstance(c, str) and c.strip() and c.lower() not in ["amazon fashion", "clothing, shoes & jewelry"]:
                return c.strip()

    # 1. Accessories (Belts, Watches, Jewelry, Bags, Hats, Scarves, Suspenders, Ties) - Must precede garment check
    if re.search(r"\b(belt|belts|waistband|buckle|ratchet belt|leather belt)\b", t) and not re.search(r"\b(with\s+(?:a\s+)?belt|belted)\b", t):
        return "Fashion Accessories"
    if re.search(r"\b(hat|hats|cap|caps|beanie|scarf|scarves|sunglasses|gloves|tie|ties|necktie|bow tie|cufflinks|pocket square|suspender|suspenders|sporran|headband)\b", t):
        return "Fashion Accessories"
    if re.search(r"\b(costume|costumes|cosplay|fancy dress|dress[\s-]up|dressup|cloak|cape|halloween|masquerade)\b", t):
        return "Costumes & Novelty"
    if re.search(r"\b(necklace|bracelet|earring|earrings|ring|pendant|locket|watch|watches|smartwatch|wristwatch|jewelry|charm)\b", t):
        return "Jewelry & Watches"
    if re.search(r"\b(bag|bags|handbag|purse|tote|backpack|crossbody|wallet|clutch|luggage|suitcase)\b", t):
        return "Bags & Luggage"

    # 2. Footwear & Socks (handles dress shoes, dress socks, etc.)
    if re.search(r"\b(sock|socks|compression sleeve|tube sleeve|tube socks|crew socks|ankle socks|hosiery|stockings)\b", t):
        return "Socks & Hosiery"
    if re.search(r"\b(shoe|shoes|sneaker|sneakers|sandal|sandals|boot|boots|heel|heels|loafer|slippers|flip flop|footbed|thong|oxford|derby)\b", t):
        return "Shoes & Footwear"

    # 3. Outerwear & Jackets
    if re.search(r"\b(jacket|jackets|coat|coats|blazer|parka|windbreaker|vest|outerwear|shacket)\b", t):
        return "Outerwear & Jackets"

    # 4. Indian Ethnic & Traditional Wear / Kurta & Kurti
    if re.search(r"\b(kurta|kurtas|kurti|kurtis|kurtha|kurthas|anarkali|saree|sari|lehenga)\b", t):
        return "Women's Fashion"

    # 5. Tops & Shirts (handles dress shirts, button downs, etc.)
    if re.search(r"\b(dress\s+shi(?:rt)?|shirt|t-shirt|tee|blouse|top|tops|polo|tank top|sweater|cardigan|hoodie|sweatshirt|crewneck|button down)\b", t):
        return "Tops & Shirts"

    # 6. Bottoms (handles dress pants, slacks, etc.)
    if re.search(r"\b(pant|pants|leggings|trouser|trousers|jeans|palazzo|jogger|joggers|sweatpants|shorts|slacks|chinos)\b", t):
        return "Pants & Leggings"

    # 6. Underwear, Swimwear, & Athletic
    if re.search(r"\b(bra|bras|underwear|panties|boxer|boxers|briefs|lingerie|sleepwear|pajama|nightgown|robe)\b", t):
        return "Underwear & Sleepwear"
    if re.search(r"\b(swimsuit|bikini|bathing suit|swimwear|board shorts|swim trunks)\b", t):
        return "Swimwear"
    if re.search(r"\b(activewear|athletic|workout|gym|running|yoga|compression|moisture control)\b", t):
        return "Activewear & Athletic"

    # 7. Actual Dresses & Jumpsuits (strictly excluding dress shirts, dress pants, dress shoes, dress socks, dress belts, dress suspenders, dress ties)
    if (re.search(r"\b(dresses|gown|gowns|romper|jumpsuit|trapeze|maxi|sundress|frock|slip dress|shift dress|wrap dress|bodycon dress|cocktail dress)\b|\bdress\b(?!\s*(?:belt|shirt|shoe|boot|sock|watch|pant|trouser|suit|vest|buckle|clothes|outfit|suspender|tie|hat|shi|up\b))", t)
        and not re.search(r"\b(fancy dress|dress[\s-]up|semi[\s-]dress)\b", t)):
        return "Dresses & Jumpsuits"

    if "shoe" in d:
        return "Shoes & Footwear"
    if "women" in d:
        return "Women's Fashion"
    if "men" in d:
        return "Men's Fashion"
    if "boy" in d or "girl" in d or "child" in d or "baby" in d:
        return "Kids' Fashion"

    return "Apparel & Fashion"


def _infer_fashion_item_type(title: str, category: str = "") -> str:
    """Infers specific garment/apparel type from title with strict disambiguation."""
    t = title.lower()

    # 0. Sunglasses / Eyewear & Indian Kurta / Ethnic Wear (Check early so never misclassified as apparel or pants)
    if re.search(r"\b(sunglass|sunglasses|shades|eyewear|spectacles)\b", t):
        return "sunglasses"
    if re.search(r"\b(kurta|kurtas|kurti|kurtis|kurtha|kurthas|anarkali)\b", t):
        return "kurta"

    # 1. Accessories (Belts, Watches, Jewelry, Bags, Ties, Suspenders, Hats) - Check FIRST so "dress belt" or "dress watch" never becomes "dress"
    if re.search(r"\b(belt|belts|waistband|buckle|ratchet belt|leather belt)\b", t) and not re.search(r"\b(with\s+(?:a\s+)?belt|belted)\b", t):
        return "belt"
    if re.search(r"\b(tie|ties|necktie|bow tie|cufflinks|pocket square)\b", t):
        return "tie"
    if re.search(r"\b(suspender|suspenders)\b", t):
        return "suspenders"
    if re.search(r"\b(hat|hats|cap|caps|beanie|fedora|beret)\b", t):
        return "hat"
    if re.search(r"\b(costume|costumes|cosplay|fancy dress|dress[\s-]up|dressup|cloak|cape)\b", t):
        return "costume"
    if re.search(r"\b(watch|watches|smartwatch|wristwatch)\b", t):
        return "watch"
    if re.search(r"\b(earring|earrings|necklace|pendant|bracelet|ring|jewelry)\b", t):
        return "jewelry"
    if re.search(r"\b(bag|bags|handbag|backpack|tote|purse|wallet)\b", t):
        return "bag"

    # 2. Footwear & Socks - Check BEFORE dress so "dress shoes" or "dress socks" never becomes "dress"
    if re.search(r"\b(sock|socks|hosiery|compression sleeve|tube socks|stockings)\b", t):
        return "socks"
    if re.search(r"\b(sneakers|sneaker|running shoes|athletic shoes|tennis shoes)\b", t):
        return "sneakers"
    if re.search(r"\b(sandal|sandals|slides|flip flop|flip flops|thong sandals)\b", t):
        return "sandals"
    if re.search(r"\b(boots|boot|ankle boots)\b", t):
        return "boots"
    if re.search(r"\b(shoe|shoes|loafer|loafers|slippers|footwear|heels|pumps|oxford)\b", t):
        return "shoes"

    # 3. Undergarments, sleeveless undershirts, tanks
    if re.search(r"\b(tank top|tank tops|crop top|crop tops|tank|camisole|cami|a-shirt|a-shirts|undershirt|undershirts|sleeveless top)\b", t):
        return "tank"

    # 4. Nightwear and sleep shirts
    if re.search(r"\b(nightgown|nightgowns|sleepshirt|sleepshirts|pajama|pajamas|pj|nightwear|sleepwear|chemise|robe)\b", t):
        return "nightwear"

    # 5. T-Shirts, Tees, Graphic / Anime Tees
    if re.search(r"\b(t-shirt|t-shirts|tshirt|tshirts|t[\s-]shirt|t[\s-]shirts|tee|tees|graphic tee|crewneck tee|graphic shirt|anime)\b", t):
        return "t-shirt"

    # 6. Polos
    if re.search(r"\b(polo|polo shirt|polos)\b", t):
        return "polo"

    # 7. Hoodies and Sweaters
    if re.search(r"\b(hoodie|hoodies|sweatshirt|sweatshirts|pullover hoodie)\b", t):
        return "hoodie"
    if re.search(r"\b(sweater|sweaters|cardigan|cardigans|knitwear)\b", t):
        return "sweater"

    # 8. Outerwear and Blazers
    if re.search(r"\b(jacket|jackets|coat|coats|blazer|blazers|parka|windbreaker|vest|shacket)\b", t):
        return "jacket"

    # 9. Button down, dress shirts, formal shirts, blouses
    if re.search(r"\b(button down|button-down|dress shirt|dress\s+shi|oxford|collared|flannel|shirt|shirts|blouse|blouses)\b", t):
        return "shirt"

    # 10. Bottoms (handles dress pants, slacks, etc.)
    if re.search(r"\b(jeans|denim pants|denim)\b", t):
        return "jeans"
    if re.search(r"\b(palazzo|palazzos|wide leg pants)\b", t):
        return "palazzo"
    if re.search(r"\b(leggings|yoga pants|tights)\b", t):
        return "leggings"
    if re.search(r"\b(shorts|bermuda)\b", t):
        return "shorts"
    if re.search(r"\b(pants|pant|trousers|trouser|chinos|joggers|jogger|sweatpants|slacks)\b", t):
        return "pants"

    # 11. Dresses and Jumpsuits (strictly excluding dress shirts, dress pants, dress shoes, dress belts, dress socks, costumes)
    if (re.search(r"\b(dresses|gown|gowns|sundress|maxi dress|trapeze dress|frock|cocktail dress|shift dress|wrap dress|bodycon dress|slip dress)\b|\bdress\b(?!\s*(?:belt|shirt|shoe|boot|sock|watch|pant|trouser|suit|vest|buckle|suspender|tie|hat|shi|up\b))", t)
        and not re.search(r"\b(fancy dress|dress[\s-]up|semi[\s-]dress)\b", t)):
        return "dress"
    if re.search(r"\b(jumpsuit|jumpsuits|romper|rompers)\b", t):
        return "jumpsuit"

    # 12. Swimwear & Underwear
    if re.search(r"\b(swimsuit|bikini|swimwear|swim trunks)\b", t):
        return "swimwear"
    if re.search(r"\b(bra|panties|boxers|briefs|underwear|lingerie)\b", t):
        return "underwear"

    return "apparel"


def _estimate_fashion_price(title: str, category: str, pid: str) -> float:
    """Provides a realistic fallback price in INR (₹) when raw price is missing."""
    import hashlib
    t = (title or "").lower()
    cat = (category or "").lower()
    h = int(hashlib.md5(f"{pid}_{t}".encode("utf-8")).hexdigest()[:8], 16)
    r_factor = (h % 1000) / 1000.0

    if re.search(r"\b(sock|socks|hosiery|stockings|tights|compression sleeve|tube sleeve|calf sleeve)\b", t) or "socks" in cat:
        min_p, max_p = 299.0, 699.0
    elif re.search(r"\b(leather jacket|wool coat|parka|puffer coat|puffer jacket|winter coat|suit jacket|blazer)\b", t):
        min_p, max_p = 2499.0, 5999.0
    elif re.search(r"\b(jacket|jackets|coat|coats|windbreaker|gilet|vest|outerwear|bomber)\b", t) or "outerwear" in cat:
        min_p, max_p = 1499.0, 3999.0
    elif re.search(r"\b(boot|boots|hiking shoe|leather shoe|oxford|derby|combat boot|chelsea boot)\b", t):
        min_p, max_p = 1699.0, 4499.0
    elif re.search(r"\b(sneaker|sneakers|running shoe|tennis shoe|athletic shoe|trainer)\b", t):
        min_p, max_p = 1299.0, 3499.0
    elif re.search(r"\b(sandal|sandals|flip flop|flip flops|slippers|slides|clog|thong sandal)\b", t):
        min_p, max_p = 499.0, 1499.0
    elif re.search(r"\b(shoe|shoes|heel|heels|loafer|loafers|flat|flats|pump|pumps)\b", t) or "footwear" in cat or "shoes" in cat:
        min_p, max_p = 999.0, 2499.0
    elif re.search(r"\b(gown|gowns|evening dress|prom dress|formal dress|wedding dress)\b", t):
        min_p, max_p = 1999.0, 4999.0
    elif re.search(r"\b(dress|dresses|romper|jumpsuit|trapeze dress|maxi dress|sundress|skirt)\b", t) or "dresses" in cat:
        min_p, max_p = 799.0, 2299.0
    elif re.search(r"\b(jeans|denim pants|trousers|chinos|cargo pants|overalls|slacks)\b", t):
        min_p, max_p = 899.0, 2499.0
    elif re.search(r"\b(leggings|yoga pants|jogger|joggers|sweatpants|shorts|palazzo)\b", t) or "pants" in cat:
        min_p, max_p = 599.0, 1499.0
    elif re.search(r"\b(hoodie|hoodies|sweater|sweaters|cardigan|sweatshirt|pullover)\b", t):
        min_p, max_p = 799.0, 2199.0
    elif re.search(r"\b(polo|button down|blouse|dress shirt|flannel)\b", t):
        min_p, max_p = 699.0, 1799.0
    elif re.search(r"\b(shirt|t-shirt|tee|tees|tank top|crop top|undershirt|graphic tee)\b", t) or "tops" in cat:
        min_p, max_p = 399.0, 999.0
    elif re.search(r"\b(pajama|pajamas|nightgown|robe|sleepwear|lounge set)\b", t):
        min_p, max_p = 699.0, 1699.0
    elif re.search(r"\b(watch|watches|smartwatch)\b", t):
        min_p, max_p = 1499.0, 5999.0
    elif re.search(r"\b(necklace|pendant|earring|earrings|bracelet|jewelry)\b", t) or "jewelry" in cat:
        min_p, max_p = 399.0, 1499.0
    elif re.search(r"\b(backpack|handbag|tote bag|shoulder bag|crossbody|wallet)\b", t) or "bags" in cat:
        min_p, max_p = 799.0, 2499.0
    else:
        min_p, max_p = 599.0, 1499.0

    base_price = min_p + (max_p - min_p) * r_factor
    price_points = [499.0, 599.0, 699.0, 799.0, 899.0, 999.0, 1199.0, 1499.0, 1999.0, 2499.0]
    # Snap to nearest realistic e-commerce price ending in 99
    base_int = int(base_price // 100) * 100 + 99.0
    return float(max(min_p, min(base_int, max_p)))


class FashionDataLoader:
    """Loads, cleans, and standardizes Amazon Fashion products and customer reviews."""
    _reviews_cache: Dict[str, List[Dict[str, Any]]] = {}
    _empty_asins: set = set()
    _disk_cache_loaded: bool = False

    def __init__(
        self,
        products_path: Optional[str] = None,
        reviews_path: Optional[str] = None,
    ):
        self.products_path = products_path or settings.fashion_products_path
        self.reviews_path = reviews_path or settings.fashion_reviews_path
        self.disk_cache_path = os.path.join(settings.seed_data_dir, "reviews_cache.json")
        self._load_disk_cache()

    @classmethod
    def _load_disk_cache(cls):
        """Loads cached reviews from disk if available."""
        if cls._disk_cache_loaded:
            return
        cls._disk_cache_loaded = True
        cache_path = os.path.join(settings.seed_data_dir, "reviews_cache.json")
        if os.path.exists(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    cls._reviews_cache.update(data.get("reviews", {}))
                    cls._empty_asins.update(data.get("empty_asins", []))
                    logger.info(f"Loaded {len(cls._reviews_cache)} cached review mappings from disk.")
            except Exception as e:
                logger.warning(f"Could not load review cache from disk: {e}")

    @classmethod
    def _save_disk_cache(cls):
        """Persists cached reviews to disk."""
        cache_path = os.path.join(settings.seed_data_dir, "reviews_cache.json")
        try:
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump({
                    "reviews": cls._reviews_cache,
                    "empty_asins": list(cls._empty_asins),
                }, f, indent=2)
        except Exception as e:
            logger.debug(f"Could not save review cache to disk: {e}")

    def _resolve_existing_path(self, primary_path: str, fallback_gz_name: str) -> Optional[str]:
        """Resolves file path checking plain .jsonl and compressed .gz variants."""
        if os.path.exists(primary_path):
            return primary_path

        # Check .gz variant of same name
        gz_variant = primary_path + ".gz"
        if os.path.exists(gz_variant):
            return gz_variant

        # Check fallback directories
        parent = os.path.dirname(primary_path)
        base = os.path.basename(primary_path)
        candidates = [
            os.path.join(parent, fallback_gz_name),
            os.path.join(parent, "..", fallback_gz_name),
            os.path.join(parent, "..", "data", base),
            os.path.join(parent, "..", "data", "fashion", fallback_gz_name),
            os.path.join(parent, "..", "data", "fashion", "fdata", base),
        ]
        for c in candidates:
            if os.path.exists(c):
                return c
        return None

    def load_and_preprocess_products(
        self,
        sample_limit: Optional[int] = 50000,
    ) -> pd.DataFrame:
        """Loads and cleans Amazon Fashion product catalog with balanced category coverage."""
        resolved_path = self._resolve_existing_path(self.products_path, "meta_Amazon_Fashion.jsonl.gz")
        if not resolved_path:
            logger.warning(f"Fashion products file not found at {self.products_path}")
            return pd.DataFrame()

        logger.info(f"Loading Amazon Fashion products from {resolved_path} (limit: {sample_limit})...")
        products_list: List[Dict[str, Any]] = []

        with _open_jsonl_file(resolved_path) as f:
            for i, line in enumerate(f):
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    pid = str(data.get("parent_asin") or "").strip()
                    title = str(data.get("title") or "").strip()

                    if not pid or not title:
                        continue

                    brand = str(data.get("store") or "").strip()
                    if not brand or brand.lower() in ["unknown", "generic", "none"]:
                        brand = "Amazon Fashion"

                    main_cat = str(data.get("main_category") or "AMAZON FASHION").strip()
                    raw_categories = data.get("categories", [])
                    details = data.get("details") or {}
                    if not isinstance(details, dict):
                        details = {}

                    raw_dept = str(details.get("Department") or "").strip().lower()
                    t_low = title.lower()

                    # Standardize department strictly (never mix Men with Women)
                    is_female = bool(
                        re.search(r"\b(women|womens|women's|ladies|lady|female)\b", raw_dept)
                        or re.search(r"\b(women|womens|women's|ladies|lady)\b", t_low)
                    )
                    is_male = bool(
                        re.search(r"\b(men|mens|men's|gentlemen|gentleman|male)\b", raw_dept)
                        or re.search(r"\b(men|mens|men's|gentlemen|gentleman)\b", t_low)
                    )
                    is_kids = bool(
                        re.search(r"\b(kids|children|baby|toddler|infant|boy|boys|girl|girls)\b", raw_dept)
                        or re.search(r"\b(toddler|infant|baby|kids|girls'|boys')\b", t_low)
                    )

                    if is_kids:
                        department = "Kids"
                    elif is_female and not is_male:
                        department = "Women"
                    elif is_male and not is_female:
                        department = "Men"
                    elif "unisex" in raw_dept or "unisex" in t_low:
                        department = "Unisex"
                    elif is_female and is_male:
                        department = "Unisex"
                    elif raw_dept:
                        department = raw_dept.capitalize()
                    else:
                        department = "All Fashion"

                    category_name = _infer_fashion_category(title, department, raw_categories)
                    item_type = _infer_fashion_item_type(title, category_name)

                    # Ratings & Reviews
                    stars = float(data.get("average_rating") or 0.0)
                    reviews_cnt = int(data.get("rating_number") or 0)

                    # Price
                    raw_price = data.get("price")
                    price_val = None
                    if raw_price is not None:
                        try:
                            price_val = float(str(raw_price).replace("$", "").replace(",", "").strip())
                        except (ValueError, TypeError):
                            price_val = None

                    if price_val is None or price_val <= 0:
                        price_val = _estimate_fashion_price(title, category_name, pid)

                    list_price = round(price_val * 1.25, 2)
                    is_best_seller = (stars >= 4.3 and reviews_cnt >= 25) or (reviews_cnt >= 150)
                    bought_last_month = min(int(reviews_cnt * 0.15) if reviews_cnt > 0 else 5, 1200)

                    # Image URL extraction (filter out transparent-pixel and placeholders)
                    images = data.get("images") or []
                    img_url = ""
                    if images and isinstance(images, list):
                        for img_obj in images:
                            if isinstance(img_obj, dict):
                                candidate_url = img_obj.get("hi_res") or img_obj.get("large") or img_obj.get("thumb") or ""
                                if _is_valid_image_url(candidate_url):
                                    img_url = candidate_url
                                    break
                            elif isinstance(img_obj, str) and _is_valid_image_url(img_obj):
                                img_url = img_obj
                                break

                    prod_url = f"https://www.amazon.com/dp/{pid}"

                    # Features and Specs
                    features_list = data.get("features") or []
                    features_str = " | ".join(features_list) if isinstance(features_list, list) else str(features_list)

                    desc_list = data.get("description") or []
                    desc_str = " ".join(desc_list) if isinstance(desc_list, list) else str(desc_list)
                    full_desc = f"{title}. {features_str} {desc_str}".strip()

                    specs = {
                        "department": department,
                        "brand": brand,
                        "category": category_name,
                        "material": details.get("Fabric Type") or details.get("Material") or "Cotton/Polyester Blend",
                        "closure": details.get("Closure Type") or ("Pull On" if "pull on" in features_str.lower() else "Standard"),
                        "care_instructions": details.get("Care Instructions") or ("Machine Wash" if "machine wash" in features_str.lower() else "Hand Wash"),
                        "item_model_number": details.get("Item model number") or pid,
                        "country_of_origin": details.get("Country of Origin") or "Imported",
                        "package_dimensions": details.get("Package Dimensions") or "Standard Retail Packaging",
                    }

                    products_list.append({
                        "product_id": pid,
                        "asin": pid,
                        "title": title,
                        "product_name": title,
                        "brand": brand,
                        "main_category": main_cat,
                        "category_name": category_name,
                        "item_type": item_type,
                        "department": department,
                        "stars": stars,
                        "rating": stars,
                        "reviews": reviews_cnt,
                        "reviews_count": reviews_cnt,
                        "price": price_val,
                        "listPrice": list_price,
                        "isBestSeller": is_best_seller,
                        "boughtInLastMonth": bought_last_month,
                        "imgUrl": img_url,
                        "image_url": img_url,
                        "productURL": prod_url,
                        "product_url": prod_url,
                        "features": features_list,
                        "specs": specs,
                        "description": full_desc,
                    })

                    if sample_limit and len(products_list) >= sample_limit:
                        break

                except Exception as e:
                    continue

        df = pd.DataFrame(products_list)
        logger.info(f"Preprocessed {len(df):,} Amazon Fashion products across {df['category_name'].nunique() if not df.empty else 0} categories.")
        return df

    def stream_reviews_for_asin(self, asin: str, max_reviews: int = 5) -> List[Dict[str, Any]]:
        """Extracts customer reviews for a target ASIN from the Amazon Fashion reviews dataset with caching."""
        if not asin:
            return []
        if asin in self._reviews_cache:
            return self._reviews_cache[asin][:max_reviews]
        if asin in self._empty_asins:
            return []

        resolved_reviews = self._resolve_existing_path(self.reviews_path, "Amazon_Fashion.jsonl.gz")
        if not resolved_reviews:
            return []

        reviews: List[Dict[str, Any]] = []
        try:
            with _open_jsonl_file(resolved_reviews) as f:
                for line_idx, line in enumerate(f):
                    if line_idx > 150000 and len(reviews) > 0:
                        break
                    if line_idx > 300000:
                        break
                    line = line.strip()
                    if not line:
                        continue
                    if asin in line:
                        try:
                            item = json.loads(line)
                            if item.get("parent_asin") == asin or item.get("asin") == asin:
                                reviews.append({
                                    "review_id": f"rev_{len(reviews)+1}_{asin}",
                                    "product_id": asin,
                                    "rating": float(item.get("rating") or 5.0),
                                    "title": str(item.get("title") or ""),
                                    "text": str(item.get("text") or ""),
                                    "username": str(item.get("user_id") or "Amazon Customer"),
                                    "helpful_votes": int(item.get("helpful_vote") or 0),
                                    "verified_purchase": bool(item.get("verified_purchase", True)),
                                })
                                if len(reviews) >= max_reviews:
                                    break
                        except Exception:
                            continue
        except Exception as e:
            logger.warning(f"Error streaming reviews for {asin}: {e}")

        if reviews:
            self._reviews_cache[asin] = reviews
        else:
            self._empty_asins.add(asin)

        # Periodically persist newly discovered reviews to disk cache
        if len(self._reviews_cache) % 5 == 0 or len(self._empty_asins) % 10 == 0:
            self._save_disk_cache()

        return reviews
