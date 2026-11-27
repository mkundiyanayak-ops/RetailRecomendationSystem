"""Real Amazon Fashion Recommendation Engine with TF-IDF indexing and multi-factor ranking."""
import re
import time
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from models.data_loader import FashionDataLoader
from observability.logger import get_logger
from schemas.intent import (
    USD_TO_INR_RATE,
    detect_non_fashion_query,
    extract_budget_and_currency,
    extract_budget_from_query,
    extract_color_from_query,
    extract_department_from_query,
    extract_item_type_from_query,
)

logger = get_logger("recommendation_core")
_global_engine_instance = None

APPAREL_ITEM_TYPES = {
    "kurta", "kurti", "saree", "shirt", "t-shirt", "dress", "pants", "jeans",
    "palazzo", "leggings", "shorts", "jacket", "sweater", "hoodie", "polo",
    "tank", "jumpsuit", "swimwear", "underwear", "nightwear"
}


class RecommendationEngine:
    """TF-IDF grounded recommendation engine for Amazon Fashion dataset."""

    def __init__(self, sample_limit: Optional[int] = 50000):
        self.sample_limit = sample_limit
        self.loader = FashionDataLoader()
        self.products_df: pd.DataFrame = pd.DataFrame()
        self.tfidf_vectorizer: Optional[TfidfVectorizer] = None
        self.tfidf_matrix = None
        self.last_no_results_info: Optional[Dict[str, Any]] = None
        self.last_dept_adapted_notice: Optional[str] = None
        self._fit()

    def _fit(self):
        """Loads and precomputes trained TF-IDF index on Amazon Fashion product catalog."""
        self.products_df = self.loader.load_and_preprocess_products(sample_limit=self.sample_limit)
        if self.products_df.empty:
            logger.warning("Products dataframe is empty. Recommendation engine initialized without data.")
            return

        logger.info(f"Training and Fitting TF-IDF Vectorizer on {len(self.products_df):,} Amazon Fashion product documents...")

        # Feature enrichment: extract fabric materials and style tags to strengthen vector representation
        item_types = self.products_df["item_type"].fillna("") if "item_type" in self.products_df.columns else ""
        titles = self.products_df["title"].fillna("")
        
        # Extract materials from title
        materials = titles.str.extract(r"\b(cotton|linen|silk|wool|denim|leather|polyester|fleece|cashmere|chiffon|velvet|corduroy)\b", flags=re.IGNORECASE)[0].fillna("")
        # Extract styles/occasions from title
        styles = titles.str.extract(r"\b(formal|office|business|casual|athletic|workout|button down|dress shirt|oxford|collared|slim fit|classic fit)\b", flags=re.IGNORECASE)[0].fillna("")

        corpus = (
            titles + " " +
            titles + " " +
            titles + " " +
            item_types + " " +
            item_types + " " +
            materials + " " +
            styles + " " +
            self.products_df["brand"].fillna("") + " " +
            self.products_df["category_name"].fillna("") + " " +
            self.products_df["department"].fillna("")
        ).tolist()

        self.tfidf_vectorizer = TfidfVectorizer(
            stop_words="english",
            max_features=35000,
            ngram_range=(1, 2),
            sublinear_tf=True,
        )
        self.tfidf_matrix = self.tfidf_vectorizer.fit_transform(corpus)
        logger.info("RecommendationEngine model training and indexing complete.")

    def recommend(
        self,
        category: Optional[str] = None,
        department: Optional[str] = None,
        budget: Optional[float] = None,
        brand: Optional[str] = None,
        purpose: Optional[str] = None,
        query_text: Optional[str] = None,
        top_k: int = 5,
        currency_ratio: float = 1.0,
        color: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieves and ranks top matching Amazon Fashion products grounded in catalog metadata."""
        self.last_no_results_info = None
        self.last_dept_adapted_notice = None

        if self.products_df.empty or self.tfidf_matrix is None or self.tfidf_vectorizer is None:
            return []

        # 0. Extract query signals if query_text is provided
        q_str = query_text or ""
        if q_str:
            q_str = re.sub(r"\bsum+er\b", "summer", q_str, flags=re.IGNORECASE)
            q_str = re.sub(r"\bblet\b", "belt", q_str, flags=re.IGNORECASE)
            q_str = re.sub(r"\bdresss+\b", "dress", q_str, flags=re.IGNORECASE)
            q_str = re.sub(r"\bkurtha(s?)\b", r"kurta\1", q_str, flags=re.IGNORECASE)

        # Check non-fashion query (Case A: Category unavailable)
        non_f_kw = detect_non_fashion_query(q_str)
        if non_f_kw:
            self.last_no_results_info = {
                "reason": "category_unavailable",
                "message": f"I couldn't find any {non_f_kw} in the available Amazon Fashion catalog. Try searching for fashion apparel, footwear, or accessories.",
                "unmatched": [non_f_kw],
                "suggestions": ["Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear", "Pants & Leggings", "Socks & Hosiery", "Jewelry & Watches", "Bags & Luggage"],
            }
            logger.info(f"Non-fashion query detected ('{non_f_kw}'). Returning structured category_unavailable response.")
            return []

        req_item_type = extract_item_type_from_query(q_str) if q_str else None
        req_dept = department or (extract_department_from_query(q_str) if q_str else None)
        raw_b, b_curr, norm_inr = extract_budget_and_currency(q_str) if q_str else (None, None, None)
        req_budget = budget if (budget is not None and budget > 0) else raw_b
        req_color = (color or (extract_color_from_query(q_str) if q_str else None) or "").lower()

        # Handle currency normalization
        if b_curr == "USD" or (req_budget is not None and req_budget <= 100.0 and any(s in q_str.lower() for s in ["$", "usd", "dollar"])):
            effective_budget = req_budget * USD_TO_INR_RATE
            budget_display = f"${req_budget:.2f} (~₹{effective_budget:,.2f})"
        elif req_budget is not None:
            effective_budget = req_budget * currency_ratio
            budget_display = f"₹{req_budget:.2f}"
        else:
            effective_budget = None
            budget_display = None

        # Check if requested category is completely missing from catalog
        if category and category.lower() not in ["apparel & fashion", "all fashion", "clothing, shoes & jewelry"]:
            cat_lower = category.lower()
            cat_count = self.products_df["category_name"].str.lower().str.contains(cat_lower, na=False, regex=False).sum()
            if cat_count == 0:
                self.last_no_results_info = {
                    "reason": "category_unavailable",
                    "message": f"I couldn't find any products in the '{category}' category within the available catalog. Try searching for another product category.",
                    "unmatched": [category],
                    "suggestions": ["Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear", "Pants & Leggings", "Socks & Hosiery"],
                }
                logger.info(f"Requested category '{category}' not present in catalog. Returning category_unavailable.")
                return []

        # Check if requested item_type is unavailable in the catalog (Case B: No matching product)
        if req_item_type:
            item_match_count = (
                (self.products_df["item_type"] == req_item_type) |
                (self.products_df["title"].str.lower().str.contains(r"\b" + re.escape(req_item_type) + r"\b", regex=True))
            ).sum()
            if item_match_count == 0:
                self.last_no_results_info = {
                    "reason": "product_not_found",
                    "message": f"I couldn't find any {req_item_type}s in the available product catalog. Try searching for another product category.",
                    "unmatched": [req_item_type],
                    "suggestions": ["Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear", "Pants & Leggings", "Socks & Hosiery"],
                }
                logger.info(f"Requested item_type '{req_item_type}' absent from catalog (count=0). Returning product_not_found.")
                return []

        dept_adapted_notice = None
        self.last_dept_adapted_notice = None

        combined_text = f"{q_str} {purpose or ''}".lower()

        # Material detection (e.g. cotton, linen, silk, wool)
        mat_match = re.search(r"\b(cotton|linen|silk|wool|denim|leather|polyester|fleece|cashmere|chiffon|velvet|corduroy)\b", combined_text)
        req_material = mat_match.group(1).lower() if mat_match else None

        # Occasion detection (Office/Formal vs Casual/Athletic)
        is_office_or_formal = bool(re.search(r"\b(office|work|formal|business|interview|corporate|executive|professional|dress shirt)\b", combined_text))
        is_shirt_request = bool(req_item_type == "shirt")

        # 1. Compute Semantic / Keyword Relevance
        search_terms = []
        if q_str:
            search_terms.append(q_str)
        if req_item_type:
            search_terms.append(req_item_type)
            if req_item_type == "kurta":
                search_terms.extend(["kurta", "kurti", "tunic", "ethnic"])
        if req_color:
            search_terms.append(req_color)
        if req_material:
            search_terms.append(req_material)
        if category and category.lower() not in ["apparel & fashion", "all fashion"]:
            search_terms.append(category)
        elif req_item_type == "dress":
            search_terms.append("Dresses & Jumpsuits")
        if req_dept and req_dept.lower() not in ["all fashion", "unisex"]:
            search_terms.append(req_dept)
        if purpose:
            search_terms.append(purpose)
        if brand:
            search_terms.append(brand)

        search_query = " ".join(search_terms) if search_terms else "fashion apparel clothing"
        query_vec = self.tfidf_vectorizer.transform([search_query])
        sim_scores = cosine_similarity(query_vec, self.tfidf_matrix).flatten()

        # 2. Build Multi-Factor Filter Mask
        mask = pd.Series(True, index=self.products_df.index)

        # Strict Garment / Category Filter:
        if req_item_type in ["shoes", "sneakers", "boots", "sandals"]:
            shoe_mask = (
                (self.products_df["category_name"] == "Shoes & Footwear") |
                (self.products_df["item_type"].isin(["shoes", "sneakers", "boots", "sandals"])) |
                (self.products_df["title"].str.lower().str.contains(r"\b(?:shoes?|sneakers?|boots?|sandals?|footwear|loafers?|oxfords?|pumps?|heels?|slippers?)\b", regex=True))
            )
            # Strictly purge socks and clothing
            shoe_mask = shoe_mask & (~self.products_df["category_name"].isin(["Socks & Hosiery"])) & (~self.products_df["item_type"].isin(["socks"])) & (~self.products_df["title"].str.lower().str.contains(r"\b(?:sock|socks|compression sleeve|tube socks)\b", regex=True))
            mask = mask & shoe_mask
        elif req_item_type == "socks":
            sock_mask = (
                (self.products_df["category_name"] == "Socks & Hosiery") |
                (self.products_df["item_type"] == "socks") |
                (self.products_df["title"].str.lower().str.contains(r"\b(?:sock|socks|compression sleeve|tube socks|crew socks|ankle socks|hosiery)\b", regex=True))
            )
            # Strictly purge shoes
            sock_mask = sock_mask & (~self.products_df["category_name"].isin(["Shoes & Footwear"])) & (~self.products_df["item_type"].isin(["shoes", "sneakers", "boots", "sandals"]))
            mask = mask & sock_mask
        elif req_item_type == "watch":
            watch_mask = (
                (self.products_df["item_type"] == "watch") |
                (self.products_df["title"].str.lower().str.contains(r"\b(?:watch|watches|smartwatch|wristwatch)\b", regex=True))
            )
            mask = mask & watch_mask
        elif req_item_type == "ring":
            ring_mask = (
                (self.products_df["item_type"] == "ring") |
                (self.products_df["title"].str.lower().str.contains(r"\b(?:ring|rings|wedding band|wedding bands|stackable ring|stackable rings|band ring|band rings)\b", regex=True))
            )
            # Strictly exclude earrings, necklaces, bracelets, watches
            ring_mask = ring_mask & (~self.products_df["item_type"].isin(["earrings", "necklace", "bracelet", "watch"])) & (~self.products_df["title"].str.lower().str.contains(r"\b(?:earring|earrings|studs?|necklace|necklaces|choker|pendant|bracelet|bracelets|bangle|bangles|watch|watches)\b", regex=True))
            if (mask & ring_mask).sum() > 0:
                mask = mask & ring_mask
            else:
                self.last_no_results_info = {
                    "reason": "product_not_found",
                    "message": "I couldn't find any verified rings matching your constraints in the catalog.",
                    "unmatched": ["ring"],
                    "suggestions": ["Jewelry & Watches", "Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear"],
                }
                logger.info("Requested ring search matched 0 products with active filters. Returning product_not_found.")
                return []
        elif req_item_type == "earrings":
            earrings_mask = (
                (self.products_df["item_type"] == "earrings") |
                (self.products_df["title"].str.lower().str.contains(r"\b(?:earring|earrings|studs?|hoop earrings?|dangle earrings?)\b", regex=True))
            )
            earrings_mask = earrings_mask & (~self.products_df["item_type"].isin(["ring", "necklace", "bracelet", "watch"])) & (~self.products_df["title"].str.lower().str.contains(r"\b(?:ring|rings|necklace|necklaces|bracelet|bracelets|watch|watches)\b", regex=True))
            if (mask & earrings_mask).sum() > 0:
                mask = mask & earrings_mask
            else:
                self.last_no_results_info = {
                    "reason": "product_not_found",
                    "message": "I couldn't find any verified earrings matching your constraints in the catalog.",
                    "unmatched": ["earrings"],
                    "suggestions": ["Jewelry & Watches", "Tops & Shirts", "Dresses & Jumpsuits"],
                }
                return []
        elif req_item_type == "necklace":
            necklace_mask = (
                (self.products_df["item_type"] == "necklace") |
                (self.products_df["title"].str.lower().str.contains(r"\b(?:necklace|necklaces|choker|chokers|pendant|pendants|chain|chains)\b", regex=True))
            )
            necklace_mask = necklace_mask & (~self.products_df["item_type"].isin(["ring", "earrings", "bracelet", "watch"])) & (~self.products_df["title"].str.lower().str.contains(r"\b(?:ring|rings|earring|earrings|bracelet|bracelets|watch|watches)\b", regex=True))
            if (mask & necklace_mask).sum() > 0:
                mask = mask & necklace_mask
            else:
                self.last_no_results_info = {
                    "reason": "product_not_found",
                    "message": "I couldn't find any verified necklaces matching your constraints in the catalog.",
                    "unmatched": ["necklace"],
                    "suggestions": ["Jewelry & Watches", "Tops & Shirts", "Dresses & Jumpsuits"],
                }
                return []
        elif req_item_type in ["bag", "handbag"]:
            bag_mask = (
                (self.products_df["category_name"] == "Bags & Luggage") |
                (self.products_df["item_type"] == "bag") |
                (self.products_df["title"].str.lower().str.contains(r"\b(?:bag|bags|handbag|backpack|tote|purse|wallet)\b", regex=True))
            )
            mask = mask & bag_mask
        elif is_shirt_request and "item_type" in self.products_df.columns:
            shirt_mask = (
                (self.products_df["item_type"] == "shirt") &
                (~self.products_df["item_type"].isin(["t-shirt", "tank", "nightwear", "underwear"])) &
                (~self.products_df["title"].str.lower().str.contains(
                    r"\b(?:t-shirt|t-shirts|tshirt|tshirts|t[\s-]shirt|t[\s-]shirts|tee|tees|graphic tee|tank top|tank|a-shirt|undershirt|nightgown|sleepshirt|pajama|crop top)\b",
                    regex=True
                ))
            )
            mask = mask & shirt_mask
        elif req_item_type and "item_type" in self.products_df.columns:
            if req_item_type == "kurta":
                item_mask = (
                    (self.products_df["item_type"] == "kurta") |
                    (self.products_df["title"].str.lower().str.contains(r"\b(kurta|kurti|kurtha|kurtas|kurtis|kurthas|anarkali)\b", regex=True))
                )
            elif req_item_type == "kurti":
                item_mask = self.products_df["title"].str.lower().str.contains(r"\b(kurti|kurtis)\b", regex=True)
            elif req_item_type == "saree":
                item_mask = self.products_df["title"].str.lower().str.contains(r"\b(saree|sari|sarees|saris)\b", regex=True)
            else:
                item_mask = (
                    (self.products_df["item_type"] == req_item_type) |
                    (self.products_df["title"].str.lower().str.contains(r"\b" + re.escape(req_item_type) + r"\b", regex=True))
                )
            mask = mask & item_mask

        # Category Mask if provided and not broad
        if category and category.lower() not in ["apparel & fashion", "all fashion", "clothing, shoes & jewelry"]:
            cat_mask = self.products_df["category_name"].str.lower().str.contains(category.lower(), na=False, regex=False)
            if (mask & cat_mask).sum() > 0:
                mask = mask & cat_mask
            else:
                self.last_no_results_info = {
                    "reason": "category_unavailable",
                    "message": f"No products found in the '{category}' category matching your constraints.",
                    "unmatched": [f"Category: {category}"],
                    "suggestions": ["Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear", "Pants & Leggings", "Socks & Hosiery", "Jewelry & Watches", "Bags & Luggage"],
                }
                logger.info(f"Requested category '{category}' matched 0 products with active filters. Returning category_unavailable.")
                return []

        # Department Filter: Strict Separation
        if req_dept and req_dept.lower() not in ["all fashion", "unisex"]:
            dept_lower = req_dept.lower()
            if dept_lower == "men":
                dept_mask = (
                    self.products_df["department"].isin(["Men", "Unisex", "All Fashion"]) &
                    (~self.products_df["department"].isin(["Women", "Kids"])) &
                    (~self.products_df["title"].str.lower().str.contains(r"\b(?:women|womens|women's|ladies|lady|girls|girl)\b", regex=True))
                )
            elif dept_lower == "women":
                dept_mask = (
                    self.products_df["department"].isin(["Women", "Unisex", "All Fashion"]) &
                    (~self.products_df["department"].isin(["Men", "Kids"])) &
                    (~self.products_df["title"].str.lower().str.contains(r"\b(?:men|mens|men's|gentlemen|gentleman|boys|boy)\b", regex=True))
                )
            elif dept_lower == "kids":
                dept_mask = (
                    self.products_df["department"].isin(["Kids"]) |
                    self.products_df["title"].str.lower().str.contains(r"\b(?:kid|kids|boy|boys|girl|girls|child|children|toddler|baby|infant)\b", regex=True)
                )
            else:
                dept_mask = self.products_df["department"].str.lower() == dept_lower

            if (mask & dept_mask).sum() > 0:
                mask = mask & dept_mask
            elif mask.sum() > 0:
                # Department has no matching items
                self.last_no_results_info = {
                    "reason": "product_not_found",
                    "message": f"No {req_item_type or 'matching products'} found in the {req_dept} department. Check other departments or remove department constraints.",
                    "unmatched": [f"Department: {req_dept}"],
                    "suggestions": ["Women", "Men", "Unisex"],
                }
                return []

        # Check if any items match garment and department before budget
        if mask.sum() == 0:
            self.last_no_results_info = {
                "reason": "product_not_found",
                "message": f"I couldn't find any {req_item_type or category or 'matching products'} in the available catalog.",
                "unmatched": [req_item_type or category],
                "suggestions": ["Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear", "Pants & Leggings", "Socks & Hosiery"],
            }
            return []

        # Material Filter
        if req_material:
            mat_mask = self.products_df["title"].str.lower().str.contains(r"\b" + re.escape(req_material) + r"\b", regex=True)
            if (mask & mat_mask).sum() > 0:
                mask = mask & mat_mask
            else:
                self.last_no_results_info = {
                    "reason": "attribute_mismatch",
                    "message": f"No verified {req_item_type or category or 'products'} in the catalog satisfy your requested material '{req_material}'. Try searching without this material constraint.",
                    "unmatched": [f"Material: {req_material}"],
                    "suggestions": ["Cotton", "Polyester", "Denim", "Leather"],
                }
                return []

        # Budget Filter & Budget Mismatch (Case C)
        if effective_budget is not None and effective_budget > 0:
            budget_mask = self.products_df["price"] <= (effective_budget * 1.05)
            if (mask & budget_mask).sum() > 0:
                mask = mask & budget_mask
            else:
                min_price = float(self.products_df[mask]["price"].min())
                self.last_no_results_info = {
                    "reason": "budget_mismatch",
                    "message": f"No matching products were found within your budget of {budget_display}. The lowest priced verified {req_item_type or category or 'option'} in our catalog starts at ₹{min_price:,.2f}.",
                    "unmatched": [f"Budget <= {budget_display}"],
                    "suggestions": [f"Increase budget above ₹{min_price:,.2f}"],
                }
                return []

        # Brand Filter (if explicitly requested)
        if brand:
            brand_mask = self.products_df["brand"].str.lower().str.contains(brand.lower(), na=False, regex=False)
            if (mask & brand_mask).sum() >= 1:
                mask = mask & brand_mask

        # 3. Multi-Factor Scoring Formulation
        filtered_indices = np.where(mask)[0]
        if len(filtered_indices) == 0:
            self.last_no_results_info = {
                "reason": "product_not_found",
                "message": f"No matching {req_item_type or category or 'products'} met all specified constraints.",
                "unmatched": [q_str],
            }
            return []

        candidate_scores = []
        q_stop_words = {
            "for", "under", "inr", "the", "and", "with", "show", "give", "find",
            "need", "want", "looking", "pair", "size", "best", "good", "cheap",
            "buy", "amazon", "item", "items", "product", "products", "fashion",
            "clothing", "wear", "apparel", "heavy", "duty", "quality", "high",
            "pack", "set", "style", "styles", "color", "colors"
        }
        q_words = [w for w in re.findall(r"\w+", q_str.lower()) if len(w) > 2 and w not in ["for", "under", "inr", "the", "and", "with", "show"]]
        substantive_q_words = [w for w in q_words if w not in q_stop_words]

        # If substantive query words were provided without category or item type, verify whether ANY product in catalog has relevant similarity
        if substantive_q_words and not req_item_type and (not category or category.lower() in ["apparel & fashion", "all fashion"]):
            max_rel = max((float(sim_scores[i]) for i in filtered_indices), default=0.0)
            any_title_has_kw = any(
                any(kw in str(self.products_df.iloc[i]["title"]).lower() for kw in substantive_q_words)
                for i in filtered_indices
            )
            if max_rel < 0.035 and not any_title_has_kw:
                self.last_no_results_info = {
                    "reason": "product_not_found",
                    "message": f"I couldn't find any products matching '{q_str}' in the available Amazon Fashion catalog. Try searching for apparel, footwear, or accessories.",
                    "unmatched": [q_str],
                    "suggestions": ["Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear", "Pants & Leggings", "Socks & Hosiery", "Jewelry & Watches", "Bags & Luggage"],
                }
                logger.info(f"Substantive query '{q_str}' matched 0 products in catalog (max_rel={max_rel:.4f}). Returning product_not_found.")
                return []

        for idx in filtered_indices:
            row = self.products_df.iloc[idx]
            relevance = float(sim_scores[idx])
            title_str = str(row["title"]).lower()

            # Title keyword exact match bonus
            t_words = set(re.findall(r"\w+", title_str))
            overlap_cnt = sum(1 for kw in q_words if kw in t_words)
            title_overlap_ratio = overlap_cnt / max(len(q_words), 1)

            # Item type congruence bonus / penalty
            prod_item_type = str(row.get("item_type") or "")
            item_bonus = 0.0
            if is_shirt_request:
                if prod_item_type == "shirt" and not re.search(r"\b(t-shirt|tshirt|tee|tank|a-shirt)\b", title_str):
                    item_bonus = 0.35
                elif prod_item_type in ["t-shirt", "tank", "nightwear"] or re.search(r"\b(t-shirt|tee|tank)\b", title_str):
                    item_bonus = -0.75
            elif req_item_type == "ring":
                if prod_item_type == "ring" or re.search(r"\b(ring|rings|wedding band|wedding bands|stackable ring)\b", title_str):
                    item_bonus = 0.45
                if prod_item_type in ["earrings", "necklace", "bracelet", "watch"] or re.search(r"\b(earring|earrings|necklace|necklaces|bracelet|bracelets|watch|watches)\b", title_str):
                    item_bonus = -0.80
            elif req_item_type == "earrings":
                if prod_item_type == "earrings" or re.search(r"\b(earring|earrings|studs?)\b", title_str):
                    item_bonus = 0.45
                if prod_item_type in ["ring", "necklace", "bracelet", "watch"]:
                    item_bonus = -0.80
            elif req_item_type == "necklace":
                if prod_item_type == "necklace" or re.search(r"\b(necklace|necklaces|pendant|chain)\b", title_str):
                    item_bonus = 0.45
                if prod_item_type in ["ring", "earrings", "bracelet", "watch"]:
                    item_bonus = -0.80
            elif req_item_type == "kurta":
                if prod_item_type == "kurta" or re.search(r"\b(kurta|kurti|kurtha|kurtas|kurtis|kurthas)\b", title_str):
                    item_bonus = 0.45
                else:
                    item_bonus = -0.50
            elif req_item_type:
                if prod_item_type == req_item_type or req_item_type in title_str:
                    item_bonus = 0.35

            # If user wants apparel but product is an accessory/sunglasses
            if req_item_type in APPAREL_ITEM_TYPES and (prod_item_type in ["sunglasses", "belt", "watch", "jewelry", "bag"] or "sunglass" in title_str):
                item_bonus = -0.80

            # Color bonus / penalty
            color_bonus = 0.0
            color_matched_flag = False
            if req_color:
                color_family = {
                    "pink": ["pink", "fuchsia", "rose", "magenta", "blush", "salmon"],
                    "blue": ["blue", "navy", "teal", "cyan", "azure", "sky blue"],
                    "red": ["red", "maroon", "crimson", "burgundy", "ruby"],
                    "green": ["green", "olive", "emerald", "mint", "sage"],
                    "yellow": ["yellow", "mustard", "gold", "amber"],
                    "white": ["white", "ivory", "off-white", "cream"],
                    "black": ["black", "charcoal", "ebony"],
                }.get(req_color, [req_color])

                if any(c in title_str for c in color_family):
                    color_bonus = 0.40
                    color_matched_flag = True
                else:
                    other_colors = [c for c in ["black", "white", "blue", "red", "green", "yellow", "brown", "grey", "gray", "navy", "purple", "orange", "maroon"] if c not in color_family]
                    if any(re.search(r"\b" + re.escape(c) + r"\b", title_str) for c in other_colors):
                        color_bonus = -0.30

            # Material bonus
            material_bonus = 0.0
            if req_material:
                if req_material in title_str:
                    material_bonus = 0.25
                else:
                    material_bonus = -0.15

            # Occasion congruence bonus / penalty
            occasion_bonus = 0.0
            if is_office_or_formal:
                if re.search(r"\b(button down|button-down|dress shirt|formal|office|business|collared|oxford|classic fit|slim fit|poplin|workwear)\b", title_str):
                    occasion_bonus = 0.40
                elif re.search(r"\b(anime|manga|graphic|cartoon|hippie|beach|hawaiian|aloha|camo|camouflage|hunting|scent blocker|fishing|yoga|gym|party|costume|cosplay|novelty|rick and morty|pickle|freeman|degrom|merch|toddler|girls'|boys'|child)\b", title_str):
                    occasion_bonus = -0.80

            # Department congruence bonus / penalty
            prod_dept = str(row.get("department", "Unisex"))
            dept_bonus = 0.0
            if req_dept:
                if req_dept.lower() == prod_dept.lower():
                    dept_bonus = 0.20
                elif prod_dept.lower() in ["unisex", "all fashion"]:
                    dept_bonus = 0.05
                else:
                    dept_bonus = -0.50

            # Rating quality score (0.0 to 1.0)
            stars = float(row.get("rating") or row.get("stars") or 0.0)
            quality_score = min(stars / 5.0, 1.0)

            # Review volume / popularity score
            rev_cnt = int(row.get("reviews_count") or row.get("reviews") or 0)
            pop_score = min(np.log1p(rev_cnt) / 10.0, 1.0)

            # Best seller bonus
            is_bs = bool(row.get("isBestSeller", False))
            bs_bonus = 0.05 if is_bs else 0.0

            # Verified Image Bonus (penalize missing images and transparent placeholders)
            img_val = str(row.get("image_url") or row.get("imgUrl") or "").strip()
            if img_val and "http" in img_val and "transparent-pixel" not in img_val and "no-img" not in img_val and "no_image" not in img_val:
                image_bonus = 0.25
            else:
                image_bonus = -0.75

            # Combined weighted score
            final_score = (
                (0.30 * relevance) +
                (0.20 * title_overlap_ratio) +
                item_bonus +
                material_bonus +
                color_bonus +
                occasion_bonus +
                dept_bonus +
                (0.10 * quality_score) +
                (0.05 * pop_score) +
                bs_bonus +
                image_bonus
            )

            prod_price = float(row["price"]) * currency_ratio
            cat_name = str(row.get("category_name", "Apparel & Fashion"))
            prod_brand = str(row.get("brand", "Amazon Fashion"))

            budget_matched = bool((req_budget is None) or (prod_price <= (req_budget * 1.05)))
            has_cat_filter = bool(category and category.lower() not in ["apparel & fashion", "all fashion", "clothing, shoes & jewelry"])
            cat_matched = bool((category is None) or (category.lower() in cat_name.lower()))
            brand_matched = bool((brand is None) or (brand.lower() in prod_brand.lower()))
            dept_matched = bool((req_dept is None) or (req_dept.lower() == prod_dept.lower()) or prod_dept.lower() in ["unisex", "all fashion"])
            has_item_match = bool(req_item_type and ((req_item_type == prod_item_type) or (req_item_type in title_str)))
            item_matched = bool((req_item_type is None) or has_item_match)
            mat_matched = bool((req_material is None) or (req_material in title_str))

            # Prevent unrelated products from being recommended when substantive query words are present
            if substantive_q_words and not has_item_match and not has_cat_filter:
                n_terms = len(substantive_q_words)
                if overlap_cnt == 0 and relevance < 0.10:
                    continue
                if n_terms >= 4 and overlap_cnt <= 1:
                    continue
                if n_terms in [2, 3] and overlap_cnt == 0 and relevance < 0.15:
                    continue
                if n_terms in [2, 3] and overlap_cnt <= 1 and relevance < 0.25:
                    continue
                if n_terms == 1 and overlap_cnt == 0 and relevance < 0.15:
                    continue
            elif substantive_q_words and not has_item_match and relevance < 0.025 and title_overlap_ratio == 0:
                continue

            # If user requested rings, never return earrings, necklaces, bracelets, or watches
            if req_item_type == "ring" and (
                prod_item_type in ["earrings", "necklace", "bracelet", "watch"] or
                re.search(r"\b(?:earring|earrings|studs?|necklace|necklaces|choker|pendant|pendants|bracelet|bracelets|bangle|bangles|watch|watches)\b", title_str)
            ):
                continue

            candidate_scores.append({
                "index": int(idx),
                "product_id": str(row.get("product_id") or row.get("asin")),
                "asin": str(row.get("asin") or row.get("product_id")),
                "product_name": str(row.get("product_name") or row.get("title")),
                "title": str(row.get("title") or row.get("product_name")),
                "brand": prod_brand,
                "category_name": cat_name,
                "item_type": prod_item_type,
                "department": prod_dept,
                "price": round(float(prod_price), 2),
                "list_price": round(float(row.get("listPrice") or (prod_price * 1.25)), 2),
                "rating": float(stars),
                "reviews_count": int(rev_cnt),
                "bought_in_last_month": int(row.get("boughtInLastMonth") or 0),
                "is_best_seller": bool(is_bs),
                "image_url": str(row.get("image_url") or row.get("imgUrl") or ""),
                "product_url": str(row.get("product_url") or row.get("productURL") or ""),
                "description": str(row.get("description") or ""),
                "specs_metadata": row.get("specs") if isinstance(row.get("specs"), dict) else {},
                "dept_adapted_notice": dept_adapted_notice,
                "relevance_score": round(float(relevance), 4),
                "final_score": round(float(final_score), 4),
                "factors": {
                    "budget_match": budget_matched,
                    "category_match": cat_matched,
                    "brand_match": brand_matched,
                    "department_match": dept_matched,
                    "item_type_match": item_matched,
                    "material_match": mat_matched,
                    "color_match": color_matched_flag if req_color else None,
                    "rating": float(stars),
                    "review_count": int(rev_cnt),
                    "bought_in_last_month": int(row.get("boughtInLastMonth") or 0),
                    "is_best_seller": bool(is_bs),
                    "relevance_score": round(float(relevance), 4),
                    "quality_score": round(float(quality_score), 4),
                    "popularity_score": round(float(pop_score), 4),
                    "final_score": round(float(final_score), 4),
                }
            })

        if len(candidate_scores) == 0:
            self.last_no_results_info = {
                "reason": "product_not_found",
                "message": f"No matching products in the catalog met all criteria for '{q_str}'.",
                "unmatched": [q_str],
                "suggestions": ["Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear", "Pants & Leggings", "Socks & Hosiery", "Jewelry & Watches", "Bags & Luggage"],
            }
            return []

        # Sort by final score descending
        candidate_scores.sort(key=lambda x: x["final_score"], reverse=True)
        top_candidates = candidate_scores[:top_k]

        for rank, item in enumerate(top_candidates, start=1):
            item["rank"] = rank

        return top_candidates


def get_recommendation_engine(sample_limit: Optional[int] = 50000) -> RecommendationEngine:
    """Singleton getter for the recommendation engine."""
    global _global_engine_instance
    if (
        _global_engine_instance is None
        or (_global_engine_instance.sample_limit != sample_limit and sample_limit is not None)
    ):
        logger.info("Initializing Real Amazon Fashion Recommendation Core...")
        _global_engine_instance = RecommendationEngine(sample_limit=sample_limit)
    return _global_engine_instance


def reset_recommendation_engine() -> None:
    """Resets the singleton recommendation engine instance."""
    global _global_engine_instance
    _global_engine_instance = None
