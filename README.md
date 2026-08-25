# jailCTF 2026 — Writeups

Writeups and solve scripts for **jailCTF 2026** (hosted on `ctf.pyjail.club`).

Each challenge folder contains a full writeup (`README.md`) plus the exploit / solve
scripts used to capture the flag. The writeups are written to be beginner-friendly —
they explain not just *what* was done, but *why* each step works.

- **Event:** jailCTF 2026
- **When:** 24–27 July 2026
- **Flag format:** `jail{...}` (charset ASCII `!`–`z`, plus the full-block char `█`)
- **Theme:** escape-the-sandbox — pyjails, restricted interpreters, pickle jails, and other jail escapes
- **Solved:** 11 challenges across 3 categories

---

## Challenges

### 🐍 Pyjail
| Challenge | Flag | Writeup |
|---|---|---|
| flagjail | `jail{nicaragua_will_no_longer_exist_after_june_according_to_helloperson}` | [writeup](pyjail/flagjail/) |
| hashjail | `jail{c67ec43fbb97b1ab7340ac6338551fa5}` | [writeup](pyjail/hashjail/) |
| void2 | `jail{now_find_a_respy_compatible_version}` | [writeup](pyjail/void2/) |
| blindness v2 | `jail{more_leak_24a3cea7b657c8b7}` | [writeup](pyjail/blindness-v2/) |
| pycrossword | `jail{woah_ur_a_python_whiz!!!_share_this_crossword_if_you_enjoyed_it_:D}` | [writeup](pyjail/pycrossword/) |

*flagjail — every ASCII char is banned except `(0)+._`, but flag-emoji graphemes are translated to letters and the result is reversed before `eval()`; we smuggle a payload in as country-flag emoji. hashjail — your input is SHA-256'd word-by-word and the digests are concatenated into the bytecode that gets `eval`'d, so we GPU-mine words whose hashes assemble a working exploit. void2 — a Python 3.14 jail bans `[](){}.@` and all whitespace, leaving no way to call a function; we abuse a CPython 3.14 annotations compiler bug (`SET_ADD` with no type check) into an arbitrary read/write and a full heap exploit. blindness v2 — only lowercase letters, `()._` and whitespace survive and stdout is closed, so we reach `os.system` via `__subclasses__()` and exfil the flag to the parent process's still-live stderr fd. pycrossword — a crossword whose every answer must be a length-exact Python expression that `eval`s to the clue; we model it as a CSP and solve the intersecting-expression grid.*

### 💥 Pwn
| Challenge | Flag | Writeup |
|---|---|---|
| glass | `jail{they_call_me_glass_interpreter_'cause_im_prone_to_breaking_d8a928b2043db77}` | [writeup](pwn/glass/) |
| my first unpickler | `jail{newobj_ex_sure_provides_a_whole_new_RANGE_of_features_into_pickle!!!}` | [writeup](pwn/my-first-unpickler/) |

*glass — the esoteric-language **Glass** interpreter keeps a global pointer to a deleted object (use-after-free); we groom the heap to turn the dangling pointer into code execution. my first unpickler — the "safe" `RestrictedUnpickler` from the Python docs still allows `range`/`complex`/`set`/`frozenset`/`slice`; we chain `REDUCE`/`NEWOBJ_EX` primitives from those into an escape.*

### 🧩 Misc
| Challenge | Flag | Writeup |
|---|---|---|
| jq | `` `jail{filters_are_too_powerful!!...now_heres_some_random_data:@0eLjvESD*Q00_Fzo]ZHoO[/`kWK)pH9lXq0Xq@WYB3zYs[lx]ZrzXdmV_Vy1pp:bv7cg#>3So*NWmSa}` `` | [writeup](misc/jq/) |
| 🔥 (fire) | `jail{mojo_is_better_than_python_frfr_:fire:}` | [writeup](misc/fire/) |
| one pickle | `jail{THE_ONE_PICKLE_IS_REEEAAAAAAAL_05c40c282b8eec1}` | [writeup](misc/one-pickle/) |
| rust asylum | `jail{you_escaped_the_rust_asylum_███████████████████}` | [writeup](misc/rust-asylum/) |

*jq — a jq 1.8.2 jail allowing only `\|` and `a-z` (zero-argument builtins piped together); we leak statistical projections of the flag's codepoint array through a wall-clock timing side-channel, then reconstruct the 142-char flag as a discrete-tomography CP-SAT problem. 🔥 (fire) — a Mojo sandbox with a `(`-count and `{`-ban filter; we escape the character restriction to run a shell. one pickle — three pickle security scanners disagree with CPython's real C loader on nested `FRAME` instructions, so we show the scanners a harmless pickle while the loader executes NumPy-only primitives that build fake arrays, forge `eval`, and run `os.system`. rust asylum — write Rust with almost every char banned (no `()`, `{}`, `!`, uppercase, `unsafe`); we drop shellcode in `.text` and point `.init_array` at it so the dynamic linker runs it before `main`.*

---

## Repository Layout

```
<category>/<challenge>/
├── README.md          # the writeup
├── main.py / *.mojo   # the challenge handout source, where applicable
└── solve.* / exp.*    # exploit / solve script(s)
```

Large challenge artifacts (interpreter binaries, the bundled CPython build, the
Rust challenge binary, multi-MB captured I/O dumps, `.zip`/`.tar` handouts, the
organizers' full challenge-set source tree) are intentionally **not** committed —
the writeups explain where they come from and how to reproduce the solve.

## Disclaimer

These writeups are for educational purposes. All techniques target intentionally
vulnerable challenges built for the CTF. The CTF has concluded; nothing here is
intended for use against systems you do not own or have permission to test.
