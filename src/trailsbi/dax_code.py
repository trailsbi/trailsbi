# SPDX-License-Identifier: Apache-2.0
"""The structure of a DAX expression, for the best practice rules: its tokens, calls and arguments.

Comments and what strings say are gone before anything is matched, and a name in quotes or brackets
is one token, so a rule only ever sees code.
"""

from __future__ import annotations

import re

from .dax import DAX_KW, dax_clean

_TOKEN = re.compile(
    r"'(?:[^']|'')*'|\[(?:[^\]]|\]\])*\]|\"\"|[^\W\d][\w.]*|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
    r"|&&|\|\||<>|<=|>=|==|\S"
)
_OPEN, _CLOSE = {"(", "{"}, {")", "}"}
# What ends a term of a sum.
_ENDS_TERM = {"+", "-", ",", "&", "&&", "||", "=", "==", "<>", "<", ">", "<=", ">="}


def tokens(expr: str) -> list:
    return _TOKEN.findall(dax_clean(expr or ""))


def is_word(token: str) -> bool:
    return token[0].isalpha() or token[0] == "_"


def is_number(token: str) -> bool:
    return token[0].isdigit() or (token[0] == "." and len(token) > 1)


def is_keyword(token: str) -> bool:
    return token.upper() in DAX_KW


def is_table(token: str) -> bool:
    """Whether a token can be a table's name."""
    return token[0] == "'" or (is_word(token) and not is_keyword(token))


def name(token: str) -> str:
    """The name in a table's or field's token."""
    if token[0] == "'":
        return token[1:-1].replace("''", "'")
    if token[0] == "[":
        return token[1:-1].replace("]]", "]")
    return token


def closing(toks: list, i: int) -> int:
    """Where the parenthesis that opens at `i` closes; the end when it doesn't."""
    depth = 0
    for j in range(i, len(toks)):
        depth += (toks[j] in _OPEN) - (toks[j] in _CLOSE)
        if depth == 0:
            return j
    return len(toks)


def arguments(inside: list) -> list:
    """The arguments in the tokens between a call's parentheses."""
    out, depth = [[]], 0
    for t in inside:
        depth += (t in _OPEN) - (t in _CLOSE)
        if t == "," and depth == 0:
            out.append([])
        else:
            out[-1].append(t)
    return out if inside else []


def called(toks: list) -> set:
    """The functions that are called, in lower case."""
    return {a.lower() for a, b in zip(toks, toks[1:]) if b == "(" and is_word(a) and not is_keyword(a)}


def calls_of(toks: list, *functions: str):
    """The arguments of each call of the functions (lower case), as lists of tokens."""
    for i, t in enumerate(toks[:-1]):
        if toks[i + 1] == "(" and t.lower() in functions:
            yield arguments(toks[i + 2 : closing(toks, i + 1)])


def refs(toks: list) -> tuple:
    """([(table, name)], [names without a table]). `Sales[Date].[Year]` is one use, of Sales[Date]."""
    qual, bare = [], []
    for i, t in enumerate(toks):
        if t[0] != "[":
            continue
        before = toks[i - 1] if i else ""
        if before and is_table(before):
            qual.append((name(before), name(t)))
        elif not (before == "." and i > 1 and toks[i - 2][0] == "["):
            bare.append(name(t))
    return qual, bare


def date_parts(toks: list) -> list:
    """[(table, column)] of each `Sales[Date].[Year]`, which needs the column's date hierarchy."""
    return [
        (name(toks[i]), name(toks[i + 1]))
        for i in range(len(toks) - 3)
        if is_table(toks[i]) and toks[i + 1][0] == "[" and toks[i + 2] == "." and toks[i + 3][0] == "["
    ]


def field(toks: list) -> tuple | None:
    """(table or "", name) when the tokens start with a field."""
    if toks and toks[0][0] == "[":
        return "", name(toks[0])
    if len(toks) > 1 and is_table(toks[0]) and toks[1][0] == "[":
        return name(toks[0]), name(toks[1])
    return None


def variables(toks: list) -> dict:
    """{variable in lower case: the tokens of its definition}."""
    out = {}
    for i, t in enumerate(toks):
        if t.upper() != "VAR" or toks[i + 2 : i + 3] != ["="]:
            continue
        depth, end = 0, i + 3
        while end < len(toks):
            depth += (toks[end] in _OPEN) - (toks[end] in _CLOSE)
            if depth < 0 or (depth == 0 and toks[end].upper() in ("VAR", "RETURN")):
                break
            end += 1
        out[toks[i + 1].lower()] = toks[i + 3 : end]
    return out


