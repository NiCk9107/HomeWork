#!/usr/bin/env python3
"""Транслятор конфигурационного языка.

Модуль реализует двухпроходное вычисление дерева разбора:
сбор объявлений констант и вычисление пар с подстановкой.
Результат выводится в формате JSON.
"""
import argparse
import json
import sys

from lark import Lark, Tree
from lark.exceptions import LarkError

GRAMMAR = r"""
    start: statement+

    statement: NAME "=" value          -> pair
             | NAME "is" value         -> const_decl

    value: NUMBER
         | STRING
         | NAME        -> const_ref
         | array
         | const_expr

    array: "#" "(" [value ("," value)*] ")"

    const_expr: "$" expr "$"

    expr: term (op term)*
    term: factor ("*" factor)*
    op: ADD | SUB
    ADD: "+"
    SUB: "-"

    factor: NUMBER                          -> number
          | NAME                            -> name_ref
          | NAME "(" value "," value ")"    -> func_call

    NAME:   /[a-zA-Z_][a-zA-Z0-9_]*/
    NUMBER: /[+-]?([1-9][0-9]*|0)/
    STRING: /@?"[^"\n]*"/

    %ignore /[ \t\r\n]+/
"""

parser = Lark(GRAMMAR, parser="lalr")


class Evaluator:
    """Двухпроходное вычисление дерева разбора.

    Проход 1: собирает объявления констант (имя is значение).
    Проход 2: вычисляет пары (имя = значение) с подстановкой констант.
    """

    def __init__(self, tree):
        """Запоминает дерево разбора и пустое окружение констант."""
        self.tree = tree
        self.env = {}

    def run(self):
        for stmt in self.tree.children:
            if stmt.data == "const_decl":
                name, value_node = stmt.children
                self.env[str(name)] = self.eval_value(value_node)
        result = {}
        for stmt in self.tree.children:
            if stmt.data == "pair":
                name, value_node = stmt.children
                result[str(name)] = self.eval_value(value_node)
        return result

    def eval_value(self, node):
        """Вычисляет узел value: число, строку, ссылку, массив или выражение."""
        child = node.children[0]
        if isinstance(child, Tree):
            return self.eval_tree_value(child)
        return self.eval_token(child, node.data)

    def eval_tree_value(self, child):
        """Вычисляет вложенную конструкцию value по типу поддерева."""
        if child.data == "const_ref":
            return self.lookup_const(str(child.children[0]))
        if child.data == "array":
            return self.eval_array(child)
        if child.data == "const_expr":
            return self.eval_expr(child.children[0])
        raise ValueError(f"Неожиданная конструкция: {child.data}")

    def eval_array(self, node):
        """Вычисляет элементы массива, включая вложенные конструкции."""
        values = []
        for item in node.children:
            if item is not None:
                values.append(self.eval_value(item))
        return values

    def eval_token(self, token, node_data):
        """Преобразует токен числа или строки в значение Python."""
        if token.type == "NUMBER":
            return int(token)
        if token.type == "STRING":
            text = str(token)
            return text[2:-1] if text.startswith("@") else text[1:-1]
        if node_data == "const_ref":
            return self.lookup_const(str(token))
        raise ValueError(f"Неожиданный токен: {token}")

    def lookup_const(self, name):
        """Возвращает значение константы из окружения по имени."""
        if name not in self.env:
            raise ValueError(f"Неизвестная константа '{name}'")
        return self.env[name]

    def eval_expr(self, node):
        """Вычисляет инфиксное выражение с операциями + и -."""
        result = None
        op = "+"
        for child in node.children:
            if isinstance(child, Tree) and child.data == "op":
                op = str(child.children[0])
            elif isinstance(child, Tree):
                term = self.eval_term(child)
                if result is None:
                    result = term
                elif op == "+":
                    result = result + term
                else:
                    result = result - term
            else:
                raise ValueError(f"Неожиданный элемент выражения: {child}")
        return result

    def eval_term(self, node):
        """Вычисляет произведение факторов."""
        result = self.eval_factor(node.children[0])
        for factor in node.children[1:]:
            result = result * self.eval_factor(factor)
        return result

    def eval_factor(self, node):
        """Вычисляет число, ссылку на константу или вызов concat()."""
        child = node.children[0]
        if node.data == "number":
            return int(child)
        if node.data == "name_ref":
            return self.lookup_const(str(child))
        if node.data == "func_call":
            func, a_node, b_node = node.children
            if str(func) != "concat":
                raise ValueError(f"Неизвестная функция '{func}'")
            a, b = self.eval_value(a_node), self.eval_value(b_node)
            if not isinstance(a, str) or not isinstance(b, str):
                raise ValueError("concat() применим только к строкам")
            return a + b
        raise ValueError(f"Неожиданный фактор: {node.data}")


def translate(text):
    """Разбирает текст на языке и возвращает словарь значений."""
    tree = parser.parse(text)
    return Evaluator(tree).run()


def main():
    """Точка входа: читает файл, транслирует, печатает JSON."""
    argp = argparse.ArgumentParser(
        description="Транслятор конфигурационного языка (вариант 4)"
    )
    argp.add_argument(
        "-i", "--input", required=True, help="Путь ко входному файлу"
    )
    args = argp.parse_args()

    try:
        with open(args.input, "r", encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        print(f"Ошибка чтения файла: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        result = translate(text)
    except LarkError as e:
        print(f"Синтаксическая ошибка:\n{e}", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"Ошибка вычисления: {e}", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()