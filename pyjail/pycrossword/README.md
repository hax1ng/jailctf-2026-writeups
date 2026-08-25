# pycrosswordpyjail Writeup

**Author:** @lydxn  
**Category:** pyjail / misc  
**Final score:** 633 points  
**Flag:** `jail{woah_ur_a_python_whiz!!!_share_this_crossword_if_you_enjoyed_it_:D}`

## What is this challenge?

This challenge is a normal crossword puzzle with a very abnormal dictionary.

Instead of filling each clue with an English word, every answer must be a
Python expression. The website evaluates that expression and turns the result
into text:

```python
str(eval(expression, {}, {}))
```

For example, if a clue expects `100000.0`, we can enter:

```python
.1e6
```

Python evaluates that to the floating-point number `100000.0`, and `str()`
produces the expected answer.

The catch is that this is still a crossword:

* Each expression must be exactly as long as its row or column.
* Intersecting expressions must use the same character in their shared square.
* Only printable ASCII from `!` through `~` is accepted.
* Spaces are not allowed.
* Some squares are fixed in advance.
* The interpreter is a WASM build of **Python 3.14.4**.

That last point matters. Python 3.14 has syntax such as t-strings that an older
local Python will reject.

The puzzle contains 63 expressions. Solving one expression is usually easy;
finding 63 expressions whose individual characters all agree is the real
challenge.

---

## Turning the website into something scriptable

Doing this entirely by clicking around the website would be painful, so I
first extracted the puzzle data from its JavaScript bundle:

* The 25 by 20 board layout
* All expected outputs
* The pre-filled squares
* The small bars that stop an answer in the middle of a row or column

I then recreated the board walker in Python. A clue begins beside its numbered
black square and continues until it hits the edge, another black square, or a
bar.

The important bookkeeping function was essentially:

```python
def evaluates(expr, expected):
    try:
        return str(eval(expr, {}, {})) == expected
    except Exception:
        return False
```

I also kept one dictionary from clue coordinates to proposed expressions. When
placing an expression, the script checked:

1. Is it the correct length?
2. Does Python produce the expected text?
3. Does every crossing agree with the existing grid?

This turned the crossword into a small constraint-satisfaction problem. Every
new expression filled some squares and gave useful patterns for several other
clues.

One practical warning: use Python 3.14 for the final verification:

```bash
python3.14 working.py
```

Some answers deliberately produce `SyntaxWarning`s. Warnings are fine; the
expressions still evaluate correctly.

---

## The basic golfing tricks

The challenge constantly asks us to make Python do something using fewer
characters than usual. These were the most useful tricks.

### Comments are free padding

An answer must fill its whole entry, but Python ignores everything following
`#`.

```python
None#
```

still evaluates to `None`. Likewise:

```python
set#_'+t")
```

evaluates to the `set` class. The strange-looking tail only exists to satisfy
crossing letters.

### Numbers have many spellings

```python
00
0b1
.1e6
~99
```

evaluate to `0`, `1`, `100000.0`, and `-100`.

### Booleans do not need `True` or `False`

Comparisons are usually shorter:

```python
1>0
1<0
```

Python's chained comparisons also short-circuit. This answer:

```python
0>00<_
```

returns `False`. Because `0 > 00` is already false, Python never tries to look
up the undefined name `_`.

### Strings can be multiplied and joined implicitly

```python
[*'ee']
```

unpacks the string into `['e', 'e']`.

Two adjacent string literals are joined by the parser:

```python
""'?!'
```

is simply the string `?!`.

### Weird syntax is useful syntax

The expression:

```python
type[9].__class__
```

creates a generic alias and obtains its class, producing:

```text
<class 'types.GenericAlias'>
```

Likewise:

```python
id.__self__
```

uses the fact that `id` is a built-in function bound to the `builtins` module.

---

## The hardest connected section

Most of the grid fell to small Python tricks, but the lower-right section
became a knot of mutually dependent clues. A wrong choice in one clue made
three others look impossible.

### The generator class

The target was:

```text
<class 'generator'>
```

A normal spelling such as `type(x for x in ())` uses forbidden spaces and is
too long. Python's tokenizer lets us remove them:

```python
type(()for()in())
```

The part `()for()in()` is a generator expression. Wrapping it in `type()`
returns the generator class.

### The forced `round`

The crossing pattern for a `True` clue became:

```text
???ro??d
```

The useful eight-character expression is:

```python
0!=round
```

An integer is not the same object as the built-in function `round`, so the
comparison is true.

This forced the letter `u` into the start of another clue that needed to
produce `40.0000003`. At first that looked impossible because there is no
built-in variable named `u`.

The trick is that `u` can prefix an old-style Unicode string literal:

```python
u'%f3'%40
```

