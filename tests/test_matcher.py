import pandas as pd

from matcher import match_to_master_catalog


def test_matches_name_and_returns_sku_and_image():
    catalog = pd.DataFrame(
        [
            {"Name": "Mango Juice 1L", "SKU": "DRINK-001", "Image": "https://example.test/mango.png"},
            {"Name": "Apple Juice 1L", "SKU": "DRINK-002", "Image": ""},
        ]
    )

    result = match_to_master_catalog("Mango Juice", catalog)

    assert result["matched_master_sku"] == "DRINK-001"
    assert result["image_url"] == "https://example.test/mango.png"
    assert result["status"] == "✅ Mapped"
    assert 0 <= result["confidence"] <= 100


def test_confidence_retains_raw_score_when_below_threshold():
    catalog = pd.DataFrame([{"Name": "Mango Juice 1L", "SKU": "DRINK-001"}])

    result = match_to_master_catalog("Completely different", catalog, threshold=100)

    assert result["status"] == "Unmapped"
    assert 0 < result["confidence"] < 100


def test_matches_sku_when_name_column_is_missing():
    catalog = pd.DataFrame([{"SKU": "DRINK-001", "URL": "https://example.test/mango.png"}])

    result = match_to_master_catalog("DRINK-001", catalog)

    assert result["matched_master_sku"] == "DRINK-001"
    assert result["image_url"] == "https://example.test/mango.png"
    assert result["status"] == "✅ Mapped"


def test_matches_uploaded_catalog_sku_id_and_vendor_shorthand():
    catalog = pd.DataFrame(
        [
            {
                "sku_id": "SKU1031",
                "product_name": "Lay's India's Magic Masala 50g",
            }
        ]
    )

    result = match_to_master_catalog("lays blue pckt 50g", catalog)

    assert result["matched_master_sku"] == "SKU1031"
    assert result["status"] == "✅ Mapped"


def test_does_not_match_products_using_only_the_same_pack_size():
    catalog = pd.DataFrame(
        [
            {
                "sku_id": "HOME-001",
                "product_name": "Surf Excel Easy Wash Detergent Powder 1kg",
            }
        ]
    )

    result = match_to_master_catalog("Toor Dal 1kg", catalog)

    assert result["status"] == "Unmapped"
    assert result["matched_master_sku"] == "Unmapped"


def test_normalizes_hindi_product_name_aliases():
    catalog = pd.DataFrame(
        [{"sku_id": "PRODUCE-001", "product_name": "Potato 1kg"}]
    )

    result = match_to_master_catalog("aloo (potato) 1kg", catalog)

    assert result["matched_master_sku"] == "PRODUCE-001"
    assert result["status"] == "✅ Mapped"


def test_no_catalog_returns_unmapped():
    result = match_to_master_catalog("Mango Juice", None)

    assert result == {
        "matched_master_sku": "Unmapped",
        "image_url": "",
        "confidence": 0.0,
        "status": "Unmapped",
    }
