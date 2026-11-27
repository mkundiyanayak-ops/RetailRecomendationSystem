"""User intent and constraint extraction schemas with multi-currency support."""
import re
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

USD_TO_INR_RATE = 83.0

NON_FASHION_KEYWORDS = {
    "laptop", "laptops", "computer", "computers", "phone", "phones", "smartphone", "smartphones",
    "iphone", "android", "tablet", "ipad", "television", "tv", "refrigerator", "fridge", "microwave",
    "electronics", "camera", "headphone", "headphones", "earbuds", "speaker", "speakers",
    "groceries", "grocery", "food", "fruit", "fruits", "vegetable", "vegetables", "medicine",
    "furniture", "sofa", "couch", "bed", "mattress", "table", "chair", "desk",
    "car", "bike", "bicycle", "automobile", "automotive", "motorcycle", "vehicle", "tire", "tires",
    "engine", "diesel", "turbocharger", "transmission", "carburetor", "exhaust", "radiator", "alternator",
    "book", "books", "novel", "textbook",
    "playstation", "xbox", "nintendo", "console", "videogame", "videogames",
    "treadmill", "dumbbell", "barbell", "weights",
    "guitar", "piano", "keyboard", "drum", "drums",
    "shampoo", "perfume", "cologne", "lipstick", "mascara", "cosmetics", "makeup",
    "blender", "toaster", "vacuum", "iron", "oven", "dishwasher",
    "tool", "tools", "drill", "hammer", "wrench", "screwdriver", "machinery", "generator", "hardware", "plumbing",
    "toy", "toys", "lego", "doll", "dolls",
    "pet", "dog", "cat", "kibble",
}

NON_FASHION_COMPOUND_PHRASES = [
    "gaming console", "air conditioner", "washing machine", "sports equipment",
    "fitness equipment", "car seat", "dog food", "cat food", "home theater",
    "vacuum cleaner", "coffee maker", "musical instrument", "board game",
]


def extract_budget_and_currency(query: str) -> Tuple[Optional[float], Optional[str], Optional[float]]:
    """Extracts budget value, detected currency ('USD' or 'INR'), and normalized INR value.
    
    Returns:
        (budget_raw, currency, budget_normalized_inr)
    """
    if not query:
        return None, None, None

    text = query.lower().replace(",", "")

    # 1. USD patterns: $30, 30 usd, 30 dollars, under $30, $5k, etc.
    usd_patterns = [
        r"\$\s*(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\b",
        r"(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\s*(?:usd|dollars?|bucks?)\b",
        r"(?:under|below|less than|budget|max|up to)\s*\$\s*(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\b",
        r"(?:under|below|less than|budget|max|up to)\s*(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\s*(?:usd|dollars?|bucks?)\b",
    ]
    for p in usd_patterns:
        m = re.search(p, text)
        if m:
            try:
                base = float(m.group(1))
                mult = 1000.0 if m.group(2) and m.group(2).lower() in ["k", "thousand"] else 1.0
                val = base * mult
                if val > 0:
                    return val, "USD", round(val * USD_TO_INR_RATE, 2)
            except (ValueError, TypeError):
                continue

    # 2. INR patterns: ₹500, ₹5k, 500 inr, rs 500, 500 rupees, etc.
    inr_patterns = [
        r"[₹]\s*(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\b",
        r"(?:rs\.?|inr|rupees?)\s*(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\b",
        r"(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\s*(?:rs\.?|inr|rupees?|\/-)\b",
        r"(?:under|below|less than|budget|max|up to)\s*[₹]\s*(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\b",
        r"(?:under|below|less than|budget|max|up to)\s*(?:rs\.?|inr|rupees?)\s*(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\b",
        r"(?:under|below|less than|budget|max|up to)\s*(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\s*(?:rs\.?|inr|rupees?|\/-)\b",
    ]
    for p in inr_patterns:
        m = re.search(p, text)
        if m:
            try:
                base = float(m.group(1))
                mult = 1000.0 if m.group(2) and m.group(2).lower() in ["k", "thousand"] else 1.0
                val = base * mult
                if val > 0:
                    return val, "INR", val
            except (ValueError, TypeError):
                continue

    # 3. Generic numbers with 'under', 'below', 'less than'
    generic_patterns = [
        r"(?:under|below|less than|budget|max|up to)\s*(\d+(?:\.\d{1,2})?)\s*(k|thousand)?\b",
    ]
    for p in generic_patterns:
        m = re.search(p, text)
        if m:
            try:
                base = float(m.group(1))
                mult = 1000.0 if m.group(2) and m.group(2).lower() in ["k", "thousand"] else 1.0
                val = base * mult
                if val > 0:
                    return val, None, val
            except (ValueError, TypeError):
                continue

    return None, None, None


