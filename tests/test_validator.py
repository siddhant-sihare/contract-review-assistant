from validator import (
    check_quote_vs_found,
    check_redacted,
    check_consistency,
    _has_text,
    REDACTED,
)


def test_quote_but_not_found():
    result = check_quote_vs_found({"found": False, "quote": "Some text found here"})
    assert result != None


def test_found_true_but_not_quote():
    result = check_quote_vs_found({"found": True, "quote": ""})
    assert result != None


def test_consistant_row():
    result = check_quote_vs_found({"found": True, "quote": "Some text found here"})
    assert result == None


def test_value_has_redacted_text():
    result = check_redacted({"value": "[***]", "quote": "Some text"})
    assert result != None


def test_quote_has_redacted_text():
    result = check_redacted({"value": "parties", "quote": "Some redacted text [***]"})
    assert result != None


def test_clean_quote_and_value():
    result = check_redacted({"value": "parties", "quote": "Contract parties"})
    assert result == None


def test_value_none_is_skipped():
    result = check_redacted({"value": None, "quote": "Some clean quote"})
    assert result == None


def test_non_compete_with_a_found_false():
    result = check_consistency(
        {
            "clause": "non_compete",
            "found": False,
            "reasoning": "this is clause (a), a ban on non-compete",
        }
    )
    assert result != None


def test_non_compete_with_not_a_and_found_false():
    result = check_consistency(
        {
            "clause": "non_compete",
            "found": False,
            "reasoning": "this is not clause (a)",
        }
    )
    assert result == None


def test_other_clause():
    result = check_consistency(
        {
            "clause": "governing_law",
            "found": False,
            "reasoning": "this is clause (a), a ban on non-compete",
        }
    )
    assert result == None
