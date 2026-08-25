#!/usr/bin/env python3.14
"""Full CSP solver for pycrossword with large candidate banks."""
from __future__ import annotations
import ast, json, re, zlib, base64
from collections import defaultdict

data = json.load(open("puzzle.json"))
ROWS, COLS = data["rows"], data["cols"]
layout = data["layout"]
clue_map = {(c["row"], c["col"], c["dir"]): c for c in data["clues"]}
fixed = {(r, c): v for r, c, v in data["fixed"]}

# Candidate bank: expected -> list of expressions
CANDS: dict[str, list[str]] = {
    "Ellipsis": ["..."],
    "(0.9702487112814769+0.24211038444608945j)": ["2**91j"],
    "100000.0": [".1e6", "1e5#", "10**5"],
    "<built-in function hex>": ["hex"],
    "2.0": ["2.", "2.0", "2e0", "1.+1"],
    "(0,)": ["0,#d8')", "0,####)", "(0,)##", "(*[0],)"],
    "0x1.999999999999ap+1": ["3.2.hex()"],
    "2.23606797749979": ["5**.5####", "(5**.5)##", "5**0.5###"],
    "[]": ["[]##", "([])", "[*()]", "list()"[0:4]+"##"],  # filter by len later
    "nan": ["0.*1e999", "1e999-1e999", "float('nan')"],
    "['e', 'e']": ["[*'ee']", "['e']*2", "2*['e']"],
    "[{()}, {()}]": ["2*[{()}]", "[{()}]*2"],
    "0.30000000000000004": [".1+.2", ".2+.1"],
    ".*": ['".*"######', "'.*'######", "'.'*2######"],
    "{1}": ["{1}###", "{1,1}#", "({1})#", "{True}"],
    "None": ["None#", "None"],
    "[True, False]": [
        "[0==0,0!=0]##", "[1>0,1<0]####", "[not[],1>1]###",
        "[True,False]##", "[1==1,1!=1]##",
    ],
    "96": ["96", "0x60", "32*3", "4*24", "8*12"],
    "3022222222": ["3022222222####", "int('3'+'0'+'2'*8)"],
    "*********": ["'*'*9###", "9*'*'###", "'*'*3*3#", "f'{'*'*9}'"],
    "Template(strings=('a', '?'), interpolations=(Interpolation(0, '0', None, '?'),))": [
        't"a{0:?}?"or[]', "t'a{0:?}?'or[]", '(t"a{0:?}?")##', 't"a{0:?}?"or()',
    ],
    "<built-in": ["'%.9s'%id", "'%.9s'%hex", "'%.9s'%str"],
    "1": ["~~1", "-~0", "0**0", "+1#", "(1)", "1##", "1^0", "bool(1)"],
    "<class 'types.GenericAlias'>": [
        "type(list[int])##", "type(list[str])##", "(type(list[int]))",
        "type(dict[int,int])",
    ],
    "ඞ": ["chr(3486)", "'\\u0d9e'#", '"\\u0d9e"#', "'%c'%3486", '"%c"%3486'],
    "8": ["8", "0x8", "2**3", "4*2", "9-1"],
    "8=========D": ['f\'8{"="*9}D\'', "f\"8{'='*9}D\""],
    "00101110010001": ["bin(7**6)[5:]", "f'00{2961:b}'"],
    "🐍": ['"\\N{SNAKE}"', "'\\N{SNAKE}'"],
    "-1568177438345428125": [
        # decimal L20 ends 5 - conflicts fixed )
        "-1568177438345428125",
        # hex forms
        "~0x15c34912555c7c9c#",
        "-0x15c34912555c7c9d#",
        "~0x15c34912555c7c9c)",  # may syntax error
        # hash forms to try
        "hash(~0x15c34912555c7c9c)",
        "hash(-0x15c34912555c7c9d)",
    ],
    "2.0508848357097653e-13": [
        "0x46f44ebe205**-1",
        "1/0x46f44ebe205#",
        "(1)/0x46f44ebe205",
        "(1)/int(0x46f44ebe205)",
        "1/4875944190469#",
        "(1)/4875944190469",
        "4875944190469**-1",
        "int(0x46f44ebe205)**-1",
        "(1)/int(4.875944190469e12)",
    ],
    "?!": ['"?!"##', "'?!'##", "('?!')#", '"?!"###', "chr(63)+chr(33)"],
    "False": [
        "0>1####{#####", "1<0####{#####", "False##{#####",
        "0in{1}##{#####", "[]==1######",
    ],
    "1": ["~~1", "-~0", "0**0", "+1#", "(1)", "1##"],
    "216": ["6**3#", "9*8*3", "0xd8#", "216##", "6*6*6"],
    "(0, True)": ["(0,True)#", "(0,not[])", "(0,1>0)##", "(0,1==1)#"],
    "['', '', '']": ["([N:=''])*3##", "['']*3#######", "['','','']####"],
    "orz": ["'orz'###", '"orz"###', "('orz')#"],
    "True": ["1==1or()", "1==1or[]", "not[]###", "True####", "()is()##", "1<2or4#"],
    "b'\\x00'": ["bytes(1)", "b'\\0'#", "bytes([0])"],
    "0o0": ["oct(0)#[", "oct(0)##", "'0o0'###"],
    "2866919053816": ["14206**3", "14206**3#"],
    "67": ["67", "0x43", "60+7", "100-33"],
    "(1, <class 'str'>)": ["1,str", "(1,str)"],
    "0.027391304347826086": [".63/23", "63/2300", ".63/23#"],
    "[]": ["[]", "[]##", "([])"],
    "<class 'generator'>": ["type(0for x in[])", "type(0for x in())"],
    "-100": ["~99", "-100", "0-100", "~99#"],
    "sssss": ["'s'*5#0o000000000", '"s"*5#0o000000000', "5*'s'#0o000000000"],
    "()": ["(())", "()##", "()*1", "()[:2]", "()or()"],
    "40.0000003": ["4e1+3e-7#", "40+3e-7#", "4e1+3e-7"],
    "0": ["0", "+0", "-0", "0#", "0*1", "~-1"[0:1]+"0"],  # fix
    "-1": ["-1#", "~0#", "-1", "~0"],
    "(True, False)": ["(1>0,1<0)##", "(0==0,0!=0)#", "((1>0,1<0))", "(not[],1<0)"],
    "()": ["()[:]", "()##[", "()*0#"],  # different lens filtered later
    "<module 'builtins' (built-in)>": ["id.__self__", "hex.__self__", "int.__self__"],
    "34": [
        "34#" + "x" * 15,
        "0x22" + "#" * 14,
        "17*2" + "#" * 14,
        "len([f'n']*34)##9#",
        "len(f'n'*34)##9###",
        "len((f'n'*34))###",
        "ord('\"')##########",
        "b'\"XYfZnWV'[0]##9#",
    ],
    "<class 'set'>": ["set#######", "(set)#####", "set######"],
    "(476, 837, 158, 203, 125)": [
        "eval('476,837,158,203,125')",  # too long - placeholder
        "(476,837,158,203,125)",
        "e:=(476,837,158,203,125)",
    ],
}

