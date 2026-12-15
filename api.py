import os
import tempfile
import math
from io import StringIO
from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.exceptions import RequestEntityTooLarge

from catalog_processing import process_catalog
from extractor import SUPPORTED_IMAGE_TYPES, extract_text_from_file
from llm_client import CatalogExtractionError, extract_catalog_from_text
from parser import parse_and_validate_json

load_dotenv()

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # 10 MB upload limit
app.config["RATELIMIT_HEADERS_ENABLED"] = True
if os.getenv("TRUST_PROXY_HEADERS", "").casefold() == "true":
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
)
CORS_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
CORS(app, origins=CORS_ORIGINS)

MAX_EXTRACTED_TEXT_CHARACTERS = 50_000
MAX_MASTER_CATALOG_BYTES = 5 * 1024 * 1024


def _validate_percentage(value, name, minimum, maximum):
    try:
        percentage = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be a number between {minimum} and {maximum}.") from error
    if not math.isfinite(percentage) or not minimum <= percentage <= maximum:
        raise ValueError(f"{name} must be a number between {minimum} and {maximum}.")
    return percentage


def _load_master_catalog(csv_text):
    if csv_text in (None, ""):
        return None
    if not isinstance(csv_text, str):
        raise ValueError("master_catalog_csv must be CSV text.")
    if len(csv_text.encode("utf-8")) > MAX_MASTER_CATALOG_BYTES:
        raise ValueError("Master catalog CSV exceeds the 5 MB limit.")
    try:
        catalog = pd.read_csv(StringIO(csv_text))
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as error:
        raise ValueError(f"Could not read the master catalog CSV: {error}") from error

    column_names = {
        " ".join(str(column).replace("_", " ").casefold().split())
        for column in catalog.columns
    }
    if not column_names.intersection(
        {"name", "product name", "item name", "sku", "master sku", "sku id", "product sku"}
    ):
        raise ValueError("Master catalog CSV must contain a Name or SKU column.")
    return catalog


def _build_catalog_response(raw_text, payload):
    if not raw_text.strip():
        return jsonify({"error": "No readable text was found in the document"}), 422
    if len(raw_text) > MAX_EXTRACTED_TEXT_CHARACTERS:
        return jsonify(
            {
                "error": (
                    "Extracted text is too large. Limit documents to "
                    f"{MAX_EXTRACTED_TEXT_CHARACTERS:,} characters."
                )
            }
        ), 413

    try:
        if not isinstance(payload.get("master_catalog_csv", ""), str):
            raise ValueError("master_catalog_csv must be CSV text.")
        master_catalog = _load_master_catalog(payload.get("master_catalog_csv"))
        vendor_discount_pct = _validate_percentage(
            payload.get("vendor_discount_pct", 0),
            "vendor_discount_pct",
            0,
            30,
        )
        target_margin_pct = _validate_percentage(
            payload.get("target_margin_pct", 20),
            "target_margin_pct",
            5,
            50,
        )
        llm_raw_output = extract_catalog_from_text(raw_text)
        clean_catalog = parse_and_validate_json(llm_raw_output)
        products = process_catalog(
            clean_catalog["products"],
            master_catalog,
            vendor_discount_pct,
            target_margin_pct,
        )
        return jsonify({"products": products}), 200
    except CatalogExtractionError as error:
        return jsonify(
            {
                "error": str(error),
                "completed_chunks": error.completed_chunks,
                "total_chunks": error.total_chunks,
                "partial_products": error.partial_products,
            }
        ), 502
    except ValueError as error:
        return jsonify({"error": str(error)}), 422
    except Exception as error:
        return jsonify({"error": f"Server processing error: {error}"}), 500


@app.errorhandler(RequestEntityTooLarge)
def handle_upload_too_large(_error):
    return jsonify({"error": "Uploaded request exceeds the 10 MB limit"}), 413


@app.errorhandler(429)
def handle_rate_limit_exceeded(_error):
    return jsonify(
        {"error": "Extraction limit reached: 10 requests per hour per IP. Try again later."}
    ), 429


@app.get("/health")
@app.get("/api/health")
def health_check():
    return jsonify({"status": "ok"})


@app.route('/extract-catalog', methods=['POST'])
@app.route('/api/extract-catalog', methods=['POST'])
@limiter.limit("10 per hour")
def extract_catalog():
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
        
    file = request.files['file']
    extension = Path(file.filename or "").suffix.lower()
    if extension != ".pdf" and extension not in SUPPORTED_IMAGE_TYPES:
        return jsonify({"error": "Upload a PDF or supported image file"}), 400

    temp_path = ""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
            temp_path = temp_file.name
        file.save(temp_path)
        raw_text = extract_text_from_file(temp_path)
        response, status = _build_catalog_response(raw_text, request.form)
        return response, status
    except ValueError as error:
        return jsonify({"error": str(error)}), 422
    except Exception as error:
        return jsonify({"error": f"Server processing error: {error}"}), 500
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


@app.route('/extract-catalog-text', methods=['POST'])
@app.route('/api/extract-catalog-text', methods=['POST'])
@limiter.limit("10 per hour")
def extract_catalog_from_browser_text():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
        return jsonify({"error": "Send extracted document text as JSON in the 'text' field"}), 400

    return _build_catalog_response(payload["text"], payload)


if __name__ == "__main__":
    port = int(os.getenv("FLASK_PORT", 5000))
    app.run(port=port, debug=True)