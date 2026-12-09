from src.processor import flatten

EVIDENCE = {
    "found": True,
    "supporting_quote": "This is a test",
    "reasoning": "testing the latten",
}

DATA = {
    "parties": ["Company A", "Company B"],
    "parties_evidence": EVIDENCE,
    "governing_law": "State of New York",
    "governing_law_evidence": EVIDENCE,
    "agreement_date": "2020-01-01",
    "agreement_date_evidence": EVIDENCE,
    "expiration_date": "2025-01-01",
    "expiration_date_evidence": EVIDENCE,
    "renewal_term": "1 year",
    "renewal_term_evidence": EVIDENCE,
    "termination_for_convenience": EVIDENCE,
    "cap_on_liability": EVIDENCE,
    "non_compete": EVIDENCE,
}


def test_flatten_a_contract():
    result = flatten("Test_Contract1", DATA)
    assert len(result) == 8


def test_nested_list_joined():
    result = flatten("Test_Contract2", DATA)
    row = next(r for r in result if r["clause"] == "parties")
    assert row["value"] == "Company A; Company B"


def test_non_compete_value_is_none():
    result = flatten("Test_Contract2", DATA)
    row = next(r for r in result if r["clause"] == "non_compete")
    assert row["value"] is None