`%f` formats `40` as `40.000000`, and the `3` after `%f` is ordinary literal
text. The result is exactly:

```text
40.0000003
```

### Producing five `s` characters

The final expression was:

```python
's0'[-0o0]*[5][0]
```

Broken down:

* `-0o0` is negative octal zero, which is still `0`.
* `'s0'[0]` selects `s`.
* `[5][0]` selects the number `5`.
* Therefore the expression becomes `'s' * 5`.

Result:

```text
sssss
```

The overcomplicated spelling is entirely caused by the crossing characters.

### The byte-indexing clue

This clue needed the decimal number `34`:

```python
b'{".f"n"3'[0xf-9]
```

`0xf - 9` is `6`. Index six of the bytes literal is the byte for `"`, whose
ASCII value is `34`.

This is a good example of the puzzle's main theme: the visible junk is not
random. Every quote, digit, and operator is positioned to satisfy another
expression.

---

## The giant negative hash

The nastiest standalone target was:

```text
-1568177438345428125
```

The clue had only 20 squares and its crossings strongly suggested a call to
`hash`.

Hashing a normal string or bytes object is unsuitable because Python
randomizes those hashes between processes. However, hashes of tuples of
integers are stable. Unpacking a bytes literal into a tuple converts every
byte into an integer:

```python
(*b"+S!q5O*",)
```

That gives a tuple equivalent to:

```python
(43, 83, 33, 113, 53, 79, 42)
```

Searching printable byte strings for the required tuple hash produced:

```python
hash((*b"+S!q5O*",))
```

It is exactly 20 characters long and evaluates to the required negative
integer on the challenge's 64-bit Python build.

This clue was the main reason a scripted solver was worthwhile. Once its 20
characters were known, it constrained a large part of the upper grid.

---

## A few other favorite answers

### A large number disguised as a tuple

```python
eval(f'{5**21:,}')
```

`5**21` is:

```text
476837158203125
```

Formatting it with commas produces:

```text
476,837,158,203,125
```

Evaluating that text makes Python interpret it as a five-element tuple:

```text
(476, 837, 158, 203, 125)
```

### A tiny floating-point number

```python
(1)/int(69**6.9)
```

The oddly chosen power rounds to just the right integer denominator, giving:

```text
2.0508848357097653e-13
```

### Square root of five without importing `math`

```python
abs(1j+2)
```

The magnitude of the complex number `2 + 1j` is `sqrt(5)`, so this produces:

```text
2.23606797749979
```

### Making NaN

```python
0.*1e999
```

`1e999` becomes infinity, and zero times infinity becomes NaN.

### Python 3.14 t-strings

```python
t'a{0:?}?'t''#
```

This creates the exact `Template(...)` object requested by the clue. The empty
t-string is concatenated with the first one, and the final `#` is padding.

---

## Complete answer list

The labels below are the clue numbers shown by the crossword.

