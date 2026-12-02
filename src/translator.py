#!/usr/bin/env python3
"""Транслятор учебного конфигурационного языка (вариант 4) в JSON.
Вход: файл, путь к которому задаётся ключом командной строки (-i/--input).
Выход: JSON в stdout.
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
    op: ADD | SUB
    ADD: "+"
    SUB: "-"
    term: factor ("*" factor)*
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
        self.tree = tree
        self.env = {}

    def run(self):
        # Проход 1: объявления констант (имя is значение)
        for stmt in self.tree.children:
            if stmt.data == "const_decl":
                name, value_node = stmt.children
                self.env[str(name)] = self.eval_value(value_node)
        # Проход 2: пары имя = значение
        result = {}
        for stmt in self.tree.children:
            if stmt.data == "pair":
                name, value_node = stmt.children
                result[str(name)] = self.eval_value(value_node)
        return result

    def eval_value(self, node):
        child = node.children[0]
        if isinstance(child, Tree):
            if child.data == "const_ref":
                name = str(child.children[0])
                if name not in self.env:
                    raise ValueError(f"Неизвестная константа '{name}'")
                return self.env[name]
            if child.data == "array":
                values = []
                for item in child.children:
                    if item is not None:
                        values.append(self.eval_value(item))
                return values
            if child.data == "const_expr":
                return self.eval_expr(child.children[0])
            raise ValueError(f"Неожиданная конструкция: {child.data}")
        token = child
        if token.type == "NUMBER":
            return int(token)
        if token.type == "STRING":
            text = str(token)
            return text[2:-1] if text.startswith("@") else text[1:-1]
        if node.data == "const_ref":
            if str(token) not in self.env:
                raise ValueError(f"Неизвестная константа '{token}'")
            return self.env[str(token)]
        raise ValueError(f"Неожиданный токен: {token}")

    def eval_expr(self, node):
        result = None
        op = "+"
        for child in node.children:
            if isinstance(child, Tree) and child.data == "op":
                op = str(child.children[0])  # "+" или "-"
            elif isinstance(child, Tree):    # term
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
        result = self.eval_factor(node.children[0])
        for factor in node.children[1:]:
            result = result * self.eval_factor(factor)
        return result

    def eval_factor(self, node):
        child = node.children[0]
        if node.data == "number":
            return int(child)
        if node.data == "name_ref":
            if str(child) not in self.env:
                raise ValueError(f"Неизвестная константа '{child}'")
            return self.env[str(child)]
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
    tree = parser.parse(text)
    return Evaluator(tree).run()


def main():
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
