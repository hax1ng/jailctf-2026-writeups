#!/usr/bin/env python3.14
"""CSP solver for pycrossword with hand-curated candidate cores."""
from __future__ import annotations

import ast
import json
import re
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
                "blockers": {"top": 0, "right": 0, "bottom": 0, "left": 0},
            }
        )

opp = {"top": "bottom", "right": "left", "bottom": "top", "left": "right"}


def neigh(idx: int, edge: str) -> int | None:
    r, c = divmod(idx, COLS)
    return {
        "top": idx - COLS if r > 0 else None,
        "right": idx + 1 if c < COLS - 1 else None,
        "bottom": idx + COLS if r < ROWS - 1 else None,
        "left": idx - 1 if c > 0 else None,
    }[edge]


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
    cl["key"] = (cl["row"], cl["col"], cl["dir"])


def ok_chars(s: str) -> bool:
    return all(33 <= ord(c) <= 126 for c in s)


def evaluates(expr: str, expected: str) -> bool:
    try:
        return str(eval(expr, {}, {})) == expected  # noqa: S307
    except Exception:
        return False


def matches_fixed(expr: str, positions: list[int]) -> bool:
    for i, pos in enumerate(positions):
        r, c = divmod(pos, COLS)
        if (r, c) in fixed and expr[i] != fixed[(r, c)]:
            return False
    return True


def comment_pads(core: str, length: int, positions: list[int]) -> list[str]:
    """Generate exact-length variants via #padding and light wrappers."""
    out: list[str] = []
    variants = [core]
    for w in [
        lambda e: f"({e})",
        lambda e: f"{e}or[]",
        lambda e: f"{e}or()",
        lambda e: f"[{e}][0]",
        lambda e: f"+{e}" if e[0].isdigit() or e[0] == "." else None,
        lambda e: f"{e}*1",
        lambda e: f"{e}**1",
        lambda e: f"{e}^0",
        lambda e: f"{e}|0",
    ]:
        try:
            nxt = w(core) if callable(w) else None
        except Exception:
            nxt = None
        if nxt and ok_chars(nxt) and len(nxt) <= length and evaluates(nxt, "IMPOSSIBLE_PLACEHOLDER") is not None:
            try:
                if str(eval(nxt, {}, {})) == str(eval(core, {}, {})):
                    variants.append(nxt)
            except Exception:
                pass
    # also try core itself with known expected later
    seen = set()
    for base0 in variants:
        if base0 in seen:
            continue
        seen.add(base0)
        if len(base0) > length or not ok_chars(base0):
            continue
        if len(base0) == length:
            out.append(base0)
            continue
        rem = length - len(base0)
        if rem < 1:
            continue
        base = base0 + "#"
        if len(base) > length:
            continue
        for fill in "A#x0_Z":
            junk = fill * (length - len(base))
            # honor fixed cells in junk region
            chars = list(base + junk)
            ok = True
            for i, pos in enumerate(range(len(chars))):
                r, c = divmod(positions[i], COLS) if i < len(positions) else (0, 0)
            # rebuild with fixed
            chars = list(base)
            for i in range(len(base), length):
                r, c = divmod(positions[i], COLS)
                if (r, c) in fixed:
                    chars.append(fixed[(r, c)])
                else:
                    chars.append(fill)
            expr = "".join(chars)
            out.append(expr)
    return out


