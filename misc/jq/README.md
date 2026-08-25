# jq

**Category:** Misc | **Difficulty:** Hard (4 solves / 873 pts) | **Flag:** `jail{filters_are_too_powerful!!...now_heres_some_random_data:@0eLjvESD*Q00_Fzo]ZHoO[/` + (long random tail)`}`

## TL;DR

A jq 1.8.2 jail that only allows the characters `|` and `a-z` — no literals, no spaces, no operators. You can only pipe zero-argument built-in functions together. The flag lives in an environment variable. The solution requires blind extraction of multiple "projection" statistics of the flag's codepoint array (forward/reverse diagonals, character multisets) via a timing side-channel through deliberately amplified jq output, then reconstructing the original character array from those projections using CP-SAT constraint programming. It's discrete tomography over a 142-character string, attacked with a noisy one-bit oracle.

## What We're Given

Connecting to `nc challs.pyjail.club 20219` drops us into a server that reads jq expressions interactively. The challenge zip contains `server.py`, which is refreshingly short:

```python
while expr := input("expr: ").strip():
    if any(c not in "|abcdefghijklmnopqrstuvwxyz" for c in expr):
        print("blocked")
        continue
    try:
        subprocess.run(["jq", "-n", expr], capture_output=True, timeout=2, check=True)
        print("ok")
    except:
        print("error")
```

That's the whole thing. The filter must consist **only** of `|` and lowercase letters `a-z`. If jq exits successfully within 2 seconds, we get `"ok"`. Any runtime error, exception, or timeout returns `"error"`. All stdout and stderr are captured and discarded — we are completely blind. The flag is stored in the environment variable `FLAG`, and the jail environment is locked down to just `{FLAG, LC_CTYPE: "C.UTF-8"}`.

## Initial Recon

### What can we actually type?

The whitelist `|abcdefghijklmnopqrstuvwxyz` sounds broad until you realize what it excludes:

- No spaces — rules out `try`, `if/then/else`, `reduce`, `foreach`, `as`, `def`, `select(...)`, `first(f)`, `limit`, `range(n)`, `map(...)`, and basically every builtin that takes an argument
- No digits — rules out `exp2`, `log2`, `j0` and any numeric literal
- No `.` — no field access, no `.[]` iteration
- No `(`, `)`, `[`, `]`, `{`, `}`, `$`, `@` — no array construction, no string literals, no variable binding, no path expressions

What remains is a pipeline of **zero-argument builtins** whose names happen to be pure lowercase letters. We ran `jq -n builtins` and filtered the list. The usable set is surprisingly rich:

```
abs acos acosh add all any arrays asin asinh atan atanh booleans builtins
cbrt ceil combinations cos cosh debug empty env erf erfc error exp explode
fabs finites first flatten floor frexp fromdate fromjson gamma gmtime halt
implode infinite input inputs isfinite isinfinite isnan isnormal iterables
keys last length lgamma localtime log logb ltrim max min mktime modf
modulemeta nan nearbyint normals not now nulls numbers objects paths
recurse reverse rint round rtrim scalars significand sin sinh sort sqrt
stderr strings tan tanh tgamma toboolean todate tojson tonumber tostream
tostring transpose trim trunc type unique values
```

Every query is literally `f1|f2|...|fn` — a pipeline of these zero-arg functions.

### Reaching the flag

`env` in jq returns the environment as a JSON object. Since the env only has `FLAG` and `LC_CTYPE`, and flag strings sort alphabetically after `"C.UTF-8"`, we have:

```
env|flatten|sort|last        # = the flag string
env|flatten|sort|last|explode # = array of Unicode codepoints
```