def extract_budget_from_query(query: str) -> Optional[float]:
    """Helper for backwards compatibility with tests and callers expecting float."""
    raw_val, cur, inr_val = extract_budget_and_currency(query)
    return raw_val


def detect_non_fashion_query(query: str) -> Optional[str]:
    """Detects if query is searching for an unavailable non-fashion product category."""
    if not query:
        return None
    q_low = query.lower()

    # Exclude valid fashion compound expressions where a word like 'bike' modifies an apparel item
    fashion_compound_exceptions = [
        r"\b(?:bike|biker|cycling)\s+(?:shorts|short|jacket|jackets|boots|boot|shoes|shoe|pants|pant|tights|tight|jersey|jerseys|vest|vests|gloves|wear|apparel)\b",
        r"\b(?:tennis|running|golf|soccer|basketball|baseball)\s+(?:shorts|skirt|skirts|dress|dresses|shoes|shoe|sneakers|shirt|shirts|socks|sock|pants|pant|apparel|wear)\b",
    ]
    has_fashion_compound = any(re.search(pat, q_low) for pat in fashion_compound_exceptions)

    for phrase in NON_FASHION_COMPOUND_PHRASES:
        if phrase in q_low:
            return phrase

    words = re.findall(r"\b\w+\b", q_low)
    for w in words:
        if w in NON_FASHION_KEYWORDS:
            if w in {"bike", "bicycle"} and has_fashion_compound:
                continue
            return w
    return None


def extract_color_from_query(query: str) -> Optional[str]:
    """Extracts explicit color mentions from natural language query."""
    q = query.lower()
    colors = [
        "black", "white", "blue", "red", "green", "yellow", "pink", "grey", "gray",
        "brown", "beige", "navy", "purple", "orange", "gold", "silver", "maroon", "teal"
    ]
    for c in colors:
        if re.search(r"\b" + re.escape(c) + r"\b", q):
            return c.capitalize()
    return None


def extract_department_from_query(query: str) -> Optional[str]:
    """Extracts explicit or inherent target department from query."""
    q = query.lower()
    # Check kids/boys/girls first
    if re.search(r"\b(girl|girls|boy|boys|kid|kids|toddler|infant|baby|children)\b", q):
        return "Kids"
    # Check female (strictly without colliding with 'men')
    if re.search(r"\b(women|women's|womens|ladies|lady|female)\b", q):
        return "Women"
    # Check male (word boundaries prevent matching inside 'women')
    if re.search(r"\b(men|men's|mens|man|gentlemen|gentleman|male)\b", q):
        return "Men"
    # Inherent garment categories (only inferred when no explicit department was requested)
    if re.search(r"\b(dress|dresses|gown|gowns|skirt|skirts|blouse|blouses|bra|bras|panties|heels|palazzo|kurti|kurtis)\b", q):
        return "Women"
    return None


