# void 2

**Category:** Pyjail | **Difficulty:** 1337 pts (0 solves) | **Flag:** `jail{now_find_a_respy_compatible_version}`

## TL;DR

A one-line Python 3.14 jail bans `[](){}.@` and all whitespace, leaving literally nothing that can call a function — except a CPython 3.14 compiler bug: module-level annotations (`a:b`) emit a `SET_ADD` opcode that **never checks the type of its operand**. Shadow `__conditional_annotations__` with a crafted `bytes` object and you get arbitrary read/write into the process's memory, which you chain into a `PyRun_SimpleString` call and a flag read. Full CPython heap exploit, zero function calls in source, one connection to win.

## What We're Given

```
nc challs.pyjail.club 19541
```

And two files:

**`main.py`** — the entire challenge, literally one line:
```python
{*"[](){}.@"} & set(x:=input(">>> ")) or min(x)>" ">exec(x)
```

**`Dockerfile`** — pinned to a specific image:
```dockerfile
FROM python:3.14.6-slim-trixie@sha256:44dd04494ee8f3b538294360e7c4b3acb87c8268e4d0a4828a6500b1eff50061 AS app
FROM pwn.red/jail
COPY --from=app / /srv
COPY --chmod=755 main.py /srv/app/run
RUN mv /srv/app/flag.txt /srv/flag-$(cat /dev/urandom | tr -cd 'a-f0-9' | head -c 32).txt
ENV JAIL_MEM=27M JAIL_TIME=60 JAIL_CONNS_PER_IP=2
```

A few things jump out immediately:
- The flag is at a **random path** (`/flag-<32 hex chars>.txt`), so we can't just hard-code a filename — we need code execution or directory enumeration.
- The jail (`pwn.red/jail`) has seccomp enabled, as we'd find out the hard way later.
- Memory is capped at 27 MB, time at 60 seconds, and **only 2 connections per IP** (brutal).
- The image digest is pinned — this matters enormously for exploitation.

## Initial Recon

### Decoding the harness

Let's break down that one-liner:

```python
{*"[](){}.@"} & set(x:=input(">>> ")) or min(x)>" ">exec(x)
```

This is doing three things at once:

**Part 1:** `{*"[](){}.@"} & set(x:=input(">>> "))`

The walrus operator (`:=`) reads our input into `x` while simultaneously creating a set from the string `"[](){}.@"` and intersecting it with a set of our input's characters. If our input contains ANY of `[ ] ( ) { } . @`, the intersection is non-empty (truthy), the `or` short-circuits, and `exec` never runs.

**Part 2:** `min(x)>" ">exec(x)` — this is Python's chained comparison. It evaluates left to right: first checks `min(x) > " "` (space is `0x20`). Since `min()` returns the smallest character in the string, **every single character in our input must have ASCII value > 32** — that means no space, no tab, no newline, nothing. If that passes, Python evaluates `" " > exec(x)`, which runs `exec(x)` as a side effect (the `" " > None` comparison then raises a `TypeError`, but the code already ran).

**The full list of banned things:**
- Literal characters: `[ ] ( ) { } . @`
- Every byte `<= 0x20` (all whitespace and control characters)

### What's left after all those bans?

This kills almost everything:

