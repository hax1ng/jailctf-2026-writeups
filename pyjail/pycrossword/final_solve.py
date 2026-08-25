#!/usr/bin/env python3.14
"""Final pycrossword solver: fill grid, encode share token, submit for flag."""
from __future__ import annotations

import ast
import base64
import json
import re
import socket
import subprocess
import zlib
from collections import defaultdict

OBJ = open("/tmp/puzzle.js").read()
layout = json.loads(re.search(r"layout:(\[[^\]]+\])", OBJ).group(1))
ROWS, COLS = len(layout), len(layout[0])

clues = []
for m in re.finditer(
    r'\{row:(\d+),col:(\d+),direction:"(across|down)",expected:("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')\}',
    OBJ,
):
    r, c, d, exp = m.groups()
    exp_val = json.loads(exp) if exp[0] == '"' else ast.literal_eval(exp)
    clues.append({"row": int(r), "col": int(c), "dir": d, "expected": exp_val, "id": len(clues)})

fixed = {}
for m in re.finditer(
    r'\{row:(\d+),col:(\d+),value:("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')\}', OBJ
):
    r, c, v = m.groups()
    fixed[(int(r), int(c))] = ast.literal_eval(v)

blockers = [
    (int(a), int(b), e)
    for a, b, e in re.findall(r'\{row:(\d+),col:(\d+),edge:"(\w+)"\}', OBJ)
]


def kind(r, c):
    s = layout[r][c]
    if s in "ADB":
        return "black"
    if s == ".":
        return "white"
    return "gray"


opp = {"top": "bottom", "right": "left", "bottom": "top", "left": "right"}
B = defaultdict(set)


def neigh(r, c, edge):
    if edge == "top":
        return (r - 1, c) if r > 0 else None
    if edge == "right":
        return (r, c + 1) if c < COLS - 1 else None
    if edge == "bottom":
        return (r + 1, c) if r < ROWS - 1 else None
    if edge == "left":
        return (r, c - 1) if c > 0 else None


for r, c, e in blockers:
    B[(r, c)].add(e)
    n = neigh(r, c, e)
    if n:
        B[n].add(opp[e])


def walk(r0, c0, d):
    cells = []
    r, c = r0, c0
    while True:
        edge = "right" if d == "across" else "bottom"
        if edge in B[(r, c)]:
            break
        if d == "across":
            c += 1
        else:
            r += 1
        if not (0 <= r < ROWS and 0 <= c < COLS):
            break
        if kind(r, c) != "white":
            break
        oedge = "left" if d == "across" else "top"
        if oedge in B[(r, c)]:
            break
        cells.append((r, c))
    return cells


for cl in clues:
    cl["cells"] = walk(cl["row"], cl["col"], cl["dir"])
    cl["len"] = len(cl["cells"])
    cl["key"] = (cl["row"], cl["col"], cl["dir"])


def evaluates(expr, expected):
    try:
        return str(eval(expr, {}, {})) == expected  # noqa: S307
    except Exception:
        return False


# Curated solutions (must be consistent!)
SOLUTIONS = {
    (0, 2, "down"): "...",
    (0, 3, "down"): "2**91j",
    (0, 4, "down"): ".1e6",
    (0, 5, "down"): "hex",
    (0, 18, "down"): "2.",
    (1, 0, "across"): "3.2.hex()",
    (2, 0, "across"): "0.*1e999",
    (2, 9, "across"): "[*'ee']",
    (2, 9, "down"): "2*[{()}]",
    (2, 17, "across"): ".1+.2",
    (3, 18, "across"): "None#",
    (4, 2, "across"): "96",
    (4, 14, "across"): "'%.9s'%id",
    (5, 4, "down"): "chr(3486)",
    (5, 22, "across"): "8",
    (6, 11, "across"): 'f\'8{"="*9}D\'',
    (6, 11, "down"): "bin(7**6)[5:]",
    (7, 3, "down"): '"\\N{SNAKE}"',
    (11, 8, "down"): "bytes(1)",
    (11, 9, "down"): "oct(0)#[",
    (11, 14, "across"): "14206**3",
    (12, 7, "down"): "67",
    (12, 16, "across"): "1,str",
    (13, 15, "across"): ".63/23",
    (14, 23, "down"): "[]",
    (15, 4, "down"): "~99",
    (17, 6, "across"): "(())",
    (17, 13, "across"): "4e1+3e-7#",
    (17, 23, "down"): "0",
    (18, 6, "across"): "-1#",
    (19, 6, "across"): "()[:]",
    (19, 12, "across"): "id.__self__",
}