# Curated cores per expected value (short forms known to work)
CORES: dict[str, list[str]] = {
    "Ellipsis": ["..."],
    "<built-in function hex>": ["hex"],
    "100000.0": [".1e6", "1e5", "1E5", ".1E6"],
    "[]": ["[]", "[*()]", "list()"],
    "1": ["1", "+1", "~~1", "-~0", "0**0", "1^0", "1|0"],
    "-100": ["~99", "-100"],
    "-1": ["~0", "-1"],
    "()": ["()", "(())", "()[:]", "tuple()"],
    "2.0": ["2.", "2.0", "2e0"],
    "0": ["0", "+0", "-0", "0*1", "0^0", "0|0"],
    "None": ["None"],
    "{1}": ["{1}", "{1,1}"],
    "nan": ["0.*1e999", "1e999*0", "0*1e999", "1e999%1"],
    "106": ['ord("j")', "ord('j')", "0x6a", "106"],
    ".*": ['".*"', "'.*'"],
    "<class 'set'>": ["set"],
    "8=========D": ['f\'8{"="*9}D\'', 'f"8{\'=\'*9}D"'],
    "sssss": ["'s'*5", '"s"*5', '5*"s"', "5*'s'"],
    "orz": ["'orz'", '"orz"'],
    "['e', 'e']": ["[*'ee']", "['e']*2", '["e"]*2'],
    "[{()}, {()}]": ["[{()}]*2"],
    "False": ["False", "0>1", "1<0", "0in{1}", "1in{}", "0!=0", "1==0"],
    "['', '', '']": ["([N:=''])*3", "['']*3", '[""]*3'],
    "True": ["True", "not[]", "not()", "not{}", "()is()", "1==1", "0==0"],
    "b'\\x00'": ["bytes(1)", 'b"\\0"', "b'\\0'"],
    "(0,)": ["(0,)", "0,", "(*[0],)"],
    "(0, True)": ["(0,True)", "(0,not[])", "(0,1>0)", "(0,1==1)"],
    "(True, False)": ["(1>0,1<0)", "(not[],1<0)", "(0==0,0!=0)", "(1==1,1==0)"],
    "<module 'builtins' (built-in)>": ["id.__self__"],
    "0x1.999999999999ap+1": ["3.2.hex()"],
    "2.23606797749979": ["5**.5", "5**0.5"],
    "<built-in": ["'%.9s'%id", "'%.9s'%hex", "'%.9s'%ord", "'%.9s'%abs"],
    "40.0000003": ["4e1+3e-7", "40.0000003"],
    "ඞ": ["chr(3486)", "'\\u0d9e'", '"\\u0d9e"'],
    "0.30000000000000004": [".1+.2", "0.1+0.2"],
    "00101110010001": ["f'00{2961:b}'", "f\"00{2961:b}\"", "f'{2961:014b}'"],
    "[True, False]": ["[True,False]", "[not[],1>1]", "[1>0,1<0]", "[0==0,0!=0]"],
    "3022222222": ["3022222222"],
    "Template(strings=('a', '?'), interpolations=(Interpolation(0, '0', None, '?'),))": [
        't"a{0:?}?"',
        "t'a{0:?}?'",
    ],
    "2.0508848357097653e-13": [],  # still open
    "<class 'types.GenericAlias'>": [
        "type(list[int])",
        "type(list[str])",
        "type(dict[str,str])",
        "type(tuple[int])",
        "type(set[int])",
    ],
    "<class 'generator'>": ["type(0for x in[])", "type(0for x in())"],
    "34": ["34", "0x22", "17*2"],
    "(476, 837, 158, 203, 125)": [],  # still open
    "-1568177438345428125": [
        "~1568177438345428124",
        "-0x15c34912555c7c9d",
        "~0x15c34912555c7c9c",
    ],
    "2866919053816": ["14206**3", "8*7103**3", "7103**3*8"],
    "216": ["6**3", "9*8*3", "0xd8", "216"],
    "0.027391304347826086": [".63/23", "63/2300"],
    "(0.9702487112814769+0.24211038444608945j)": ["2**91j"],
    "?!": ['"?!"', "'?!'"],
    "*********": ["'*'*9", '9*"*"', "9*'*'", "'*'*3*3"],
    "(1, <class 'str'>)": ["1,str"],
    "8": ["8"],
    "96": ["96"],
    "67": ["67"],
    "🐍": ['"\\N{SNAKE}"', "'\\N{SNAKE}'"],
    "0o0": ["oct(0)"],
}


def build_candidates(cl: dict) -> list[str]:
    exp = cl["expected"]
    length = cl["len"]
    positions = cl["cells"]
    cands: set[str] = set()
    for core in CORES.get(exp, []):
        if not evaluates(core, exp):
            continue
        # direct
        if len(core) == length and ok_chars(core) and matches_fixed(core, positions):
            cands.add(core)
        # comment pad
        if len(core) < length:
            base = core + "#"
            if len(base) <= length:
                chars = list(base)
                ok = all(
                    (divmod(positions[i], COLS) not in [(r, c) for (r, c) in [divmod(positions[i], COLS)]] or True)
                    for i in range(len(base))
                )
                # check fixed on base portion
                good = True
                for i in range(len(base)):
                    r, c = divmod(positions[i], COLS)
                    if (r, c) in fixed and fixed[(r, c)] != base[i]:
                        good = False
                        break
                if good:
                    for fill in "A#x0_Zf":
                        tail = []
                        for i in range(len(base), length):
                            r, c = divmod(positions[i], COLS)
                            tail.append(fixed[(r, c)] if (r, c) in fixed else fill)
                        expr = base + "".join(tail)
                        if evaluates(expr, exp) and matches_fixed(expr, positions):
                            cands.add(expr)
        # light wrappers then pad
        for w in [
            lambda e: f"({e})",
            lambda e: f"{e}or[]",
            lambda e: f"{e}or()",
            lambda e: f"+{e}" if e[:1].isdigit() or e[:1] == "." else None,
            lambda e: f"{e}*1",
            lambda e: f"[{e}][0]",
        ]:
            try:
                nxt = w(core)
            except Exception:
                nxt = None
            if not nxt or not ok_chars(nxt) or len(nxt) > length:
                continue
            try:
                if str(eval(nxt, {}, {})) != exp:
                    continue
            except Exception:
                continue
            if len(nxt) == length and matches_fixed(nxt, positions):
                cands.add(nxt)
            elif len(nxt) < length:
                base = nxt + "#"
                good = True
                for i in range(min(len(base), length)):
                    r, c = divmod(positions[i], COLS)
                    if i < len(base) and (r, c) in fixed and fixed[(r, c)] != base[i]:
                        good = False
                        break
                if good and len(base) <= length:
                    for fill in "A#0_":
                        tail = []
                        for i in range(len(base), length):
                            r, c = divmod(positions[i], COLS)
                            tail.append(fixed[(r, c)] if (r, c) in fixed else fill)
                        expr = base + "".join(tail)
                        if evaluates(expr, exp) and matches_fixed(expr, positions):
                            cands.add(expr)
    return sorted(cands)