- **No function calls** — `()` are banned
- **No subscript** — `[]` are banned
- **No attribute access** — `.` is banned
- **No decorators** — `@` is banned
- **No `import`** — needs a space: `import os` → `import` + space → dead
- **No `for`/`with`/`class`/`def`** — all need a space before their arguments
- **No `and`/`or`/`not`/`in`/`is`** — all need spaces to tokenize as keywords (they'd be parsed as identifiers otherwise)
- **No ternary** (`a if b else c`) — needs spaces

What survives: names, int/float/str/bytes/tuple literals, `= ; ,`, operators (`+ - * / // % ** << >> & | ^ ~ < > <= >= == !=`), augmented assignment, `%`-formatting (which invokes `__str__`/`__repr__`), and iteration via tuple-unpack (`a,b=it`, `*a,=it`).

That's it. We can assign, do arithmetic, build string/bytes literals using `\xNN` escapes (backslash is allowed), and unpack iterables. We cannot call a single function.

### Can we smuggle our way around this?

Before going to memory corruption, we exhaustively proved every shortcut is dead:

- **Unicode whitespace** (`U+00A0`, `U+3000`, etc.): Python 3.14 rejects them as "invalid non-printable character."
- **Fullwidth parentheses** (`（）`) or **fullwidth dot** (`．`): These NFKC-normalize to ASCII... but only for *identifiers*, not punctuation. Trying to use them as syntax tokens gives `SyntaxError`.
- We literally brute-forced every Unicode codepoint from `0x21` to `0x10FFFF` through the real tokenizer on Python 3.14.6 and found zero codepoints that tokenize as `()[]{}.@` or whitespace.

**Dead ends logged:**
- `_Printer.__repr__` (the `license` built-in) reads files, but only fixed paths like `LICENSE.txt` — not our flag.
- `9**9**9` causes the compiler to hang (constant folding is eager!), giving a DoS primitive but nothing useful.
- `assert"",MSG` prints `MSG` in a traceback — that's actually our only output primitive without calls.
- No reachable built-in has Python-level `__iter__`, `__getitem__`, or other dunders that could reach code.

**The conclusion after all of this:** Pure-Python RCE is provably impossible under this filter. No call is ever emittable. The escape has to be at the C level.

## The Vulnerability / Trick

### Python 3.14's `__conditional_annotations__` — the unguarded SET_ADD

Python 3.14 introduced deferred evaluation of annotations (PEP 649/749). When you write a module-level annotation like `a:b`, the compiler generates this bytecode:

```
BUILD_SET      0
STORE_NAME     __conditional_annotations__    # real empty set, installed by the compiler
LOAD_SMALL_INT 0
...
LOAD_NAME      __conditional_annotations__    # load it back
LOAD_SMALL_INT 0                             # the annotation's index
SET_ADD        1                             # add index to the set
```

The compiler creates a real empty set and stores it into the **plain module global** `__conditional_annotations__`. Then, for each annotation, it loads that name and calls `SET_ADD` (the opcode for `set.add()`) on it.

Here's the bug: **`SET_ADD` never calls `PySet_Check()`**. It just blindly casts the object it gets to `PySetObject*` and proceeds.

And here's the trick: `__conditional_annotations__` is a plain module-level name. You can overwrite it with a bare assignment:

```python
__conditional_annotations__=0;a:b
```

The compiled bytecode does `BUILD_SET; STORE_NAME cca; LOAD_SMALL_INT 0; STORE_NAME cca; LOAD_NAME cca(=0); LOAD_SMALL_INT 0; SET_ADD 1`. Our `0` overwrites the real set, then `SET_ADD` gets handed an integer and treats it as a `PySetObject*`. That's a type confusion — and it's a SIGSEGV. Confirmed:

```
$ echo '__conditional_annotations__=0;a:b' | docker run --rm -i python:3.14.6-slim-trixie python3 /main.py
exit code 139 (SIGSEGV)
```

### What's the memory layout?

When we pass a `bytes` object as our fake set, CPython's `set_add_entry` reads the following fields from the object's raw memory:

```
PySetObject layout:              bytes object layout:
  +0x00  ob_refcnt               ob_refcnt     (NOT controlled by us)
  +0x08  ob_type                 ob_type       (NOT controlled by us)
  +0x10  fill                    ob_size       (NOT controlled by us = buffer length)
  +0x18  used                    ob_shash      (NOT controlled by us = -1 or cached hash)
  +0x20  mask         <-- maps to ob_sval[0:8]   (our first 8 bytes!)
  +0x28  table        <-- maps to ob_sval[8:16]  (our next 8 bytes — this is a POINTER)
  +0x30  hash         <-- maps to ob_sval[16:24]
```

So by choosing our `bytes` content:
- `data[0:8]` controls `so->mask` (determines which hash table slot gets written)
- `data[8:16]` controls `so->table` — **this is the pointer that gets dereferenced**
- `data[16:24]` controls `so->hash`

The `SET_ADD` operation computes `entry = table + 16 * (hash & mask)` and then:
- **Reads** `entry->key` and `entry->hash`
- If the slot is empty (`key == NULL`): **writes** `&int0` (the Python integer `0` singleton) to `*table` and `0` to `*(table + 8)`
- If the slot is occupied with `hash == 0`: **compares** `entry->key` to our key by calling `entry->key->ob_type->tp_richcompare(entry->key, int0, op)` — that's an **arbitrary function call**

We have arbitrary read/write and a controlled function call trigger. Now we need addresses.

### ASLR defeat with operators only

Leaking addresses sounds impossible without function calls, but Python gives us a cheat code: `"%s"%__loader__` evaluates to a string like `<_frozen_importlib_external.SourceFileLoader object at 0x7f3c4e5d2f80>`. That hex address is `id(__loader__)` — a real heap pointer we can see in the repr.

We can parse it into an integer using only operators and tuple unpacking:

```python
# End-anchored unpack to grab the last 12 hex digits before the '>'
*_,dB,dA,d9,d8,d7,d6,d5,d4,d3,d2,d1,d0,_g="%s"%__loader__

# Compute each hex digit's value using chained comparisons
# (c>"0") is 1 if c>'0', else 0 — so summing 15 such comparisons gives the digit value 0-15
_g0=dB>"0";_g1=dB>"1";...;_g14=dB>"e";_hB=_g0+_g1+...+_g14

# Reconstruct the address
L=_hB*16**11+_hA*16**10+...+_h0
```

This is brilliant — `(c>"0")+(c>"1")+...+(c>"e")` gives the hex digit value of `c` using nothing but 15 comparison operators and addition. No calls, no subscripts, no imports.

We call this `L`. It's stable across reconnections (ASLR moves things, but the *relative distances* between objects in the pymalloc arena are fixed by allocation order, so `id(obj) - L` is a constant for any given payload shape).

### The two-phase exploit

**Phase 1: Leak libpython's base address**

We allocate a zeroed 256-byte buffer `q`. We know its address is `L - DQ` (measured once, a fixed constant for this payload). We build a fake set header pointing at `q`'s data:

```python
q = b"\x00"*256
# fake set: mask=0xffff (large, avoids load-factor resize), table -> q's data
fs_leak = b"\xff\xff\xff\xff\x00\x00\x00\x00" + ptr_to(L - DQ) + b"\x00"*80
__conditional_annotations__ = fs_leak
a:b   # triggers SET_ADD -> writes &int0 into q[0:8]
```

After this annotation fires, `q[0:8]` now contains the address of Python's `int(0)` singleton. We read it back with a tuple unpack (since `[]` subscript is banned):

```python
_b0,_b1,_b2,_b3,_b4,_b5,_b6,_b7,*_rq = q
int0 = _b0 + _b1*256 + _b2*65536 + ...
```

From `&int0`, we can compute `libpython_base` (it's always `&int0 - 0x517570` in this build) and then `PyRun_SimpleString` (which we need for RCE).

Why `PyRun_SimpleString` instead of `system`? Because `pwn.red/jail` uses seccomp to block `execve`. We found this the hard way — `system("cat /f*")` crashes silently inside the jail. But `PyRun_SimpleString` doesn't fork or exec anything; it just runs Python code directly in the current interpreter. And the flag reader we embed uses only `open/read/os.write`, all of which are allowed under seccomp.

**Phase 2: RCE via tp_richcompare hijack**

Now we build a second crafted buffer `Z` that encodes a complete fake Python type+object+command in 256 bytes:

```
Z layout (at known address Zdata = L - DZ):
  [0x00] fake-set header: mask=0xff, table=Zdata+0x30
  [0x30] entry slot: key=Zdata+0x60, hash=1  <- pre-filled, NOT empty -> compare path
  [0x60] fake object K: command bytes "exec(Q)\x00" + ob_type=Zdata+0x08
  [0x08] fake type FT: ob_refcnt=1 placeholder
  [0xC8] FT->tp_richcompare = &PyRun_SimpleString  <- 0xC8 is tp_richcompare's offset in PyTypeObject
```

When the second annotation fires (`c:d`, adding `int(1)` with `hash=1`), `set_add_entry` computes slot index `1 & 0xff = 1`, finds the slot at `table+16` already occupied with `hash=1`, and enters the compare path: it calls `K->ob_type->tp_richcompare(K, int1, op)`, which is `PyRun_SimpleString(K)`. The command stored in `K` is `"exec(Q)\x00"` (with `Q` being a global that holds our actual flag-reading Python code).

One cute detail: `Py_INCREF(K)` runs before the call (Python bumps the reference count), which increments the first byte of `K` by 1. So we pre-decrement that byte: `'e' - 1 = 'd'`, so `K` stores `"dxec(Q)\x00"` and becomes `"exec(Q)\x00"` at call time. The `\x28` and `\x29` are `(` and `)` encoded as hex escapes.

`Q` is a global we set earlier holding the actual flag reader:
```python
import os, glob
for f in glob.glob("/flag*"):
    os.write(1, open(f, "rb").read())
```

This enumerates all `/flag-*.txt` files and writes them to stdout — no `execve`, no `fork`, pure file I/O.

## Building the Exploit

The payload generator (`gen_payload.py`) / solve script (`solve.py`) builds everything from arithmetic. There are no calls in the final payload — everything is constructed via bytes formatting, operator math, and tuple unpacking.

### Building pointer bytes without function calls

We can't call `struct.pack`. Instead, we use bytes `%`-formatting:
```python
b"%c%c%c%c%c%c%c%c" % (addr&255, addr>>8&255, addr>>16&255, addr>>24&255,
                         addr>>32&255, addr>>40&255, addr>>48&255, addr>>56&255)
```

`b"%c"` is a bytes format string that produces a single byte from an integer. By using a tuple with 8 byte values, we get an 8-byte little-endian encoding of any 64-bit address — using only `%`, `&`, `>>`, and tuple syntax. The `ptr_build()` function in `gen_payload.py` does exactly this (but builds it as a series of assignments to avoid overly long expressions).

### The key constants

All three magic numbers are determined by the pinned Docker image and the exact allocation sequence of this payload:

```python
PYRUNOFF = 3881444   # PyRun_SimpleString = &int0 - PYRUNOFF
DQ       = 1216      # id(q) + 32 = L - DQ  (q is the 256B leak buffer)
DZ       = -912      # id(Z) + 32 = L - DZ  (Z is the 256B RCE buffer)
```

`PYRUNOFF` is a fixed offset in `libpython3.14.so` that only changes if you use a different build. `DQ` and `DZ` are allocation-order constants — they're the same every time because pymalloc allocates objects in the same order for a fixed payload sequence.

### The charset verification

Before sending, we verify the payload is clean:
```python
assert not any(c in b"[](){}.@" or c <= 0x20 for c in pay), "charset violation!"
```

The final payload is 4703 bytes with zero banned characters and zero whitespace.

### The crux bug that cost us hours

Here's the part that nearly broke us: the Dockerfile pins the image to `@sha256:44dd04...`, but when we pulled `python:3.14.6-slim-trixie` locally (the floating tag), Docker resolved it to a **different digest** (`cea0e6...`). Different build = different symbol offsets in `libpython3.14.so`.

Our locally measured `PYRUNOFF` was `3887107` (for the `cea0e6` image). The correct value for the pinned image is `3881444` — off by 5663 bytes. With the wrong offset, the exploit reliably crashed the remote with no output, while working perfectly on our local setup.

The fix was straightforward once we identified it: pull the exact pinned digest and measure offsets there:

```bash
docker pull python:3.14.6-slim-trixie@sha256:44dd04494ee8f3b538294360e7c4b3acb87c8268e4d0a4828a6500b1eff50061
```

After remeasuring on the correct image: instant win on the first remote attempt.

**The pymalloc deltas (`DQ`, `DZ`) are CPython-source-determined**, not build-dependent — they only change if the payload itself changes. The libpython symbol offsets (`PYRUNOFF`, `int0-libbase`, `libc-libpython`) are build-dependent and must match the exact digest.

## Running It

```
$ python solve.py challs.pyjail.club 19541
[*] target challs.pyjail.club:19541  (PYRUNOFF=3881444 DQ=1216 DZ=-912)
[+] FLAG: jail{now_find_a_respy_compatible_version}
```

One connection. Process SIGSEGVs at shutdown (the corrupted fake set gets freed), but the flag already printed — so harmless.

## Key Takeaways

**The core technique:** Python 3.14's annotation compilation (`a:b`) emits `SET_ADD` without a type check. This lets you type-confuse any shadowable object as a `PySetObject*`, giving you arbitrary read (by pointing `table` at a known address and reading what `set_add_entry` dereferences) and arbitrary write (the `&int0` insert) and a controlled function call (the compare path calls `ob_type->tp_richcompare`).

**On Python 3.14 specifically:** PEP 649 changed how module annotations work, and the `__conditional_annotations__` name is the implementation detail that makes this shadowable. This bug is tracked at gh-138349.

**ASLR without calls:** The `"%s"%obj` repr trick for leaking addresses is a general pattern worth remembering for any pyjail that bans calls but not string formatting. Combine with end-anchored tuple unpack + chained comparisons to parse the hex address.

**Seccomp awareness:** Always check whether the jail blocks `execve`. `pwn.red/jail` does. This killed our first RCE approach (`system("cat /f*")`) and forced us toward `PyRun_SimpleString` + pure file I/O. The workaround (`import os,glob; os.write(1,open(f,"rb").read())`) only uses `read`/`write` syscalls — no `execve`, no problem.

**Pin your Docker image:** This is the biggest practical lesson. The floating tag `python:3.14.6-slim-trixie` can resolve to a different digest than what the challenge Dockerfile pins. When you're measuring symbol offsets for a heap exploit, always pull and measure on the **exact** pinned digest. A 5-hour debugging session could be a 5-minute pull.

**The overall exploit shape** — leak an address from a repr, compute relative addresses from allocation-order constants, corrupt a fake object in a known-address buffer, hijack a type slot to call a function — is a pattern that'll show up again anywhere Python's C internals are partially exposed through a restricted interface. Keep it in your toolbox.
