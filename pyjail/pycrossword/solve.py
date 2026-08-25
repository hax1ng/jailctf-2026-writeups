#!/usr/bin/env python3.14
"""Python Crossword solver for jailCTF 2026 pycrossword."""
from __future__ import annotations

import ast
import json
import re
import sys
from collections import defaultdict, deque

OBJ = open("/tmp/puzzle.js").read()
layout = json.loads(re.search(r"layout:(\[[^\]]+\])", OBJ).group(1))
ROWS, COLS = len(layout), len(layout[0])

clues: list[dict] = []
for m in re.finditer(
    r'\{row:(\d+),col:(\d+),direction:"(across|down)",expected:("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')\}',
    OBJ,
):
    r, c, d, exp = m.groups()
    exp_val = json.loads(exp) if exp[0] == '"' else ast.literal_eval(exp)
    clues.append(
        {"row": int(r), "col": int(c), "dir": d, "expected": exp_val, "id": len(clues)}
    )

fixed: dict[tuple[int, int], str] = {}
for m in re.finditer(
    r'\{row:(\d+),col:(\d+),value:("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')\}', OBJ
):
    r, c, v = m.groups()
    fixed[(int(r), int(c))] = ast.literal_eval(v)

blockers = [
    (int(a), int(b), e)
    for a, b, e in re.findall(r'\{row:(\d+),col:(\d+),edge:"(\w+)"\}', OBJ)
]

cells: list[dict] = []
for r in range(ROWS):
    for c in range(COLS):
        s = layout[r][c]
        across, down = s in "AB", s in "DB"
        kind = "black" if across or down else ("white" if s == "." else "gray")
        cells.append(
            {
                "kind": kind,
                "fixed": (r, c) in fixed,
                "value": fixed.get((r, c), ""),
                "blockers": {"top": 0, "right": 0, "bottom": 0, "left": 0},
            }
        )

opp = {"top": "bottom", "right": "left", "bottom": "top", "left": "right"}


def neigh(idx: int, edge: str) -> int | None:
    r, c = divmod(idx, COLS)
    if edge == "top" and r > 0:
        return idx - COLS
    if edge == "right" and c < COLS - 1:
        return idx + 1
    if edge == "bottom" and r < ROWS - 1:
        return idx + COLS
    if edge == "left" and c > 0:
        return idx - 1
    return None


for r, c, edge in blockers:
    i = r * COLS + c
    cells[i]["blockers"][edge] = 1
    n = neigh(i, edge)
    if n is not None:
        cells[n]["blockers"][opp[edge]] = 1

DIRS = {
    "across": (0, 1, "right", "left"),
    "down": (1, 0, "bottom", "top"),
}


def walk(origin: int, direction: str) -> list[int]:
    dr, dc, edge, opposite = DIRS[direction]
    n: list[int] = []
    o = origin
    while True:
        if cells[o]["blockers"][edge]:
            break
        l, s = o // COLS + dr, o % COLS + dc
        if not (0 <= l < ROWS and 0 <= s < COLS):
            break
        a = l * COLS + s
        if cells[a]["kind"] != "white" or cells[a]["blockers"][opposite]:
            break
        n.append(a)
        o = a
    return n


for cl in clues:
    cl["cells"] = walk(cl["row"] * COLS + cl["col"], cl["dir"])
    cl["len"] = len(cl["cells"])
    cl["pattern"] = "".join(
        cells[i]["value"] if cells[i]["fixed"] else "?" for i in cl["cells"]
    )


def ok_chars(s: str) -> bool:
    return all(33 <= ord(c) <= 126 for c in s)


def matches_pattern(expr: str, pattern: str) -> bool:
    return len(expr) == len(pattern) and all(
        p == "?" or p == e for p, e in zip(pattern, expr)
    )


def evaluates(expr: str, expected: str) -> bool:
    try:
        return str(eval(expr, {}, {})) == expected  # noqa: S307 — CTF solver
    except Exception:
        return False


