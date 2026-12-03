"""Тесты транслятора конфигурационного языка (вариант 4)."""
import json
import os
import subprocess
import sys

import pytest

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "src")
)

from translator import translate

TRANSLATOR = os.path.join(
    os.path.dirname(__file__), "..", "src", "translator.py"
)


def test_positive_number():
    """Число 42 преобразуется в целое."""
    assert translate("a = 42") == {"a": 42}


def test_zero():
    """Число 0 преобразуется в целое."""
    assert translate("a = 0") == {"a": 0}


def test_negative_number():
    """Отрицательное число с минусом."""
    assert translate("a = -7") == {"a": -7}


def test_number_with_leading_zero_is_syntax_error():
    """Ведущие нули запрещены грамматикой."""
    with pytest.raises(Exception):
        translate("a = 007")


def test_string():
    """Строка в кавычках с префиксом @."""
    assert translate('a = @"hello"') == {"a": "hello"}


def test_empty_array():
    """Пустой массив #()."""
    assert translate("a = #()") == {"a": []}


def test_number_array():
    """Массив из чисел."""
    assert translate("a = #(1, 2, -3)") == {"a": [1, 2, -3]}


def test_mixed_array():
    """Массив с числом, строкой и вложенным массивом."""
    assert translate('a = #(1, @"x", #(2, 3))') == {"a": [1, "x", [2, 3]]}


def test_nested_arrays():
    """Массивы, вложенные на два уровня."""
    assert translate("a = #(#(1), #(2, #(3, 4)))") == {"a": [[1], [2, [3, 4]]]}


def test_const_declaration_and_use():
    """Константа объявляется через is и подставляется."""
    assert translate("n is 5\na = $n$") == {"a": 5}


def test_const_arithmetics():
    """Сложение, вычитание, умножение и приоритет операций."""
    assert translate("n is 5\na = $n + 1$") == {"a": 6}
    assert translate("n is 5\na = $n - 8$") == {"a": -3}
    assert translate("n is 5\na = $n * 3$") == {"a": 15}
    assert translate("n is 5\na = $n * 3 + 1$") == {"a": 16}
    assert translate("n is 5\na = $n + n * 2$") == {"a": 15}


def test_const_string_concat():
    """Функция concat() склеивает строки."""
    src = 'a is @"foo"\nb is @"bar"\nc = $concat(a, b)$'
    assert translate(src) == {"c": "foobar"}


def test_const_in_array():
    """Константное выражение внутри массива."""
    assert translate("n is 2\na = #(1, $n + 1$, 4)") == {"a": [1, 3, 4]}


def test_unknown_const_raises():
    """Неизвестная константа даёт ошибку вычисления."""
    with pytest.raises(ValueError):
        translate("a = $missing$")


def test_missing_value():
    """Отсутствие значения — синтаксическая ошибка."""
    with pytest.raises(Exception):
        translate("a = ")


def test_unclosed_array():
    """Незакрытый массив — синтаксическая ошибка."""
    with pytest.raises(Exception):
        translate("a = #(1, 2")


def test_cli(tmp_path):
    """CLI возвращает JSON и код выхода 0."""
    f = tmp_path / "in.txt"
    f.write_text("a is 1\nb = $a + 1$", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, TRANSLATOR, "-i", str(f)],
        capture_output=True, text=True
    )
    assert r.returncode == 0
    assert json.loads(r.stdout) == {"b": 2}


def test_cli_syntax_error_exit_code(tmp_path):
    """CLI возвращает код выхода 1 при синтаксической ошибке."""
    f = tmp_path / "bad.txt"
    f.write_text("a = #(1, 2", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, TRANSLATOR, "-i", str(f)],
        capture_output=True, text=True
    )
    assert r.returncode == 1
    assert "Синтаксическая ошибка" in r.stderr