"""
Rule-based checks that run after the model, one row (one clause) at a time.

Each check_* function returns a short reason string if the row looks wrong,
or None if it looks fine. review_row() combines the checks that decide
needs_review. Redaction is reported separately in has_redaction because it is
informational, not an error.

These checks need no answer key, so they run inside the pipeline.
"""

import re

# Matches redacted text such as [***] or [ * * * ]
REDACTED = re.compile(r"\[\s*(?:\*\s*)+\]")


def _has_text(value):
    """
    Return True only if value is a non-empty string.

    Empty Excel cells arrive as None or NaN (a float), so every check uses this
    before calling string methods on a value.
    """
    return isinstance(value, str) and value.strip() != ""


def check_consistency(row):
    """
    Flag a non_compete row whose reasoning picks type (a) but found is False.

    Parameters:
        row: Dict with clause, found and reasoning.

    Returns:
        A reason string, or None. Only non_compete is checked, because only
        its description asks the model to classify the sentence as (a)-(d).
    """
    reasoning = row["reasoning"] if _has_text(row["reasoning"]) else ""
    # "This is not clause (a)" mentions (a) but rejects it. Without this
    # negation test, such rows were wrongly flagged (the Aspirity case).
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
    """
    Flag a not-found row when the contract text matches a keyword pattern.

    Parameters:
        row: Dict with clause and found.
        contract_text: Full text of the contract.
        patterns: Dict of clause name -> list of regex patterns (from config).

    Returns:
        A reason string naming the pattern, or None. Patterns are kept narrow:
        a broad one ("compet") flagged 24 rows and wasted 20 of them.
    """
    if row["found"]:
        return None
    for pattern in patterns.get(row["clause"], []):
        if re.search(pattern, contract_text, re.IGNORECASE):
            return f"not found, but contract text matches '{pattern}'"
    return None


def check_quote_vs_found(row):
    """
    Flag a row where found and the supporting quote disagree.

    Parameters:
        row: Dict with found and quote.

    Returns:
        A reason string if there is a quote but found is False, or found is
        True but there is no quote. Otherwise None.
    """
    has_quote = _has_text(row["quote"])
    if not row["found"] and has_quote:
        return "quote given but found is False"
    if row["found"] and not has_quote:
        return "found is True but no quote"
    return None


def _squash(text):
    """
    Lowercase text and keep only letters and digits.

    Used to compare two texts while ignoring spaces, line breaks and
    punctuation, which differ between the contract and what the model copies.
    Example: "State of New York." -> "stateofnewyork"
    """
    return re.sub(r"[^a-z0-9]", "", text.lower())


def check_quote_in_text(row, contract_text):
    """
    Flag a found row whose quote does not appear in the contract text.

    Parameters:
        row: Dict with found and quote.
        contract_text: Full text of the contract.

    Returns:
        A reason string, or None. The comparison uses _squash, so differences
        in spacing and punctuation are ignored; only real rewording is flagged.
    """
    quote = row["quote"]
    if not row["found"] or not _has_text(quote):
        return None
    if _squash(quote) not in _squash(contract_text):
        return "quote not found in contract text"
    return None


def check_redacted(row):
    """
    Return a reason string if value or quote contains redacted text, else None.

    Redaction ([***]) is in the source contract, not a model mistake, so this
    is not part of review_row(); it only fills the has_redaction column.
    """
    for column in ("value", "quote"):
        text = row[column]
        if _has_text(text) and REDACTED.search(text):
            return f"{column} contains redacted text"
    return None


def review_row(row, contract_text, patterns):
    """
    Run the four checks that decide needs_review on one row.

    Returns:
        The reasons joined with "; ", or an empty string if no check fired.
    """
    reasons = [
        check_consistency(row),
        check_keywords(row, contract_text, patterns),
        check_quote_vs_found(row),
        check_quote_in_text(row, contract_text),
    ]
    return "; ".join(reason for reason in reasons if reason)


def add_review_flags(df, texts, patterns):
    """
    DataFrame version, used by the evaluation scripts.

    Parameters:
        df: Table with one row per contract and clause.
        texts: Dict of contract name -> contract text.
        patterns: Dict of clause name -> list of regex patterns.

    Returns:
        A copy of df with review_reason, needs_review and has_redaction columns.
    """
    df = df.copy()
    df["review_reason"] = df.apply(
        lambda row: review_row(row, texts[row["contract"]], patterns), axis=1
    )
    df["needs_review"] = df["review_reason"] != ""
    df["has_redaction"] = df.apply(lambda row: check_redacted(row) is not None, axis=1)
    return df


def add_review_flags_to_rows(rows, contract_text, patterns):
    """
    List-of-dicts version, used inside the pipeline for one contract.

    Parameters:
        rows: The 8 clause rows of one contract (from flatten).
        contract_text: Full text of that contract.
        patterns: Dict of clause name -> list of regex patterns.

    Returns:
        The same rows with review_reason, needs_review and has_redaction added.
    """
    for row in rows:
        row["review_reason"] = review_row(row, contract_text, patterns)
        row["needs_review"] = row["review_reason"] != ""
        row["has_redaction"] = check_redacted(row) is not None
    return rows