def unused_variables(toks: list) -> list:
    """The variables that nothing after their definition uses, as they are written, in order. A name
    can be used again in an inner VAR ... RETURN: each use counts for the innermost one."""
    found, blocks, depth = [], [], 0  # found: [name, used]; the innermost block is last

    def current(at):
        """The innermost block at this depth, whose RETURN may still be to come."""
        return blocks[-1] if blocks and blocks[-1]["depth"] == at else None

    def settle(block):
        """From here on the block's last variable can be used."""
        if block["new"]:
            block["names"][block["new"][0].lower()] = block["new"]
            block["new"] = None

    for i, t in enumerate(toks):
        if t in _OPEN:
            depth += 1
        elif t in _CLOSE or t == ",":
            while blocks and blocks[-1]["depth"] >= depth:
                blocks.pop()
            depth -= t in _CLOSE
        elif t.upper() == "VAR" and toks[i + 2 : i + 3] == ["="]:
            inner = i and toks[i - 1].upper() in ("=", "RETURN")
            if not inner:  # another variable of the block that is still open here
                while (block := current(depth)) and block["returned"]:
                    blocks.pop()
            block = None if inner else current(depth)
            if not block:
                block = {"depth": depth, "names": {}, "new": None, "returned": False}
                blocks.append(block)
            settle(block)
            block["new"] = [toks[i + 1], False]
            found.append(block["new"])
        elif t.upper() == "RETURN":
            while (block := current(depth)) and block["returned"]:
                blocks.pop()
            if block:
                settle(block)
                block["returned"] = True
        elif is_word(t) and toks[i + 1 : i + 2] != ["("] and not (i and toks[i - 1].upper() == "VAR"):
            owner = next((b["names"][t.lower()] for b in reversed(blocks) if t.lower() in b["names"]), None)
            if owner:
                owner[1] = True
    return [name for name, used in found if not used]


def bare(toks: list) -> list:
    """The tokens without the parentheses around all of them."""
    while len(toks) > 1 and toks[0] == "(" and closing(toks, 0) == len(toks) - 1:
        toks = toks[1:-1]
    return toks


def constant(toks: list, made: dict) -> bool:
    """Whether the tokens only have numbers in them, or variables that do."""
    seen = False
    for t in toks:
        if is_number(t):
            seen = True
        elif is_word(t):
            rest = {k: v for k, v in made.items() if k != t.lower()}
            if t.lower() not in made or not constant(made[t.lower()], rest):
                return False
            seen = True
        elif t not in {"+", "-", "*", "/", "(", ")", "^"}:
            return False
    return seen


_GIVE_TEXT = {"format", "concatenate", "concatenatex", "combinevalues", "upper", "lower", "left", "right"}
_GIVE_TEXT |= {"mid", "substitute", "replace", "trim", "rept", "unichar"}


def gives_text(toks: list, made: dict | None = None) -> bool:
    """Whether the result is plainly text: a string, joined text, or what a text function returns."""
    made = variables(toks) if made is None else made
    depth, start = 0, 0
    for i, t in enumerate(toks):
        depth += (t in _OPEN) - (t in _CLOSE)
        if depth == 0 and t.upper() == "RETURN":
            start = i + 1
    toks = bare(toks[start:])
    if len(toks) == 1:
        low = toks[0].lower()
        rest = {k: v for k, v in made.items() if k != low}
        return toks[0] == '""' or (low in made and gives_text(made[low], rest))
    if "&" in _top_level(toks):
        return True
    if len(toks) < 2 or toks[1] != "(" or closing(toks, 1) != len(toks) - 1:
        return False
    function, args = toks[0].lower(), arguments(toks[2:-1])
    if function in ("if", "if.eager"):
        return any(gives_text(a, made) for a in args[1:])
    if function == "switch":
        return any(gives_text(a, made) for a in args[2::2] + args[-1:])
    return function in _GIVE_TEXT


def without(toks: list, functions: set) -> list:
    """The tokens without the calls of these functions (lower case)."""
    out, i = [], 0
    while i < len(toks):
        if toks[i].lower() in functions and toks[i + 1 : i + 2] == ["("]:
            i = closing(toks, i + 1)
        else:
            out.append(toks[i])
        i += 1
    return out


def _operand(toks: list, i: int) -> list:
    """What is divided by, from `i`, with the powers it is raised to."""
    out = _one_operand(toks, i)
    end = i + len(out)
    return [*out, "^", *_operand(toks, end + 1)] if out and toks[end : end + 1] == ["^"] else out