# Core expressions that eval to each expected value (no padding yet).
CORES: dict[str, list[str]] = {
    "Ellipsis": ["..."],
    "<built-in function hex>": ["hex"],
    "100000.0": ["1e5", "1E5", "10**5"],
    "[]": ["[]", "[*()]", "list()"],
    "1": ["1", "+1", "~~1", "-~0", "0**0", "1^0", "1|0", "1//1"],
    "-100": ["~99", "-100"],
    "-1": ["~0", "-1"],
    "()": ["()", "(())", "tuple()"],
    "2.0": ["2.", "2.0", "2e0"],
    "0": ["0", "+0", "-0", "0*1", "0^0", "0|0"],
    "None": ["None"],
    "{1}": ["{1}", "{1,1}"],
    "nan": ["1e999-1e999"],
    "106": ['ord("j")', "ord('j')", "0x6a", "106"],
    ".*": ['".*"', "'.*'"],
    "<class 'set'>": ["set"],
    "8=========D": ['"8=========D"', "'8=========D'"],
    "sssss": ["'s'*5", '"s"*5', '5*"s"', "5*'s'"],
    "orz": ["'orz'", '"orz"'],
    "['e', 'e']": ["[*'ee']", "['e']*2", '["e"]*2'],
    "[{()}, {()}]": ["[{()}]*2"],
    "False": ["False", "0>1", "1<0", "0in{1}", "1in{}"],
    "['', '', '']": ["['']*3", '[""]*3'],
    "True": ["True", "not[]", "not()", "not{}", "()is()", "1==1", "0==0"],
    "b'\\x00'": ["bytes(1)", 'b"\\0"', "b'\\0'", "bytes([0])"],
    "(0,)": ["(0,)", "0,", "(*[0],)"],
    "(0, True)": ["(0,True)", "(0,not[])", "(0,1>0)", "(0,1==1)"],
    "(True, False)": ["(1>0,1<0)", "(not[],1<0)", "(0==0,0!=0)", "(1==1,1==0)"],
    "<module 'builtins' (built-in)>": [],
    "0x1.999999999999ap+1": ["3.2.hex()"],
    "2.23606797749979": ["5**.5", "5**0.5"],
    "<built-in": ["str(hex)[:9]", "f'{hex}'[:9]"],
    "40.0000003": ["4e1+3e-7", "40.0000003"],
    "ඞ": ["chr(3486)", "'\\u0d9e'", '"\\u0d9e"'],
    "0.30000000000000004": [".1+.2", "0.1+0.2"],
    "00101110010001": [],
    "[True, False]": ["[True,False]", "[not[],1>1]", "[1>0,1<0]", "[0==0,0!=0]"],
    "3022222222": ["3022222222"],
    "Template(strings=('a', '?'), interpolations=(Interpolation(0, '0', None, '?'),))": [
        't"a{0:?}?"',
        "t'a{0:?}?'",
    ],
    "2.0508848357097653e-13": [],
    "<class 'types.GenericAlias'>": [
        "type(list[int])",
        "type(list[str])",
        "type(dict[str,str])",
    ],
    "<class 'generator'>": ["type(0for x in[])", "type(0for x in())"],
    "34": ["34", "0x22", "17*2"],
    "(476, 837, 158, 203, 125)": [],
    "-1568177438345428125": [],
    "2866919053816": [],
    "216": ["6**3", "9*8*3", "0xd8", "216"],
    "0.027391304347826086": ["63/2300"],
    "(0.9702487112814769+0.24211038444608945j)": [],
    "?!": ['"?!"', "'?!'"],
    "*********": ["'*'*9", '9*"*"', "9*'*'", "'*'*3*3"],
    "(1, <class 'str'>)": ["(1,str)"],
    "8": ["8"],
    "96": ["96"],
    "67": ["67"],
    "🐍": ['"\\N{SNAKE}"', "'\\N{SNAKE}'", "chr(128013)"],
    "0o0": ["oct(0)"],
}


def verify_cores() -> None:
    for exp, cores in list(CORES.items()):
        good = []
        for c in cores:
            if ok_chars(c) and evaluates(c, exp):
                good.append(c)
        CORES[exp] = good
        if not good:
            print(f"  NO CORE for {exp!r}")
        else:
            print(f"  {exp!r}: {good}")