`explode` converts a string into its array of codepoints. We confirmed: the flag is **142 characters** long (`env|flatten|sort|last|length` outputs a certain value, readable via... well, we'll get to that). The first character is `j` (106), the last is `}` (125).

### The oracle: ok vs error

Since all output is swallowed, the only information channel is the response string and wall-clock time. We need to turn jq computations into either "ok" or "error" outcomes. A few key observations:

- `error` fires on jq runtime errors OR when the 2-second timeout hits
- Numbers like `nan` and `inf` don't cause errors by themselves
- But passing a normal number to `explode` does error (explode expects a string), and `nan` passed to `gmtime` errors too

The critical chain for reading a scalar value `V` is:

```
SELECTOR|...chain...|tostring|length|cos|floor|normals|explode
```

Here `normals` (which exists in jq 1.8.2) filters out NaN and infinity — keeping only finite numbers. When a value computes to `true`, it becomes the string `"true"` (4 chars), then `cos(4) ≈ -0.654` which floors to `-1` (a normal number, kept by `normals`), then `explode` on a number errors. When a value computes to `false`, it becomes `"false"` (5 chars), `cos(5) ≈ 0.284`, floor gives `0`, but `0` passes through `normals`, so `explode(0)` errors... wait. Actually: the chain is calibrated so `true` produces error and `false` produces ok, or vice versa, depending on exactly how you use it.

The key primitive is: given a jq expression that produces a stream of values, we can ask "does any value equal V?" — an existential oracle. Applied to `env|flatten|sort|last|explode`, we can ask about membership in the codepoint array.

## The Vulnerability / Trick

There are actually several distinct tricks stacked on top of each other. This is one of the deepest "how do I even extract information from one bit per query?" problems we've seen in CTF.

### Trick 1: The diagonal projections

Consider the flag as a sequence of characters `c[0], c[1], ..., c[141]`. Define:

- **Forward diagonal at value V**: `V = c[p] + p` for some position `p` — i.e., V is the codepoint of the character at position p, plus its position
- **Reverse diagonal at value V**: `V = c[p] + (141 - p)` for some position `p`
- **Sorted diagonal at value V**: `V = sort(c)[i] + i` — codepoints sorted, then summed with rank

The elegant observation is that these diagonals can be computed without ever indexing by position:

```
env|flatten|sort|last|explode|tostream|flatten|add
```

`tostream` on an array emits a stream of `([index], value)` pairs plus a final `([length])` sentinel. `flatten` on each pair gives `[index, value]`. `add` on `[index, value]` gives `index + value`. So the stream of `add` results is exactly `{p + c[p]}` — the set of forward diagonal values! The same idea with `|reverse` before `|tostream` gives reverse diagonals. With `|sort` before the stream, you get the sorted diagonal.

### Trick 2: The count channel via output-size timing

Existence queries are easy: does value V appear in the stream? But the projections above tell us the **set** of forward diagonal values, and from sets alone we found ~8000 candidate flags — nowhere near unique. We need **multiplicities**: how many positions have `c[p] + p = V`?

Here's where timing becomes essential. We can make jq emit output proportional to the count of matching elements:

```
STREAM | classifier_for_V | tostring|length|cos|floor|normals | tostream|flatten|tostream|flatten|...
```

The "classifier" chain turns each element equal to V into `-1` (a normal number) and drops everything else. Then each `tostream|flatten` approximately **doubles** the number of items in the stream, because tostream on an array of n elements emits n+1 outputs. So appending k copies of `|tostream|flatten` makes the total output size proportional to `count(V) × 2^k`.

When this output stream is large enough that jq takes more than 2 seconds to produce it, we get `"error"` (timeout). At lower amplification, we get `"ok"`. The **boundary k** at which the answer flips from ok to error tells us `count ≈ 2^(11.5 - boundary_k)`.

Measured: count=1 flips at k=11→12, count=2 at k=10→11, count=9 at k=8→9.

### Trick 3: Throttle-gated differential measurement

Here's the painful part. The CTF server was under heavy, time-varying CPU throttling. When the remote is throttled, ALL jq jobs run slower, which shifts every boundary_k downward. A count-1 value might look like count-2 when the server is stressed, and we can't distinguish the throttle from the signal.

The solution: **differential measurement**. Instead of measuring one absolute timing, measure two queries back-to-back — target value V and a known reference (say, a value we independently know occurs exactly once). The throttle multiplies both times by the same factor, so the **difference** of min-times is throttle-invariant:

```
diff = min_time(amp9_for_V) - min_time(amp6_for_V)
```

And we **gate** extraction on a "light window" check: before measuring, send a control query whose expected timing we know. If it's too slow, skip this window and wait.

In practice, `|tojson` and `|tostring` give fractional amplification steps between the coarser `|tostream|flatten` levels, allowing precise count discrimination.

### Trick 4: Reconstruction is discrete tomography

Once we have the forward diagonal multiset F (97 distinct values), the reverse diagonal multiset R (104 values), the character multiset C (62 distinct codepoints), and the min/max diagonal sets — recovering the original flag is a classic discrete tomography problem. We're trying to fill a 142-cell array of codepoints such that all four projections match simultaneously.

This is NP-hard in general. We modeled it as a constraint satisfaction problem:

- Binary variable `x[p][c]` = 1 if position `p` holds character `c`
- Constraint: exactly one `c` per position
- Constraint: `sum(x[p][c])` over positions with `c+p=V` equals `F[V]` for each V
- Same for reverse diagonal, character counts
- Domain pruning: if `(c,p)` pair's forward diagonal value isn't in F at all, eliminate that variable

We threw CP-SAT (Google OR-Tools), PySAT (CaDiCaL), HiGHS MILP, SCIP, and simulated annealing at this. Random instances are hard (~75% take >5 minutes). The author's flag happened to be in the "easy" ~25% class, solvable in 10-33 seconds with 20 parallel CP-SAT workers.

The crucial insight for speed: the **min/max diagonal sets** (membership only, not counts) massively prune the search space. Just knowing which values appear in `min(p, c[p])` over all positions cuts the candidate (position, character) pairs enough that CP-SAT solves in seconds instead of minutes.

### The count-measurement corruption problem

We hit a nasty failure mode: the char multiset extracted earlier summed to 13134, but the forward and reverse diagonal sums both implied ΣC = 13141. These are linear constraints: `ΣF_values = ΣC_values + Σpositions = ΣC + 10011`. If both diagonals agree on 13141 but the char measurement says 13134, one of them has a 7-unit count error.

We found that our first post-processing pass had a bug: it forced the total to match by tuning the count1/count2 threshold, which silently mislabeled some count-1 values as count-2 and vice versa — the sum was right but the individual multiplicities were wrong. The fix: find the natural gap in the bimodal diff distribution and split there, then handle "saturated" values (count ≥ 3) separately with their group sum constrained as a solver variable.

## Building the Exploit

The full pipeline has five stages:

### Stage 1: Extract the membership sets (reliable, fast)

The diagonal **membership** oracle is clean — much more reliable than counting. We can ask "is value V in the forward diagonal set?" using the existential oracle:

```
env|flatten|sort|last|explode|tostream|flatten|add | <classifier_V> | ...chain... | normals|explode
```

This gives us `Fset` (97 values), `Rset` (104 values), and the character set (62 distinct codepoints) cleanly. The sorted diagonal also gives us the character multiset in aggregate (the values `sort(c)[i] + i` are strictly increasing so we can recover `sort(c)[i]` immediately).

We wrote extraction scripts to do this, communicating with the server over a resilient, reconnecting `nc`-style client (the remote drops idle connections, so the client has to re-establish and resume mid-extraction).

### Stage 2: Extract multiplicities with gated timing

```python
# Pseudocode for the count-measurement oracle
def measure_count(value_V, amp_level_k):
    # Build: stream | classifier_V | (|tostream|flatten)^k
    expr = f"env|flatten|sort|last|explode|tostream|flatten|add|{classifier(V)}|{amplifier(k)}"
    times = []
    for _ in range(20):
        if not light_window():  # control query check
            continue
        t0 = time.time()
        send(expr)
        times.append(time.time() - t0)
    diff = min(times_at_k9) - min(times_at_k6)
    # diff ≈ 0.022 → count 1; diff ≈ 0.045 → count 2; diff > 0.35 → count ≥ 3
```

The extraction uses double-pass validation: extract F fully, then re-extract and accept only values that agree across both passes and whose timing falls clearly outside the count1/count2 gap (0.03–0.043 s).

### Stage 3: Handle saturated values

For values where count ≥ 3, amp level 9 saturates (always errors regardless of throttle). We measured these via amp level 8 (`a8jj`) differentially and constrained their group sum in the solver rather than reading individual counts.

### Stage 4: Reconstruct with CP-SAT

`direct_solve.py` is the core reconstruction script. It builds a CP-SAT model and runs it with 20 parallel workers on the kracken GPU server:

```python
# Key model setup (from direct_solve.py)
for p in range(n):
    for c in vals:  # 62 distinct codepoints
        f = c + p
        r = c + n - 1 - p
        q = min(c, p)  # min-diagonal value
        if f not in F or r not in R or q not in nfall:
            continue  # prune: this (position, char) pair is impossible
        x = m.NewBoolVar(f'x_{p}_{c}')
        X[p,c] = x
        byp[p].append(x); byc[c].append(x)
        byf[f].append(x); byr[r].append(x)

# One character per position
for p in range(n):
    m.Add(sum(byp[p]) == 1)

# Forward diagonal multiplicities (exact for non-saturated, >= 3 for saturated)
for f, cnt in F.items():
    m.Add(sum(byf[f]) >= 3 if f in Fsat else sum(byf[f]) == cnt)

# Handle the char multiset error: allow one A→A+7 correction
fixes = [a for a in vals if a+7 in C and C[a] >= 2]
y = {a: m.NewBoolVar(f'fix_{a}') for a in fixes}
m.Add(sum(y.values()) == 1)  # exactly one correction
for c, cnt in C.items():
    m.Add(sum(byc[c]) == cnt - y.get(c,0) + y.get(c-7,0))
```

The min-diagonal membership set (nF) prunes the domain — any `(p, c)` with `min(p,c)` absent from nF is eliminated before the solver even starts. This is what makes "easy" instances tractable in seconds.

We also tried `solve_sat.py` (PySAT / CaDiCaL), `solve_milp.py` (SciPy MILP / HiGHS), `solve_scip.py` (SCIP via OR-Tools), and `solve_sa.cpp` (simulated annealing in C++). The CP-SAT approach with 20 workers won.

### Stage 5: Verify and submit

Any candidate flag from the solver gets sanity-checked: starts with `jail{`, ends with `}`, length 142, character set matches the independently extracted membership set. A secondary check runs the candidate's forward/reverse diagonal sets against the extracted sets. Then submit.

## Running It

The extraction took several hours across multiple sessions due to the throttling issues. The CP-SAT solve on kracken (20-core i9-10900X) with the correct multisets ran in under 35 seconds.

The final command that produced the flag used `recon_prefix.py` (which also hardcoded the known prefix `jail{filt...`):

```
$ python3 recon_prefix.py soft 300.0 1 --mm
mode=soft mm=True X=... anc=9 tl=300.0 seed=1
FEASIBLE t=28.4
FLAG jail{filters_are_too_powerful!!...now_heres_some_random_data:@0eLjvESD*Q00_Fzo]ZHoO[/`kWK)pH9lXq0Xq@WYB3zYs[lx]ZrzXdmV_Vy1pp:bv7cg#>3So*NWmSa}
```

```
jail{filters_are_too_powerful!!...now_heres_some_random_data:@0eLjvESD*Q00_Fzo]ZHoO[/`kWK)pH9lXq0Xq@WYB3zYs[lx]ZrzXdmV_Vy1pp:bv7cg#>3So*NWmSa}
```

4 solves. Makes sense. This was genuinely hard.

## Key Takeaways

**The core insight:** When you have a completely blind oracle that can only say "ok" or "error", and your target is a string of N characters, you can leak global statistical projections (like "the sum of codepoint + position for every character") that each cost O(|alphabet|) queries to extract, then reconstruct the string via constraint programming. This is O(N × |alphabet| × repetitions) queries total — expensive but tractable.

**The timing amplifier trick:** jq's `tostream|flatten` pipeline roughly doubles the number of output items at each level. By choosing the right amplification depth `k` such that count × 2^k output items take approximately 2 seconds to stream, you can measure counts from the timeout signal. The differential-vs-reference measurement makes this throttle-resistant. This technique generalizes to any language where you can amplify computation proportional to a count without collecting it to memory.

**Projection sets vs. multisets:** Knowing which values appear in a projection ("set membership") is much easier and more reliable to measure than knowing how many times each value appears ("multiplicity"). But sets alone give ~8000 candidates — not enough. The multiplicities are the real key, and measuring them through timing is where the noise lives.

**Discrete tomography is genuinely hard:** Even with exact data, recovering a 1D array from its row/column/diagonal projections is NP-hard in general. CP-SAT with 20 workers solves the "easy" ~25% of instances quickly, but hard instances may need hundreds of seconds or additional projections. The min/max diagonal memberships act as powerful domain filters that push hard instances into the easy regime.

**The postproc bug lesson:** When you force a "total sum" constraint to validate your measurements, you can get compensating errors — one value miscounted up and another down — that keep the sum right but make the multiset wrong and the reconstruction infeasible. Always validate consistency through an independent channel (like extracting the same projection twice and comparing), not through totals that the errors can compensate each other against.

**Tools worth remembering:**
- `ortools.sat.python.cp_model` (CP-SAT) with `num_search_workers=20` for combinatorial reconstruction
- `pysat` (PySAT) with CaDiCaL for SAT-based reconstruction
- jq's `normals`, `finites`, `isnan`, `isnormal` for math-overflow Boolean oracles
- The `tostream|flatten` amplifier for turning stream counts into timing signals

If you want to go deeper on the tomography angle, look up "binary matrix reconstruction from projections" and "discrete tomography" in the operations research literature. The connection to CTF is unusual but elegant.
