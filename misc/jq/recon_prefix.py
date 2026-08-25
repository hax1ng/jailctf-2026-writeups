#!/usr/bin/env python3
"""Reconstruct with known prefix jail{filt and live F + soft/hard R."""
import json, time, sys
from collections import defaultdict, Counter
from ortools.sat.python import cp_model

n = 142
prefix = "jail{filt"
anc = {i: ord(c) for i, c in enumerate(prefix)}
anc[141] = 125  # }

Ft = {int(k): v for k, v in json.load(open("/tmp/state_backup/F_live_A.json")).items()}
raw = json.load(open("/tmp/state_backup/R_reext_live.json"))
D = json.load(open("/tmp/state_backup/real_multisets.json"))
C = {int(k): v for k, v in D["char"].items()}

# R: hard clear counts
Rhard = {}
Rsoft = {}  # value -> (lo, hi)
for v, r in raw.items():
    d = r["d"]
    v = int(v)
    if d < 0.028:
        Rhard[v] = 1
    elif 0.040 <= d <= 0.048:
        Rhard[v] = 2
    elif 0.065 <= d <= 0.075:
        Rsoft[v] = (2, 4)
    elif d > 0.3:
        Rsoft[v] = (2, 12)
    else:
        Rsoft[v] = (1, 5)
# a8 hard overrides
for v, c in [(91, 2), (144, 2), (128, 2)]:
    Rhard[v] = c
    Rsoft.pop(v, None)

Rset = set(map(int, raw))
mode = sys.argv[1] if len(sys.argv) > 1 else "soft"  # soft|hard|rset
tl = float(sys.argv[2]) if len(sys.argv) > 2 else 300.0
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
use_mm = "--mm" in sys.argv

if use_mm:
    XS = json.load(open("/tmp/state_backup/xsets.json"))
    xFset, xRset = set(XS["xF"]), set(XS["xR"])
    NS = json.load(open("/tmp/state_backup/nsets_partial.json"))
    nfP, nfA = set(NS["nF"]["present"]), set(NS["nF"]["absent"])
    nrP, nrA = set(NS["nR"]["present"]), set(NS["nR"]["absent"])

vals = sorted(C)
Rkeys = set(Rhard) | set(Rsoft) if mode != "rset" else Rset
if mode == "rset":
    Rkeys = Rset

m = cp_model.CpModel()
X = {}
byp, byc, byf, byr = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
bynf, bynr, byxf, byxr = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)

for p in range(n):
    for c in vals:
        if p in anc and c != anc[p]:
            continue
        f, r = c + p, c + 141 - p
        if f not in Ft or r not in Rset:
            continue
        if use_mm:
            if max(p, c) not in xFset or max(141 - p, c) not in xRset:
                continue
            if min(p, c) in nfA or min(141 - p, c) in nrA:
                continue
        x = m.NewBoolVar(f"x{p}_{c}")
        X[p, c] = x
        byp[p].append(x)
        byc[c].append(x)
        byf[f].append(x)
        byr[r].append(x)
        bynf[min(p, c)].append(x)
        bynr[min(141 - p, c)].append(x)
        byxf[max(p, c)].append(x)
        byxr[max(141 - p, c)].append(x)

for p in range(n):
    if not byp[p]:
        print("EMPTY", p, flush=True)
        sys.exit(1)
    m.Add(sum(byp[p]) == 1)
for c, c0 in C.items():
    m.Add(sum(byc[c]) == c0)
for v, cnt in Ft.items():
    m.Add(sum(byf[v]) == cnt)

if mode == "soft":
    for v, cnt in Rhard.items():
        m.Add(sum(byr[v]) == cnt)
    for v, (lo, hi) in Rsoft.items():
        s = sum(byr[v])
        m.Add(s >= lo)
        m.Add(s <= hi)
    m.Add(sum(sum(byr[v]) for v in Rset) == 142)
    wF = sum(v * c for v, c in Ft.items())
    m.Add(sum(v * sum(byr[v]) for v in Rset) == wF)
elif mode == "hard":
    # full R from round(d) + a8
    Rt = {}
    for v, r in raw.items():
        d = r["d"]
        v = int(v)
        if d > 0.3:
            continue
        Rt[v] = max(1, round(d / 0.0222))
    Rt[91] = 2
    Rt[144] = 2
    Rt[128] = 2
    Rt[156] = 3  # try 3 first
    # force sum 142
    while sum(Rt.values()) < 142:
        Rt[156] = Rt.get(156, 0) + 1
    for v, cnt in Rt.items():
        m.Add(sum(byr[v]) == cnt)
    for v in Rset:
        if v not in Rt:
            m.Add(sum(byr[v]) == 0)
else:  # rset only membership
    for v in Rset:
        m.Add(sum(byr[v]) >= 1)
    m.Add(sum(sum(byr[v]) for v in Rset) == 142)

if use_mm:
    for q in nfA:
        m.Add(sum(bynf[q]) == 0)
    for q in nfP:
        m.Add(sum(bynf[q]) >= 1)
    for q in nrA:
        m.Add(sum(bynr[q]) == 0)
    for q in nrP:
        m.Add(sum(bynr[q]) >= 1)
    for q in xFset:
        m.Add(sum(byxf[q]) >= 1)
    for q in xRset:
        m.Add(sum(byxr[q]) >= 1)

print(
    f"mode={mode} mm={use_mm} X={len(X)} anc={len(anc)} tl={tl} seed={seed}",
    flush=True,
)
s = cp_model.CpSolver()
s.parameters.max_time_in_seconds = tl
s.parameters.num_search_workers = 20
s.parameters.random_seed = seed
t0 = time.time()
st = s.Solve(m)
print(s.StatusName(st), "t", round(time.time() - t0, 2), flush=True)
if st in (cp_model.FEASIBLE, cp_model.OPTIMAL):
    flag = "".join(
        chr(next(c for c in vals if (p, c) in X and s.Value(X[p, c])))
        for p in range(n)
    )
    print("FLAG", flag)
    open("/tmp/FLAG.txt", "w").write(flag + "\n")
    open("flag.txt", "w").write(flag + "\n")
    cr = Counter(ord(flag[p]) + 141 - p for p in range(n))
    print("R156", cr.get(156), "R217", cr.get(217))
