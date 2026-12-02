import json
import subprocess
import sys

import pytest

import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "src")
)

TRANSLATOR = os.path.join(
    os.path.dirname(__file__), "..", "src", "translator.py"
)

from translator import translate

# --- Числа ---

def test_positive_number():
    assert translate("a = 42") == {"a": 42}

def test_zero():
    assert translate("a = 0") == {"a": 0}

def test_negative_number():
    assert translate("a = -7") == {"a": -7}

def test_number_with_leading_zero_is_syntax_error():
    with pytest.raises(Exception):
        translate("a = 007")

# --- Строки ---

def test_string():
    assert translate('a = @"hello"') == {"a": "hello"}

# --- Массивы ---

def test_empty_array():
    assert translate("a = #()") == {"a": []}

def test_number_array():
    assert translate("a = #(1, 2, -3)") == {"a": [1, 2, -3]}

def test_mixed_array():
    assert translate('a = #(1, @"x", #(2, 3))') == {"a": [1, "x", [2, 3]]}

def test_nested_arrays():
    assert translate("a = #(#(1), #(2, #(3, 4)))") == {"a": [[1], [2, [3, 4]]]}

# --- Константы ---

def test_const_declaration_and_use():
    assert translate("n is 5\na = $n$") == {"a": 5}

def test_const_arithmetics():
    assert translate("n is 5\na = $n + 1$") == {"a": 6}
    assert translate("n is 5\na = $n - 8$") == {"a": -3}
    assert translate("n is 5\na = $n * 3$") == {"a": 15}
    assert translate("n is 5\na = $n * 3 + 1$") == {"a": 16}
    assert translate("n is 5\na = $n + n * 2$") == {"a": 15}

def test_const_string_concat():
    src = 'a is @"foo"\nb is @"bar"\nc = $concat(a, b)$'
    assert translate(src) == {"c": "foobar"}

def test_const_in_array():
    assert translate("n is 2\na = #(1, $n + 1$, 4)") == {"a": [1, 3, 4]}

def test_unknown_const_raises():
    with pytest.raises(ValueError):
        translate("a = $missing$")

# --- Синтаксические ошибки ---

def test_missing_value():
    with pytest.raises(Exception):
        translate("a = ")

def test_unclosed_array():
    with pytest.raises(Exception):
        translate("a = #(1, 2")

# --- CLI ---

def test_cli(tmp_path):
    f = tmp_path / "in.txt"
    f.write_text("a is 1\nb = $a + 1$", encoding="utf-8")
    r = subprocess.run([sys.executable, TRANSLATOR, "-i", str(f)],
                       capture_output=True, text=True)
    assert r.returncode == 0
    assert json.loads(r.stdout) == {"b": 2}

def test_cli_syntax_error_exit_code(tmp_path):
    f = tmp_path / "bad.txt"
    f.write_text("a = #(1, 2", encoding="utf-8")
    r = subprocess.run([sys.executable, TRANSLATOR, "-i", str(f)],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert "Синтаксическая ошибка" in r.stderr