def main() -> None:
    domains: dict[int, list[str]] = {}
    print("Building domains...")
    for cl in clues:
        cands = build_candidates(cl)
        domains[cl["id"]] = cands
        status = "OK" if cands else "NONE"
        print(
            f"{status:4} L{cl['len']:2d} {cl['row']:2d},{cl['col']:2d} {cl['dir']:6s} "
            f"n={len(cands):3d} exp={cl['expected']!r:.40} ex={cands[:2]}"
        )

    # cell -> list of (clue_id, index_in_clue)
    cell_map: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for cl in clues:
        for i, pos in enumerate(cl["cells"]):
            cell_map[pos].append((cl["id"], i))

    def consistent(assign: dict[int, str]) -> bool:
        # assign: clue_id -> expr
        grid: dict[int, str] = {}
        for cid, expr in assign.items():
            cl = clues[cid]
            for i, pos in enumerate(cl["cells"]):
                if pos in grid and grid[pos] != expr[i]:
                    return False
                grid[pos] = expr[i]
        return True

    # AC-3 style: filter domains by pairwise cell agreement
    changed = True
    rounds = 0
    while changed and rounds < 50:
        changed = False
        rounds += 1
        # Build possible letters per cell
        cell_letters: dict[int, set[str]] = defaultdict(set)
        cell_known: dict[int, set[str]] = {}
        for pos, owners in cell_map.items():
            letter_sets = []
            for cid, idx in owners:
                ls = {expr[idx] for expr in domains[cid]}
                letter_sets.append(ls)
            if not letter_sets:
                continue
            inter = set.intersection(*letter_sets) if letter_sets else set()
            # also fixed
            r, c = divmod(pos, COLS)
            if (r, c) in fixed:
                inter = inter & {fixed[(r, c)]} if inter else {fixed[(r, c)]}
            cell_known[pos] = inter
        # filter domains
        for cl in clues:
            cid = cl["id"]
            new = []
            for expr in domains[cid]:
                ok = True
                for i, pos in enumerate(cl["cells"]):
                    if pos in cell_known and cell_known[pos] and expr[i] not in cell_known[pos]:
                        ok = False
                        break
                if ok:
                    new.append(expr)
            if len(new) < len(domains[cid]):
                changed = True
                domains[cid] = new

    print(f"\nAfter {rounds} propagation rounds:")
    missing = []
    for cl in clues:
        cands = domains[cl["id"]]
        status = "OK" if cands else "NONE"
        if not cands:
            missing.append(cl)
        if len(cands) <= 3:
            print(
                f"{status:4} L{cl['len']:2d} {cl['row']:2d},{cl['col']:2d} {cl['dir']:6s} "
                f"n={len(cands):3d} {cands}"
            )
        else:
            print(
                f"{status:4} L{cl['len']:2d} {cl['row']:2d},{cl['col']:2d} {cl['dir']:6s} "
                f"n={len(cands):3d} exp={cl['expected']!r:.30}"
            )

    print(f"\nMissing domains: {len(missing)}")
    for cl in missing:
        print(f"  L{cl['len']} {cl['row']},{cl['col']} {cl['dir']} exp={cl['expected']!r}")

    # Show partial grid from unique assignments
    grid = [[None] * COLS for _ in range(ROWS)]
    for (r, c), v in fixed.items():
        grid[r][c] = v
    for cl in clues:
        cands = domains[cl["id"]]
        if len(cands) == 1:
            for i, pos in enumerate(cl["cells"]):
                r, c = divmod(pos, COLS)
                grid[r][c] = cands[0][i]
    # also set letters where all candidates agree
    for pos, owners in cell_map.items():
        letters = None
        for cid, idx in owners:
            ls = {expr[idx] for expr in domains[cid]}
            letters = ls if letters is None else letters & ls
        if letters and len(letters) == 1:
            r, c = divmod(pos, COLS)
            grid[r][c] = next(iter(letters))

    print("\n=== GRID ===")
    for r in range(ROWS):
        row = ""
        for c in range(COLS):
            if cells[r * COLS + c]["kind"] == "black":
                row += "■"
            elif cells[r * COLS + c]["kind"] == "gray":
                row += "█"
            elif grid[r][c]:
                row += grid[r][c]
            else:
                row += "·"
        print(f"{r:2d} {row}")


if __name__ == "__main__":
    main()
