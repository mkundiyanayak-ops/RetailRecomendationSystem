"""Tests for Amazon Fashion data loader and preprocessor."""
from models.data_loader import FashionDataLoader, _infer_fashion_category, _estimate_fashion_price


def test_category_inference():
    assert _infer_fashion_category("Men's Athletic Crew Socks", "Men") == "Socks & Hosiery"
    assert _infer_fashion_category("Women's Summer Maxi Dress", "Women") == "Dresses & Jumpsuits"
    assert _infer_fashion_category("Leather Chelsea Ankle Boots", "Shoes") == "Shoes & Footwear"


def test_price_estimation():
    p1 = _estimate_fashion_price("Athletic Socks 5 Pack", "Socks & Hosiery", "B0123")
    assert 250.0 <= p1 <= 800.0
    p2 = _estimate_fashion_price("Genuine Leather Jacket", "Outerwear & Jackets", "B0456")
    assert 2000.0 <= p2 <= 7000.0


def test_data_loader_initialization():
    loader = FashionDataLoader()
    assert loader is not None
