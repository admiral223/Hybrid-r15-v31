"""A module's source without its layout: the same tokens in the same lines, so it draws the same picture and costs fewer tokens to send."""

import re

_SPACE = re.compile(r"[ \t\r\f\v\u00a0\ufeff]+")
_NAME = re.compile(r"[^\W\d][\w$]*|[$#][\w$]*")
_NUMBER = re.compile(r"0[xXbBoO][\da-fA-F_]+n?|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?n?")
_TEXT = re.compile(r"'(?:\\[\s\S]|[^'\\\n])*'|\"(?:\\[\s\S]|[^\"\\\n])*\"")
_REGEX = re.compile(r"/(?![*/])(?:\\[^\n]|\[(?:\\[^\n]|[^\]\\\n])*\]|[^/\\\[\n])+/[a-z]*")
_SIGN = re.compile(r">>>=|\.\.\.|===|!==|\*\*=|<<=|>>=|>>>|&&=|\|\|=|\?\?=|=>|==|!=|<=|>=|&&|\|\||\?\?|\?\.(?!\d)|\+\+|--|\+=|-=|\*=|/=|%=|&=|\|=|\^=|\*\*|<<|>>|[{}()\[\];,<>+\-*/%&|^!~?:=.@]")
_PLAIN = re.compile(r"\d*\.\d+")
_BEFORE_REGEX = frozenset("return typeof instanceof in of new delete void throw case do else yield await".split())
_CONDITIONS = frozenset(("if", "while", "for", "with"))
_DIGITS = "0123456789"
_WORD = re.compile(r"[\w$]")


class Unsure(ValueError):
    """The source holds something this reader does not take apart safely."""


def _template(code: str, at: int) -> int:
    """The end of the template literal that starts at `at`."""
    at += 1
    while at < len(code):
        if code[at] == "\\":
            at += 2
        elif code[at] == "`":
            return at + 1
        elif code.startswith("${", at):
            depth, at = 1, at + 2
            while depth:
                if at >= len(code):
                    raise Unsure("template")
                if code[at] == "`":
                    at = _template(code, at)
                    continue
                text = _TEXT.match(code, at)
                if text:
                    at = text.end()
                    continue
                if code[at] == "/":  # a comment or a regular expression in here is rare: left alone
                    if code[at + 1:at + 2] in ("/", "*"):
                        raise Unsure("comment in a template")
                depth += (code[at] == "{") - (code[at] == "}")
                at += 1
        else:
            at += 1
    raise Unsure("template")


def tokens(code: str) -> list[tuple[str, bool, bool]]:
    """(token, a line break before it, a space or comment before it), without comments."""
    out: list[tuple[str, bool, bool]] = []
    at, line, gap = 0, False, False
    heads: list[bool] = []  # for every open bracket: whether it holds the condition of a statement
    condition = False  # the last token closed such a bracket
    while at < len(code):
        one = code[at]
        if one == "\n" or one in "\u2028\u2029":
            line, at = True, at + 1
            continue
        space = _SPACE.match(code, at)
        if space:
            gap, at = True, space.end()
            continue
        if code.startswith("//", at):
            end = code.find("\n", at)
            gap, at = True, len(code) if end < 0 else end
            continue
        if code.startswith("/*", at):
            end = code.find("*/", at + 2)
            if end < 0:
                raise Unsure("comment")
            line, gap, at = line or "\n" in code[at:end], True, end + 2
            continue
        last = out[-1][0] if out else ""
        if one == "`":
            end = _template(code, at)
        elif one in "'\"":
            text = _TEXT.match(code, at)
            if not text:
                raise Unsure("text")
            end = text.end()
        elif one in _DIGITS or (one == "." and code[at + 1:at + 2] in _DIGITS and at + 1 < len(code)):
            end = _NUMBER.match(code, at).end()
            if _WORD.match(code, end):
                raise Unsure("number")
        elif one == "/" and (not last or last in _BEFORE_REGEX or not (_WORD.match(last[-1]) or last[-1] in ")]}'\"`/" or last in ("++", "--"))):
            found = _REGEX.match(code, at)
            if not found:
                raise Unsure("regular expression")
            end = found.end()
        elif one == "/" and (last == "}" or last == ")" and (line or condition)):  # it could start a statement with a regular expression
            raise Unsure("a slash after a bracket")
        else:
            found = _NAME.match(code, at) or _SIGN.match(code, at)
            if not found:
                raise Unsure(f"sign {one!r}")
            end = found.end()
        condition = False
        if one == "(":
            heads.append(last in _CONDITIONS)
        elif one == ")":
            condition = bool(heads) and heads.pop()
        out.append((code[at:end], line, gap))
        at, line, gap = end, False, False
    return out


def _shorter(token: str, following: str) -> str:
    """The same decimal number with fewer signs: 0.50 is .5 and 2.0 is 2."""
    if not _PLAIN.fullmatch(token) or following[:1] == ".":
        return token
    whole, part = token.split(".")
    whole, part = whole.lstrip("0"), part.rstrip("0")
    return f"{whole}.{part}" if part else whole or "0"


def bare(code: str) -> str:
    """`code` without comments, indentation, empty lines and spaces that JavaScript does not need; unchanged where that is not safe."""
    try:
        read = tokens(code)
        out: list[str] = []
        end = ""
        for number, (token, line, gap) in enumerate(read):
            text = _shorter(token, read[number + 1][0] if number + 1 < len(read) else "")
            if line:
                out.append("\n" if out else "")
            elif gap and end and ((_WORD.match(end) and _WORD.match(text[0])) or (end in "+-/" and text[0] in (end, "*") and end + text[0] != "-*" and end + text[0] != "+*")
                                  or (end.isdigit() and text[0] == ".") or (end == "<" and text[0] == "!")):
                out.append(" ")
            out.append(text)
            end = text[-1]
        thin = "".join(out) + "\n"
        again = tokens(thin)
    except (Unsure, RecursionError):
        return code
    same = len(again) == len(read) and all(
        one[1] == two[1] and (one[0] == two[0] or (_PLAIN.fullmatch(one[0]) is not None and float(one[0]) == float(two[0])))
        for one, two in zip(read[1:], again[1:], strict=True)) and read[:1] and read[0][0] == again[0][0]
    return thin if same else code
