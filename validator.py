import re

REDACTED = re.compile(r"\[\s*(?:\*\s*)+\]")


def _has_text(value):
    return isinstance(value, str) and value.strip() != ""


def check_consistency(row):
    reasoning = row["reasoning"] if _has_text(row["reasoning"]) else ""
    negated = re.search(r"\b(not|isn't|is not)\b[^.]{0,20}\(a\)", reasoning)
    if (
        row["clause"] == "non_compete"
        and not row["found"]
        and "(a)" in reasoning
        and not negated
    ):
        return "reasoning picks (a) but found is False"
    return None


def check_keywords(row, contract_text, patterns):
    if row["found"]:
        return None
    for pattern in patterns.get(row["clause"], []):
        if re.search(pattern, contract_text, re.IGNORECASE):
            return f"not found, but contract text matches '{pattern}'"
    return None


def check_quote_vs_found(row):
    has_quote = _has_text(row["quote"])
    if not row["found"] and has_quote:
        return "quote given but found is False"
    if row["found"] and not has_quote:
        return "found is True but no quote"
    return None


def _squash(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def check_quote_in_text(row, contract_text):
    quote = row["quote"]
    if not row["found"] or not _has_text(quote):
        return None
    if _squash(quote) not in _squash(contract_text):
        return "quote not found in contract text"
    return None


def check_redacted(row):
    for column in ("value", "quote"):
        text = row[column]
        if _has_text(text) and REDACTED.search(text):
            return f"{column} contains redacted text"
    return None


def review_row(row, contract_text, patterns):
    reasons = [
        check_consistency(row),
        check_keywords(row, contract_text, patterns),
        check_quote_vs_found(row),
        check_quote_in_text(row, contract_text),
    ]
    return "; ".join(reason for reason in reasons if reason)


def add_review_flags(df, texts, patterns):
    df = df.copy()
    df["review_reason"] = df.apply(
        lambda row: review_row(row, texts[row["contract"]], patterns), axis=1
    )
    df["needs_review"] = df["review_reason"] != ""
    df["has_redaction"] = df.apply(lambda row: check_redacted(row) is not None, axis=1)
    return df


def add_review_flags_to_rows(rows, contract_text, patterns):
    for row in rows:
        row["review_reason"] = review_row(row, contract_text, patterns)
        row["needs_review"] = row["review_reason"] != ""
        row["has_redaction"] = check_redacted(row) is not None
    return rows
