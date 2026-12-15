from io import BytesIO

import api


def test_extract_catalog_returns_partial_progress_when_upstream_fails(monkeypatch):
    error = api.CatalogExtractionError(
        chunk_index=2,
        total_chunks=3,
        completed_chunks=1,
        partial_products=[{"item_name": "Milk", "vendor_price": 50}],
        cause=RuntimeError("upstream unavailable"),
    )
    monkeypatch.setattr(api, "extract_text_from_file", lambda _path: "vendor text")

    def fail_extraction(_text):
        raise error

    monkeypatch.setattr(api, "extract_catalog_from_text", fail_extraction)

    response = api.app.test_client().post(
        "/extract-catalog",
        data={"file": (BytesIO(b"pdf"), "vendor.pdf")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 502
    assert response.get_json()["completed_chunks"] == 1
    assert response.get_json()["total_chunks"] == 3
    assert response.get_json()["partial_products"][0]["item_name"] == "Milk"


def test_oversized_upload_error_is_json(monkeypatch):
    monkeypatch.setitem(api.app.config, "MAX_CONTENT_LENGTH", 16)

    response = api.app.test_client().post(
        "/extract-catalog",
        data={"file": (BytesIO(b"x" * 100), "vendor.pdf")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 413
    assert response.get_json() == {"error": "Uploaded request exceeds the 10 MB limit"}


def test_text_endpoint_extracts_matches_and_prices_products(monkeypatch):
    monkeypatch.setattr(
        api,
        "extract_catalog_from_text",
        lambda text: (
            '{"products": [{"item_name": "Milk 1L", "vendor_price": 50}]}'
            if text == "Milk 1L 50"
            else ""
        ),
    )

    response = api.app.test_client().post(
        "/extract-catalog-text",
        json={
            "text": "Milk 1L 50",
            "master_catalog_csv": "sku_id,product_name\nDRINK-001,Milk 1L\n",
            "vendor_discount_pct": 0,
            "target_margin_pct": 20,
        },
    )

    assert response.status_code == 200
    product = response.get_json()["products"][0]
    assert product["item_name"] == "Milk 1L"
    assert product["matched_master_sku"] == "DRINK-001"
    assert product["dynamic_selling_price"] == 62.5
    assert product["projected_profit"] == 12.5


def test_text_endpoint_rejects_invalid_margin_without_calling_model(monkeypatch):
    def unexpected_extraction(_text):
        raise AssertionError("extraction must not run with an invalid margin")

    monkeypatch.setattr(api, "extract_catalog_from_text", unexpected_extraction)

    response = api.app.test_client().post(
        "/extract-catalog-text",
        json={"text": "Milk 1L 50", "target_margin_pct": 100},
    )

    assert response.status_code == 422
    assert "target_margin_pct" in response.get_json()["error"]


def test_browser_extracted_text_is_bounded():
    response = api.app.test_client().post(
        "/extract-catalog-text",
        json={"text": "x" * (api.MAX_EXTRACTED_TEXT_CHARACTERS + 1)},
    )

    assert response.status_code == 413
    assert "50,000 characters" in response.get_json()["error"]


def test_health_endpoint_is_ready_for_render_checks():
    response = api.app.test_client().get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_vercel_api_health_route_is_available():
    response = api.app.test_client().get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_vercel_api_text_route_uses_the_same_extraction_pipeline(monkeypatch):
    monkeypatch.setattr(
        api,
        "extract_catalog_from_text",
        lambda _text: '{"products": [{"item_name": "Milk", "vendor_price": 50}]}',
    )

    response = api.app.test_client().post(
        "/api/extract-catalog-text",
        json={"text": "Milk 50"},
    )

    assert response.status_code == 200
    assert response.get_json()["products"][0]["item_name"] == "Milk"


def test_local_frontend_origins_are_allowed_by_cors():
    client = api.app.test_client()
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.get("/health", headers={"Origin": origin})
        assert response.headers["Access-Control-Allow-Origin"] == origin


def test_extraction_rate_limit_returns_json():
    api.limiter.reset()
    client = api.app.test_client()

    for _ in range(10):
        response = client.post("/extract-catalog-text", json={"text": ""})
        assert response.status_code == 422

    response = client.post("/extract-catalog-text", json={"text": ""})

    assert response.status_code == 429
    assert "10 requests per hour" in response.get_json()["error"]
    api.limiter.reset()
