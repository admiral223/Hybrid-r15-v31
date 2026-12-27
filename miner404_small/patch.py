from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from os.path import commonprefix

_BLOCK = re.compile(r"^<{5,9} ?SEARCH[ \t]*\n(.*?)^={5,9}[ \t]*\n(.*?)^>{5,9} ?REPLACE[ \t]*$", re.S | re.M)


@dataclass
class PatchResult:
    code: str | None
    applied: int = 0
    skipped: list[str] = field(default_factory=list)
    full: bool = False


def blocks(reply: str) -> list[tuple[str, str]]:
    return [(s, r) for s, r in _BLOCK.findall(reply or "")]


def _rstrip_lines(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.split("\n"))


def _replace_once(code: str, search: str, replace: str) -> tuple[str | None, str]:
    if not search.strip():
        return None, "empty SEARCH"
    n = code.count(search)
    if n == 1:
        return code.replace(search, replace, 1), ""
    if n > 1:
        return None, f"SEARCH found {n} times"
    lines, want = code.split("\n"), _rstrip_lines(search).rstrip("\n").split("\n")
    stripped = [line.rstrip() for line in lines]
    hits = [i for i in range(len(lines) - len(want) + 1) if stripped[i:i + len(want)] == want]
    if len(hits) != 1:
        return None, "SEARCH not found" if not hits else f"SEARCH found {len(hits)} times (ignoring trailing spaces)"
    i = hits[0]
    new = replace.rstrip("\n").split("\n") if replace.strip() else []
    return "\n".join(lines[:i] + new + lines[i + len(want):]), ""


def apply(code: str, reply: str, extract_full) -> PatchResult:
    found = blocks(reply)
    if not found:
        full = extract_full(reply)
        return PatchResult(code=full, full=full is not None, skipped=[] if full else ["no blocks and no module"])
    out, result = code, PatchResult(code=None)
    for search, replace in found:
        new, why = _replace_once(out, search, replace)
        if new is None:
            result.skipped.append(why)
        else:
            out, result.applied = new, result.applied + 1
    if result.applied:
        result.code = out
    return result


_RANGE = re.compile(r"^<{5,9} ?LINES (\d+)(?: ?- ?(\d+))?[ \t]*\n(.*?)^={5,9}[ \t]*\n(.*?)^>{5,9} ?REPLACE[ \t]*$", re.S | re.M)
_NUMBER = re.compile(r"^ *\d+\| ?")
_PREFIX = re.compile(r"^ *\d+\|")
_QUIET = re.compile(r"'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`[^`]*`|//[^\n]*")
NEAR = 8


def numbered(code: str) -> str:
    return "\n".join(f"{number}|{line}" for number, line in enumerate(code.split("\n"), 1))


def _locate(lines: list[str], number: int, start: str) -> int | None:
    """The line an edit means: the one with its number, else the only one close by that starts as quoted, else the one with
    its number when all but the end of the quote is right."""
    want = _NUMBER.sub("", start).strip()
    if not want:
        return number - 1 if 1 <= number <= len(lines) and not lines[number - 1].strip() else None
    for step in range(NEAR + 1):
        hits = [i for i in {number - 1 - step, number - 1 + step} if 0 <= i < len(lines) and lines[i].strip().startswith(want)]
        if hits:
            return hits[0] if len(hits) == 1 else None
    line = lines[number - 1].strip() if 1 <= number <= len(lines) else ""
    alike = len(commonprefix([want, line]))
    if alike >= max(12, 0.8 * len(want)):
        return number - 1
    # some replies put the quoted start in quotation marks, a few also with a backslash before the marks inside it
    if len(want) < 2 or want[0] != want[-1] or want[0] not in "\"'`":
        return None
    inner = want[1:-1]
    plain = re.sub(r"\\([\"'`\\])", r"\1", inner)
    found = _locate(lines, number, inner)
    return found if found is not None or plain == inner else _locate(lines, number, plain)


def _alike(one: str, other: str) -> float:
    return SequenceMatcher(None, one.strip(), other.strip()).ratio()