def comment_pad(core: str, length: int, pattern: str) -> list[str]:
    """Pad with #comment to exact length, respecting pattern."""
    out = []
    if len(core) > length:
        return out
    if len(core) == length:
        if matches_pattern(core, pattern):
            out.append(core)
        return out
    # core + '#' + junk
    rem = length - len(core)
    if rem < 1:
        return out
    base = core + "#"
    if len(base) > length:
        return out
    if not all(pattern[i] == "?" or pattern[i] == base[i] for i in range(len(base))):
        return out
    # free positions in junk: use 'A' or fixed pattern char
    junk = "".join(
        pattern[i] if pattern[i] != "?" else "A" for i in range(len(base), length)
    )
    out.append(base + junk)
    # alternate fills
    for fill_char in ["#", "x", "0", "Z", " "]:
        if fill_char == " ":
            continue  # spaces illegal
        junk2 = "".join(
            pattern[i] if pattern[i] != "?" else fill_char
            for i in range(len(base), length)
        )
        out.append(base + junk2)
    return out


def expand_cores(core: str, expected: str, length: int) -> list[str]:
    """BFS expand core with wrappers/suffixes that preserve value."""
    seen = {core}
    q = deque([core])
    out = []
    wraps = [
        lambda e: f"({e})",
        lambda e: f"[{e}][0]",
        lambda e: f"({e},)[0]",
        lambda e: f"{e}or[]",
        lambda e: f"{e}or()",
        lambda e: f"{e}or{{}}",
        lambda e: f"[]and{e}" if e[:1].isalpha() or e[:1] in "([{\"'" else f"[]and({e})",
        lambda e: f"1and{e}" if e[:1].isalpha() or e[:1] in "([{\"'" else f"1and({e})",
        lambda e: f"0or{e}" if e[:1].isalpha() or e[:1] in "([{\"'" else f"0or({e})",
    ]
    suffixes = ["*1", "**1", "^0", "|0", "+0", "-0", "//1"]
    while q:
        cur = q.popleft()
        if len(cur) > length + 2:
            continue
        if len(cur) <= length and evaluates(cur, expected):
            out.append(cur)
        for w in wraps:
            try:
                nxt = w(cur)
            except Exception:
                continue
            if nxt in seen or not ok_chars(nxt) or len(nxt) > length + 4:
                continue
            try:
                if str(eval(nxt, {}, {})) == expected:
                    seen.add(nxt)
                    q.append(nxt)
            except Exception:
                pass
        for suf in suffixes:
            for nxt in (cur + suf, f"({cur}){suf}"):
                if nxt in seen or not ok_chars(nxt) or len(nxt) > length + 4:
                    continue
                try:
                    if str(eval(nxt, {}, {})) == expected:
                        seen.add(nxt)
                        q.append(nxt)
                except Exception:
                    pass
    return out


def candidates_for(cl: dict) -> list[str]:
    exp = cl["expected"]
    length = cl["len"]
    pattern = cl["pattern"]
    cands: set[str] = set()
    cores = CORES.get(exp, [])
    expanded: list[str] = []
    for core in cores:
        expanded.extend(expand_cores(core, exp, length))
    expanded = list(dict.fromkeys(expanded))  # unique preserve order
    for core in expanded:
        for expr in comment_pad(core, length, pattern):
            if evaluates(expr, exp) and matches_pattern(expr, pattern):
                cands.add(expr)
        if len(core) == length and matches_pattern(core, pattern) and evaluates(core, exp):
            cands.add(core)
    return sorted(cands)


def main() -> None:
    print("Verifying cores...")
    verify_cores()
    print("\n=== CANDIDATES ===")
    all_cands: dict[int, list[str]] = {}
    missing = []
    for cl in clues:
        cands = candidates_for(cl)
        all_cands[cl["id"]] = cands
        status = "OK" if cands else "NONE"
        if not cands:
            missing.append(cl)
        exp_show = repr(cl["expected"])[:50]
        print(
            f"{status} L{cl['len']:2d} {cl['row']:2d},{cl['col']:2d} {cl['dir']:6s} "
            f"pat={cl['pattern']!r:22s} n={len(cands):3d} exp={exp_show} "
            f"ex={cands[:2]}"
        )
    print(f"\nMissing {len(missing)}/{len(clues)} clues")
    for cl in missing:
        print(f"  L{cl['len']} pat={cl['pattern']!r} exp={cl['expected']!r}")


if __name__ == "__main__":
    main()