def _one_operand(toks: list, i: int) -> list:
    """A number, a name, a call or what is in parentheses, with its sign."""
    start = i
    while i < len(toks) and toks[i] in "+-":
        i += 1
    if i >= len(toks):
        return []
    if toks[i] in _OPEN:
        return toks[start : closing(toks, i) + 1]
    if toks[i + 1 : i + 2] == ["("] and is_word(toks[i]):
        return toks[start : closing(toks, i + 1) + 1]
    if is_table(toks[i]) and toks[i + 1 : i + 2] and toks[i + 1][0] == "[":
        return toks[start : i + 2]
    return toks[start : i + 1]


def divides(toks: list, made: dict | None = None) -> bool:
    """Whether something is divided by `/` by anything but a fixed number that isn't 0."""
    made = variables(toks) if made is None else made
    by = [_operand(toks, i + 1) for i, t in enumerate(toks) if t == "/"]
    return any(x == ["0"] or not constant(x, made) for x in by)


def _top_level(toks: list) -> list:
    """The tokens outside every parenthesis, with each parenthesis and call kept as "()"."""
    out, i = [], 0
    while i < len(toks):
        if toks[i] in _OPEN:
            out.append("()")
            i = closing(toks, i)
        else:
            out.append(toks[i])
        i += 1
    return out


def _is_ratio(term: list, made: dict) -> bool:
    term = bare(term)
    if len(term) > 1 and term[0].lower() == "divide" and term[1] == "(":
        args = arguments(term[2 : closing(term, 1)])
        return len(args) < 2 or not constant(args[1], made)
    return "/" in _top_level(term) and divides(term, made)


def adds_number_to_ratio(toks: list) -> bool:
    """`1 - x / y`, `1 + DIVIDE(x, y)` or `DIVIDE(x, y) - 1`, unless an IF or
    SWITCH(TRUE(), ...) checks for blank first."""
    made = variables(toks)
    guards = []  # (first token, last token) of each IF or SWITCH with a condition that checks for blank
    for i, t in enumerate(toks[:-1]):
        if t.lower() in ("if", "if.eager") and toks[i + 1] == "(":
            end = closing(toks, i + 1)
            args = arguments(toks[i + 2 : end])
            if args and "isblank" in called(args[0]):
                guards.append((i, end))
        elif t.lower() == "switch" and toks[i + 1] == "(":
            end = closing(toks, i + 1)
            args = arguments(toks[i + 2 : end])
            on_true = args and args[0][:1] and args[0][0].lower() == "true"
            if on_true and any("isblank" in called(a) for a in args[1:-1:2]):
                guards.append((i, end))
    for i, t in enumerate(toks):
        if t not in "+-" or not i or any(a < i < b for a, b in guards):
            continue
        before = toks[i - 1]
        if before in _ENDS_TERM | _OPEN | {"*", "/", "^"} or (is_word(before) and is_keyword(before)):
            continue  # a sign, not a sum
        depth, a = 0, i - 1
        while a >= 0:
            depth += (toks[a] in _CLOSE) - (toks[a] in _OPEN)
            if depth < 0 or (depth == 0 and (toks[a] in _ENDS_TERM or _ends(toks[a]))):
                break
            a -= 1
        depth, b = 0, i + 1
        while b < len(toks):
            depth += (toks[b] in _OPEN) - (toks[b] in _CLOSE)
            if depth < 0 or (depth == 0 and b > i + 1 and (toks[b] in _ENDS_TERM or _ends(toks[b]))):
                break
            b += 1
        left, right = bare(toks[a + 1 : i]), bare(toks[i + 1 : b])
        for number, ratio in ((left, right), (right, left)):
            if len(number) == 1 and is_number(number[0]) and _is_ratio(ratio, made):
                return True
    return False


def _ends(token: str) -> bool:
    return is_word(token) and token.upper() in ("RETURN", "VAR", "IN", "ASC", "DESC", "NOT")


def filter_arguments(toks: list) -> list:
    """Every filter given to CALCULATE or CALCULATETABLE, without a KEEPFILTERS around it. A variable
    is its definition."""
    made = variables(toks)

    def plain(a, seen=()):
        a = bare(a)
        if len(a) == 1 and a[0].lower() in made and a[0].lower() not in seen:
            return plain(made[a[0].lower()], (*seen, a[0].lower()))
        if len(a) > 1 and a[0].lower() == "keepfilters" and closing(a, 1) == len(a) - 1:
            return plain(a[2:-1], seen)
        return a

    return [plain(a) for args in calls_of(toks, "calculate", "calculatetable") for a in args[1:]]


def same_code(expr: str) -> str:
    """A key that two expressions share when they are the same apart from comments, spacing and letter
    case outside strings; "" when there is no code."""
    said = []
    toks = _TOKEN.findall(dax_clean(expr or "", said))
    return "\0".join([" ".join(toks).lower(), *said]) if toks else ""