def _settle(lines: list[str], number: int, found: int | None, row: str) -> int | None:
    """The line with the edit's own number in place of the one its quote led to, when `row`, the new line that takes its
    place, repeats the numbered line and not the found one: some replies quote the start of the statement instead."""
    if found is None or found == number - 1 or not 1 <= number <= len(lines):
        return found
    by_number = _alike(row, lines[number - 1])
    return number - 1 if by_number >= 0.6 and by_number > _alike(row, lines[found]) + 0.1 else found


def _open_brackets(rows: list[str]) -> list[int]:
    """Opened minus closed brackets of each kind, without the ones in strings and line comments."""
    text = _QUIET.sub("", "\n".join(rows))
    return [text.count(one) - text.count(other) for one, other in ("{}", "()", "[]")]


def _by_indent(lines: list[str], found: int, start: str) -> int:
    """The nearest line, at most 3 away, that starts as quoted with the quote's indentation as well; else the found one."""
    want = _PREFIX.sub("", start).rstrip()
    near = [i for step in range(4) for i in (found - step, found + step) if 0 <= i < len(lines)] if want else []
    return next((i for i in near if lines[i].startswith(want)), found)


def finished_lines(reply: str) -> int:
    """How many complete line edits a reply holds, also when it stops in the middle of the next one."""
    return len(_RANGE.findall(reply or ""))


Edit = tuple[int, int, list[str]]  # first and last line (0-based, inclusive) and the lines that replace them


def line_edits(code: str, reply: str, skipped: list[str] | None = None) -> list[Edit]:
    """The finished edits of a reply that can be placed in `code`, without overlaps; `skipped` takes the reasons of the others."""
    lines, out = code.split("\n"), []
    skipped = [] if skipped is None else skipped
    for first, last, quoted, new in _RANGE.findall(reply or ""):
        quotes = quoted.rstrip("\n").split("\n")
        if last and int(first) - int(last) > NEAR and len(last) < len(first):  # a shortened range: 115-29 means 115-129
            last = first[:-len(last)] + last
        start = _locate(lines, int(first), quotes[0])
        # a range with one quoted start ends in an empty line, or its end cannot be checked and the edit is left out
        stop = start if not last or last == first else _locate(lines, int(last), quotes[-1] if len(quotes) > 1 else "")
        rows = new[:-1].split("\n") if new.strip() else []
        if rows and all(_NUMBER.match(row) for row in rows if row.strip()):
            rows = [_NUMBER.sub("", row, count=1) for row in rows]
        if rows and last and last != first:
            start, stop = _settle(lines, int(first), start, rows[0]), _settle(lines, int(last), stop, rows[-1])
        if start is not None and stop is not None and start <= stop and _open_brackets(rows) != _open_brackets(lines[start:stop + 1]):
            # lines alike but for their indentation, such as closing brackets: the edit may mean the one next to the found one
            first_line = _by_indent(lines, start, quotes[0])
            last_line = first_line if stop == start else _by_indent(lines, stop, quotes[-1]) if len(quotes) > 1 else stop
            if first_line <= last_line and _open_brackets(rows) == _open_brackets(lines[first_line:last_line + 1]):
                start, stop = first_line, last_line
        if start is None or stop is None or stop < start:
            skipped.append(f"lines {first}-{last or first} do not match")
        elif any(start <= b and a <= stop for a, b, _ in out):
            skipped.append(f"lines {first}-{last or first} overlap another edit")
        else:
            out.append((start, stop, rows))
    return out


def put_lines(code: str, edits: list[Edit]) -> str:
    """`code` with the edits made; every line number refers to `code` as it was sent."""
    lines = code.split("\n")
    for start, stop, rows in sorted(edits, key=lambda edit: edit[0], reverse=True):
        lines[start:stop + 1] = rows
    return "\n".join(lines)


def apply_lines(code: str, reply: str, extract_full) -> PatchResult:
    """Edits given as line ranges of `code`. All numbers refer to `code` as it was sent. A reply without any goes to apply."""
    if not _RANGE.search(reply or ""):
        return apply(code, reply, extract_full)
    result = PatchResult(code=None)
    edits = line_edits(code, reply, result.skipped)
    result.applied = len(edits)
    if edits:
        result.code = put_lines(code, edits)
    return result