# Additional candidates for remaining clues (to be filled by search)
EXTRA_CANDS = {
    "34": ["34#" + "A" * 15, "0x22" + "#" * 14, "17*2" + "#" * 14],
    "<class 'set'>": ["set" + "#" * 7, "(set)" + "#" * 5],
    "(0,)": ["(*[0],)", "(0,)" + "##)", "0," + "###)"],
    "2.23606797749979": ["5**.5" + "#" * 4, "(5**.5)##"],
    "[]": ["[]##", "([])", "[*]()"],  # will filter
    "{1}": ["{1}###", "{1,1}#", "({1})#"],
    ".*": ['".*"' + "#" * 6, "'.*'" + "#" * 6],
    "[True, False]": [
        "[0==0,0!=0]##",
        "[1>0,1<0]####",
        "[not[],1>1]###",
        "[True,False]##",
    ],
    "3022222222": ["3022222222####"],
    "*********": ["'*'*9###", "9*'*'###", "'*'*3*3#"],
    "Template(strings=('a', '?'), interpolations=(Interpolation(0, '0', None, '?'),))": [
        't"a{0:?}?"or[]',
        "t'a{0:?}?'or[]",
        '(t"a{0:?}?")##',
    ],
    "1": ["~~1", "-~0", "0**0", "+1#", "(1)", "1##"],
    "<class 'types.GenericAlias'>": [
        "type(list[int])##",
        "type(list[str])##",
        "(type(list[int]))",
        "type(dict[str,str])#",
    ],
    "106": ["ord('j')", 'ord("j")', "0x6a####", "106#####"],
    "0": ["+0", "-0", "0#", "0*1"],
    "-1568177438345428125": [
        "~0x15c34912555c7c9c#)",  # 21 - too long
        "~1568177438345428124",  # ends 4
        "-0x15c34912555c7c9d#",  # 20 ends #
        "-1568177438345428125",  # ends 5
        "(~0x15c34912555c7c9c)",  # 21
        "~int(0x15c34912555c7c9c)",  # 24
    ],
    "2.0508848357097653e-13": [
        "(1)/int(2)**42##",  # close but wrong value
        "(1)/0x46f44ebe205#",  # 18, value ok, pattern?
        "(1)/int(0x46f44ebe205)",  # 22
        "int(0x46f44ebe205)**-1",  # 22
        "(1)/int('n921cc901',26)",  # 23
    ],
    "?!": ['"?!"##', "'?!'##", "('?!')#", '"?!"###'],
    "False": [
        "0>1####{#####",
        "False##{#####",
        "1<0####{#####",
        "0in{1}##{#####",
    ],
    "216": ["6**3#", "9*8*3", "0xd8#", "216##", "(216)", "+216#"],
    "(0, True)": ["(0,True)#", "(0,not[])", "(0,1>0)##", "(0,1==1)#"],
    "['', '', '']": ["([N:=''])*3##", "['']*3#######"],
    "orz": ["'orz'###", '"orz"###', "('orz')#"],
    "True": ["1==1or()", "1==1or[]", "not[]###", "True####", "()is()##"],
    "<class 'generator'>": ["type(0for x in[])", "type(0for x in())"],
    "sssss": ["'s'*5#0o000000000", '"s"*5#0o000000000', "5*'s'#0o000000000"],
    "(True, False)": ["(1>0,1<0)##", "(0==0,0!=0)#", "((1>0,1<0))", "(not[],1<0)"],
    "(476, 837, 158, 203, 125)": [
        "eval('476,837,158,203,125')",  # 27 too long
        "eval(b'476,837,158,203,125')",  # 28
    ],
}

# Fix empty False key collision - use per-clue candidates instead
# Build grid from SOLUTIONS
grid = {}
for (r, c), v in fixed.items():
    grid[(r, c)] = v

conflicts = []
for key, expr in SOLUTIONS.items():
    cl = next(c for c in clues if c["key"] == key)
    if len(expr) != cl["len"]:
        print(f"LEN mismatch {key}: {len(expr)} vs {cl['len']} {expr!r}")
        continue
    if not evaluates(expr, cl["expected"]):
        print(f"EVAL fail {key}: {expr!r} expected {cl['expected']!r}")
        continue
    for i, (r, c) in enumerate(cl["cells"]):
        ch = expr[i]
        if (r, c) in grid and grid[(r, c)] != ch:
            conflicts.append((r, c, grid[(r, c)], ch, key, expr))
        grid[(r, c)] = ch

print("Conflicts from SOLUTIONS:")
for c in conflicts:
    print(c)

print("\nGrid:")
for r in range(ROWS):
    row = ""
    for c in range(COLS):
        k = kind(r, c)
        if k == "black":
            row += "■"
        elif k == "gray":
            row += "█"
        else:
            row += grid.get((r, c), "·")
    print(f"{r:2d} {row}")

# Show unsolved clues with current pattern
print("\nUnsolved:")
for cl in clues:
    if cl["key"] in SOLUTIONS:
        continue
    pat = "".join(grid.get(p, "?") for p in cl["cells"])
    print(f"L{cl['len']:2d} {cl['row']:2d},{cl['col']:2d} {cl['dir']:6s} pat={pat!r:22s} exp={cl['expected']!r:.50}")