def extract_item_type_from_query(query: str) -> Optional[str]:
    """Extracts the core garment / apparel item type requested by the user."""
    q = query.lower()
    item_patterns = [
        ("sunglasses", r"\b(sunglass|sunglasses|shades|eyewear|spectacles)\b"),
        ("kurti", r"\b(kurti|kurtis)\b"),
        ("kurta", r"\b(kurta|kurtas|kurtha|kurthas|anarkali)\b"),
        ("saree", r"\b(saree|saris|sari|sarees)\b"),
        ("tank", r"\b(tank top|tank tops|crop top|tank|camisole|a-shirt|a-shirts|undershirt|undershirts)\b"),
        ("t-shirt", r"\b(t-shirt|t-shirts|tshirt|tshirts|t[\s-]shirt|t[\s-]shirts|tee|tees|graphic tee|crewneck tee|graphic shirt)\b"),
        ("polo", r"\b(polo|polo shirt|polos)\b"),
        ("hoodie", r"\b(hoodie|hoodies|sweatshirt|sweatshirts|pullover hoodie)\b"),
        ("sweater", r"\b(sweater|sweaters|cardigan|cardigans|knitwear)\b"),
        ("jacket", r"\b(jacket|jackets|coat|coats|blazer|blazers|parka|windbreaker|vest)\b"),
        ("shirt", r"\b(shirt|shirts|button down|dress shirt|flannel)\b"),
        ("jeans", r"\b(jeans|denim pants|denim)\b"),
        ("palazzo", r"\b(palazzo|palazzos|wide leg pants)\b"),
        ("leggings", r"\b(leggings|yoga pants|tights)\b"),
        ("shorts", r"\b(shorts|bermuda)\b"),
        ("pants", r"\b(pants|pant|trousers|trouser|chinos|joggers|jogger|sweatpants|slacks)\b"),
        ("dress", r"\b(dress|dresses|gown|gowns|sundress|maxi dress|trapeze dress|frock)\b"),
        ("jumpsuit", r"\b(jumpsuit|jumpsuits|romper|rompers)\b"),
        ("socks", r"\b(sock|socks|hosiery|compression sleeve|tube socks)\b"),
        ("sneakers", r"\b(sneakers|sneaker|running shoes|athletic shoes|tennis shoes)\b"),
        ("sandals", r"\b(sandal|sandals|slides|flip flop|flip flops|thong sandals)\b"),
        ("boots", r"\b(boots|boot|ankle boots)\b"),
        ("shoes", r"\b(shoe|shoes|loafer|loafers|slippers|footwear|heels|pumps)\b"),
        ("watch", r"\b(watch|watches|smartwatch)\b"),
        ("belt", r"\b(belt|belts|waistband|buckle|ratchet belt|leather belt)\b"),
        ("ring", r"\b(ring|rings|wedding band|wedding bands|wedding ring|wedding rings|stackable ring|stackable rings|band ring|band rings)\b"),
        ("earrings", r"\b(earring|earrings|studs?|hoop earrings?|dangle earrings?)\b"),
        ("necklace", r"\b(necklace|necklaces|choker|chokers|pendant|pendants|chain|chains)\b"),
        ("bracelet", r"\b(bracelet|bracelets|bangle|bangles)\b"),
        ("jewelry", r"\b(jewelry|jewellery|brooch|brooches|cufflinks?|anklets?)\b"),
        ("bag", r"\b(bag|bags|handbag|backpack|tote|purse|wallet)\b"),
        ("swimwear", r"\b(swimsuit|bikini|swimwear|swim trunks)\b"),
        ("underwear", r"\b(bra|panties|boxers|briefs|underwear|lingerie|pajama|sleepwear)\b"),
    ]
    for name, pat in item_patterns:
        if re.search(pat, q):
            return name
    return None


class SpecRequirements(BaseModel):
    """Fine-grained attribute preferences extracted from user query."""
    department: Optional[str] = Field(default=None, description="Target department (Men, Women, Unisex, Kids)")
    material: Optional[str] = Field(default=None, description="Preferred fabric / material (e.g. Cotton, Leather, Silk)")
    occasion: Optional[str] = Field(default=None, description="Target occasion (Athletic, Casual, Formal, Lounge)")
    fit_style: Optional[str] = Field(default=None, description="Fit style (Slim, Regular, Loose, Wide Leg)")
    color: Optional[str] = Field(default=None, description="Preferred color")
    closure: Optional[str] = Field(default=None, description="Closure type (Pull On, Button, Zipper)")
    pattern: Optional[str] = Field(default=None, description="Pattern (Solid, Striped, Floral)")


class UserIntent(BaseModel):
    """Structured representation of extracted shopping intent and constraints."""
    raw_query: str = Field(..., description="Original user query")
    category: str = Field(default="Apparel & Fashion", description="Standardized fashion category")
    department: Optional[str] = Field(default=None, description="Department target (Men, Women, Unisex, Kids)")
    item_type: Optional[str] = Field(default=None, description="Specific apparel item type (e.g. t-shirt, jeans, hoodie, dress)")
    purpose: str = Field(default="General Fashion", description="Primary intended use or occasion")
    budget_inr: Optional[float] = Field(default=None, description="Budget limit value")
    budget_raw: Optional[float] = Field(default=None, description="Raw numerical budget entered by user")
    budget_currency: Optional[str] = Field(default=None, description="Detected currency code ('USD' or 'INR')")
    budget_normalized_inr: Optional[float] = Field(default=None, description="Normalized budget in INR for catalog comparison")
    brand_preference: List[str] = Field(default_factory=list, description="Explicit brand mentions")
    spec_requirements: SpecRequirements = Field(default_factory=SpecRequirements)
    confidence_score: float = Field(default=1.0, ge=0.0, le=1.0)
    image_features: Optional[Dict[str, Any]] = Field(default=None, description="Multimodal visual extracted features")
    search_query: Optional[str] = Field(default=None, description="Refined combined query for catalog retrieval")
    non_fashion_keyword: Optional[str] = Field(default=None, description="Non-fashion keyword if detected in query")