| Clue | Expression | Result |
|---|---|---|
| 1D | `...` | `Ellipsis` |
| 2D | `2**91j` | `(0.9702487112814769+0.24211038444608945j)` |
| 3D | `.1e6` | `100000.0` |
| 4D | `hex` | `<built-in function hex>` |
| 5D | `b'{".f"n"3'[0xf-9]` | `34` |
| 6D | `set#_'+t")` | `<class 'set'>` |
| 7D | `2.` | `2.0` |
| 8D | `0,#d8')` | `(0,)` |
| 9D | `eval(f'{5**21:,}')` | `(476, 837, 158, 203, 125)` |
| 10A | `3.2.hex()` | `0x1.999999999999ap+1` |
| 11A | `abs(1j+2)` | `2.23606797749979` |
| 11D | `[]*9` | `[]` |
| 12A | `0.*1e999` | `nan` |
| 13A | `[*'ee']` | `['e', 'e']` |
| 13D | `2*[{()}]` | `[{()}, {()}]` |
| 14A | `.1+.2` | `0.30000000000000004` |
| 15A | `".*ex"[:2]` | `.*` |
| 16A | `{t:=1}` | `{1}` |
| 17A | `None#` | `None` |
| 18D | `0b0or[1>0,1<0]` | `[True, False]` |
| 19A | `96` | `96` |
| 19D | `b'0""""'.hex()` | `3022222222` |
| 20A | `3*"***"#` | `*********` |
| 20D | `t'a{0:?}?'t''#` | `Template(strings=('a', '?'), interpolations=(Interpolation(0, '0', None, '?'),))` |
| 21A | `'%.9s'%id` | `<built-in` |
| 22A | `0b1` | `1` |
| 23A | `type[9].__class__` | `<class 'types.GenericAlias'>` |
| 23D | `chr(3486)` | `ඞ` |
| 24A | `8` | `8` |
| 25A | `b'jc'[0]` | `106` |
| 26A | `f'8{"="*9}D'` | `8=========D` |
| 26D | `bin(7**6)[5:]` | `00101110010001` |
| 27A | `00` | `0` |
| 28A | `hash((*b"+S!q5O*",))` | `-1568177438345428125` |
| 28D | `"\N{SNAKE}"` | `🐍` |
| 29A | `(1)/int(69**6.9)` | `2.0508848357097653e-13` |
| 29D | `""'?!'` | `?!` |
| 30A | `r"\(0"%{}in""` | `False` |
| 31D | `'1'` | `1` |
| 32D | `'216'` | `216` |
| 33D | `+0,3in[3]` | `(0, True)` |
| 34A | `["N3:"*0]*(3)` | `['', '', '']` |
| 35A | `'o'+'rz'` | `orz` |
| 36D | `bytes(1)` | `b'\x00'` |
| 37D | `oct(0)#[` | `0o0` |
| 38A | `14206**3` | `2866919053816` |
| 38D | `0!=round` | `True` |
| 39D | `67` | `67` |
| 40A | `1,str` | `(1, <class 'str'>)` |
| 41A | `.63/23` | `0.027391304347826086` |
| 42A | `+1` | `1` |
| 42D | `0>00<_` | `False` |
| 43D | `[]` | `[]` |
| 44A | `type(()for()in())` | `<class 'generator'>` |
| 44D | `~99` | `-100` |
| 45A | `'s0'[-0o0]*[5][0]` | `sssss` |
| 46A | `(())` | `()` |
| 47A | `u'%f3'%40` | `40.0000003` |
| 48D | `0` | `0` |
| 49A | `-1#` | `-1` |
| 50A | `not[],(1<0)` | `(True, False)` |
| 51A | `()[:]` | `()` |
| 52A | `id.__self__` | `<module 'builtins' (built-in)>` |

---

## Creating the share token

Solving the visible board is not quite the end. The flag server asks for the
token from the website's Share link.

The browser constructs that token as follows:

1. Visit every non-fixed white square in row-major order.
2. Convert its character to `ord(character) - 32`.
3. Compress the resulting bytes with raw DEFLATE.
4. Encode the compressed bytes with URL-safe Base64.
5. Remove trailing `=` padding.

Equivalent Python:

```python
import base64
import zlib

raw = bytes(ord(grid[cell]) - 32 for cell in nonfixed_white_cells)
token = base64.urlsafe_b64encode(
    zlib.compress(raw, level=9, wbits=-15)
).rstrip(b"=")
```

For this completed grid, the token is:

```text
FZDdaoNAEEbJBJnd0WxnNTFZyQ-F9qrQXvRyu0hMVmIIsVVb0op9_8eovT_wne8kKlYnfxNyX7RCn8NYMivS3hhjCb1Hp3Sooi9Q5G9gs9j1XbbRw3N99dO9SRMCIoIpBsq0GFTHCxe6-3731jiV54fLvm3zfCUKPB_QsutLXPWwATLDA5bMp317EoIKCF8nH4sXgkhiDdD0QsuqE6khSpWRfQNvgiEYqivAwkKSAbEjkYw0htj8IGno5ztc6nnMKVFCW3xdDbuiJkYdtV0Ts3pOd5P0-0A8UWlyFyehjk73EnHZdeltg1Wm_dO_uxCyrBshq6uQcmuj9e3xF7FltDMeV-3CjU8GFoPBEZWLTwzKBIM5o5NgpjM9zdy17qwTes1SyMxVxzFG6y9lnv8B
```

The remote service also uses a redpwn proof of work. After solving that, I sent
the token:

```bash
nc challs.pyjail.club 26123
```

The server rechecked every clue and returned:

```text
nice, here's the flag: jail{woah_ur_a_python_whiz!!!_share_this_crossword_if_you_enjoyed_it_:D}
```

---

## Final thoughts

This challenge was less about knowing obscure Python facts and more about
learning to look at Python source code as a collection of movable characters.

A quote can be data in one direction and syntax in the other. A comment can
hide nonsense that another clue needs. A `u` that looks like an undefined
variable can actually be a string prefix. Even an ugly expression such as:

```python
's0'[-0o0]*[5][0]
```

is perfectly logical once every crossing is taken into account.

The best approach was:

1. Recreate the board locally.
2. Verify every candidate with the exact Python version.
3. Treat crossings as constraints instead of committing too early.
4. Use comments, alternate literals, formatting, and short-circuiting as
   character-placement tools.
5. Recheck the entire final grid before submitting.

It was a long solve, but watching all 63 clues finally turn green was extremely
satisfying.