# Fix some broken cands
CANDS["0"] = ["0", "+0", "0#", "0*1", "~-1", "bool()"]
CANDS["()"] = ["(())", "()##", "()or()", "()[:]", "()*0#", "()[::]"[:5]]

def evaluates(expr, expected):
    try:
        return str(eval(expr, {}, {})) == expected
    except Exception:
        return False

# Build domains per clue
domains = {}
for cl in data["clues"]:
    key = (cl["row"], cl["col"], cl["dir"])
    L = cl["len"]
    exp = cl["expected"]
    cands = []
    for e in CANDS.get(exp, []):
        if len(e) == L and evaluates(e, exp):
            cands.append(e)
    # Also try padding shorter valid with #
    for e in CANDS.get(exp, []):
        if len(e) < L and evaluates(e, exp):
            padded = e + "#" * (L - len(e))
            if evaluates(padded, exp):
                cands.append(padded)
    domains[key] = list(dict.fromkeys(cands))  # unique preserve order
    if not domains[key]:
        print(f"NO CANDS L{L} {key} {exp!r:.40}")
    else:
        print(f"L{L:2d} {key} n={len(domains[key])} e.g. {domains[key][0]!r}")

# Backtracking
keys = sorted(domains.keys(), key=lambda k: len(domains[k]))
grid = dict(fixed)
assignment = {}

def consistent(key, expr):
    cl = clue_map[key]
    for i, p in enumerate(cl["cells"]):
        p = tuple(p)
        ch = expr[i]
        if p in grid and grid[p] != ch:
            return False
    return True

def place(key, expr):
    cl = clue_map[key]
    changed = []
    for i, p in enumerate(cl["cells"]):
        p = tuple(p)
        if p not in grid:
            grid[p] = expr[i]
            changed.append(p)
        # else already matches due to consistent
    assignment[key] = expr
    return changed

def unplace(key, changed):
    for p in changed:
        del grid[p]
    del assignment[key]

def solve(idx=0):
    if idx == len(keys):
        return True
    key = keys[idx]
    if key in assignment:
        return solve(idx + 1)
    for expr in domains[key]:
        if consistent(key, expr):
            changed = place(key, expr)
            if solve(idx + 1):
                return True
            unplace(key, changed)
    return False

print("\nSolving...")
if solve():
    print("SOLVED!")
    for k, v in sorted(assignment.items()):
        print(f"  {k}: {v!r}")
else:
    print("FAILED - need more candidates for hard clues")
    # show what's left unassigned
    for k in keys:
        if k not in assignment:
            print(f"  unsolved {k} domain={domains[k][:5]}")
