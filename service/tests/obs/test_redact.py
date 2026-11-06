from career_os.obs.redact import MASK, add_secret, redact


def test_keys_masked():
    out = redact({"apiKey": "a", "Authorization": "b", "x_token": "c", "name": "ok"})
    assert out == {"apiKey": MASK, "Authorization": MASK, "x_token": MASK, "name": "ok"}


def test_values_masked_inside_longer_strings():
    s = "a sk-ant-TESTKEY0000000000 b sk-TESTKEY0000000000000000 c Bearer abcdefgh12345 d"
    out = redact(s)
    assert "TESTKEY" not in out and "abcdefgh12345" not in out and out.count(MASK) == 3


def test_registered_literal_masked():
    add_secret("literal-secret-value-TESTKEY")
    assert redact("x literal-secret-value-TESTKEY y") == f"x {MASK} y"
    add_secret("short")  # ignored
    assert redact("short") == "short"


def test_nested_and_non_strings():
    out = redact({"a": [{"password": "p"}, ("Bearer abcdefgh1234",), 5, None, 1.5]})
    assert out == {"a": [{"password": MASK}, (MASK,), 5, None, 1.5]}
