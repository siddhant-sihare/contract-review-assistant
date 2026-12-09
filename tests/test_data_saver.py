from src.data_saver import safe_name


def test_short_name_unchanged():
    result = safe_name("abc")
    assert result == "abc"


def test_long_name_is_shorten():
    result = safe_name("siddhant@sihare@1234567890", max_len=10)
    assert len(result) == 19


def test_same_input_same_output():
    first = safe_name("a" * 200)
    second = safe_name("a" * 200)

    assert first == second
