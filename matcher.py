import re

import pandas as pd
from rapidfuzz import fuzz


_SIZE_PATTERN = re.compile(
    r"(?<![a-z0-9])(?P<value>\d+(?:\.\d+)?)\s*"
    r"(?P<unit>kg|ml|g|l|pieces?|pcs?)\b"
)
_SIZE_TOKEN_PATTERN = re.compile(
    r"\d+(?:\.\d+)?(?:kg|ml|g|l|pieces?|pcs?)"
)
_VENDOR_PHRASE_ALIASES = (
    (re.compile(r"\blays blue p(?:ckt|acket)\b"), "lays india magic masala"),
    (re.compile(r"\blays green onion\b"), "lays cream onion"),
    (re.compile(r"\blays yellow p(?:ckt|acket)\b"), "lays classic salted"),
    (re.compile(r"\bamul milk fresh\b"), "amul taaza milk"),
    (re.compile(r"\bhari mirch\b"), "green chilli"),
)
_TOKEN_ALIASES = {
    "pyaj": "onion",
    "aloo": "potato",
    "tamatar": "tomato",
    "nimbu": "lemon",
    "adrak": "ginger",
    "lehsun": "garlic",
    "palak": "spinach",
    "gobhi": "cauliflower",
    "kaju": "cashew",
}
_UNREQUESTED_VARIANT_PENALTIES = {
    "black": 20,
    "lite": 20,
    "multigrain": 20,
    "unsalted": 20,
    "zero": 20,
}


def _normalize_column_name(column: object) -> str:
    return " ".join(str(column).replace("_", " ").casefold().split())


def _find_column(catalog: pd.DataFrame, candidates: tuple[str, ...]) -> str | None:
    columns_by_name = {
        _normalize_column_name(column): str(column) for column in catalog.columns
    }
    return next(
        (
            columns_by_name[_normalize_column_name(name)]
            for name in candidates
            if _normalize_column_name(name) in columns_by_name
        ),
        None,
    )


def _unmapped_result() -> dict[str, str | float]:
    return {
        "matched_master_sku": "Unmapped",
        "image_url": "",
        "confidence": 0.0,
        "status": "Unmapped",
    }


def _normalize_match_text(value: object, *, vendor_text: bool = False) -> str:
    text = str(value).casefold().replace("'", "").replace("&", " and ")
    text = " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())
    if vendor_text:
        for pattern, replacement in _VENDOR_PHRASE_ALIASES:
            text = pattern.sub(replacement, text)
    return " ".join(_TOKEN_ALIASES.get(token, token) for token in text.split())


def _extract_size(text: str) -> tuple[str, float] | None:
    match = _SIZE_PATTERN.search(text)
    if match is None:
        return None

    value = float(match.group("value"))
    unit = match.group("unit")
    if unit == "kg":
        return "mass", value * 1000
    if unit == "g":
        return "mass", value
    if unit == "l":
        return "volume", value * 1000
    if unit == "ml":
        return "volume", value
    return "count", value


def _content_tokens(text: str) -> set[str]:
    return set(_SIZE_PATTERN.sub(" ", text).split())


def match_to_master_catalog(
    extracted_name: str,
    master_catalog: pd.DataFrame | None,
    threshold: int = 65,
) -> dict[str, str | float]:
    """Match a vendor product against an uploaded master catalog."""
    if master_catalog is None or master_catalog.empty:
        return _unmapped_result()

    name_column = _find_column(master_catalog, ("Name", "Product Name", "Item Name"))
    sku_column = _find_column(
        master_catalog,
        ("SKU", "Master SKU", "SKU ID", "Product SKU"),
    )
    image_column = _find_column(master_catalog, ("Image", "URL", "Image URL"))
    match_column = name_column or sku_column
    if match_column is None:
        raise ValueError("Master catalog CSV must contain a Name or SKU column.")

    query = _normalize_match_text(extracted_name, vendor_text=True)
    if not query:
        return _unmapped_result()

    candidate_rows: list[tuple[int, str, str, set[str], tuple[str, float] | None]] = []
    for row_position, candidate in enumerate(master_catalog[match_column]):
        candidate_value = "" if pd.isna(candidate) else str(candidate).strip()
        normalized_candidate = _normalize_match_text(candidate_value)
        if not normalized_candidate:
            continue
        candidate_rows.append(
            (
                row_position,
                candidate_value,
                normalized_candidate,
                set(normalized_candidate.split()),
                _extract_size(normalized_candidate),
            )
        )

    if not candidate_rows:
        return _unmapped_result()

    query_tokens = set(query.split())
    query_content = _content_tokens(query)
    query_size = _extract_size(query)
    anchor = next(
        (token for token in query.split() if not _SIZE_TOKEN_PATTERN.fullmatch(token)),
        "",
    )
    best_score = 0.0
    best_eligible: tuple[int, str, float] | None = None

    for (
        row_position,
        candidate_value,
        normalized_candidate,
        candidate_tokens,
        candidate_size,
    ) in candidate_rows:
        score = fuzz.token_set_ratio(query, normalized_candidate)
        best_score = max(best_score, score)

        if anchor and not any(
            fuzz.ratio(anchor, token) >= 90 for token in candidate_tokens
        ):
            continue
        if query_size and candidate_size and query_size != candidate_size:
            continue

        shared_content = query_content & _content_tokens(normalized_candidate)
        if len(shared_content) < min(2, len(query_content)):
            continue

        variant_penalty = sum(
            penalty
            for variant, penalty in _UNREQUESTED_VARIANT_PENALTIES.items()
            if variant in candidate_tokens and variant not in query_tokens
        )
        adjusted_score = score - variant_penalty
        if best_eligible is None or adjusted_score > best_eligible[2]:
            best_eligible = (row_position, candidate_value, adjusted_score)

    if best_eligible is None or best_eligible[2] < threshold:
        result = _unmapped_result()
        result["confidence"] = round(
            best_score if best_eligible is None else best_eligible[2],
            1,
        )
        return result

    row_position, matched_value, score = best_eligible
    row = master_catalog.iloc[row_position]
    matched_sku = row.get(sku_column, matched_value) if sku_column else matched_value
    image_url = row.get(image_column, "") if image_column else ""
    if pd.isna(matched_sku) or not str(matched_sku).strip():
        matched_sku = matched_value
    if pd.isna(image_url):
        image_url = ""

    return {
        "matched_master_sku": str(matched_sku).strip() or matched_value,
        "image_url": str(image_url).strip(),
        "confidence": round(score, 1),
        "status": "✅ Mapped",
    }