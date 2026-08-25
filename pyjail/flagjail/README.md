# flagjail Writeup

## Challenge

`flagjail` was a Python jail from jailCTF 2026 by `@oh_word`.

The program asks for one line, checks every Unicode grapheme, translates flag
emoji into letters, reverses the result, and passes it to `eval()`:

```python
import unicodedata
from flags import FLAGS

code = input("Your flags please > ")

for grapheme in unicodedata.iter_graphemes(code):
    c = code[grapheme.start:grapheme.end]
    if c.isascii():
        if c not in '(0)+._':
            print("NO!")
            exit()
    elif c not in FLAGS:
        print("NO!")
        exit()

translation = {0x1f1e6 + i: b"a"[0] + i for i in range(26)}
code = code.translate(translation)[::-1]
print(code)
eval(code)
```

The flag was stored at a randomized path similar to:

```text
/flag-0123456789abcdef0123456789abcdef.txt
```

## Understanding the flag encoding

Country flag emoji are made from two Unicode “regional indicator” characters.
For example:

```text
🇵🇱 = PL
🇪🇭 = EH
```

The program translates those indicators into lowercase letters and then
reverses the whole line. Therefore:

```text
)(🇵🇱🇪🇭
```

becomes:

```text
)(pleh
```

and then:

```python
help()
```

The ASCII characters we can use directly are only:

```text
( 0 ) + . _
```

Every run of letters in the final Python expression must come from reversed
two-letter country codes. For example, the final word `dict` is reversed to
`tcid`, which can be split into the valid codes `TC` and `ID`.

Some useful names that survive these rules are:

```text
dict
eval
help
divmod
__dict__
center
splitlines
```

## The tempting dead end: `help()`

The first obvious idea was the classic Python jail trick:

1. Run `help()`.
2. Open documentation in `less` or `more`.
3. Use the pager's shell escape.

Unfortunately, the challenge connection is a normal network pipe, not a TTY.
Python's `pydoc` notices this and uses its plain pager, which just prints text.
Commands such as `!sh` or `:e /flag...` are then treated as help topics rather
than pager commands.

I also checked several related paths:

- Unicode grapheme confusion did not skip any forbidden characters.
- Importing modules through interactive help produced no useful side effects.
- Without a way to create strings, the accessible object graph stayed trapped
  among integers, tuples, dictionaries, and method objects.

The solution was not in `pydoc`. It was in Python's tokenizer.

## The important tokenizer trick

Python understands `0j` as the imaginary number zero:

```python
0j
```

It will also tokenize this:

```python
0jfor
```

as:

```text
0j    for
```

This matters because `for` alone has three letters and cannot be made from
two-letter flags. The combined letter run `jfor`, however, is valid:

```text
jfor reversed = rofj
rofj = RO + FJ
```

Both `RO` and `FJ` are real country codes, so `jfor` passes the filter.

As a result, a filtered expression such as:

```python
(0jfor(_)in(dict.__dict__))
```

is parsed like:

```python
(0j for _ in dict.__dict__)
```

We now have generator comprehensions.

## Why generators are so useful

The target of a `for` loop does not have to be a plain variable. It may also be
an attribute:

```python
(0j for help._ in something)
```

Each iteration performs an assignment similar to:

```python
help._ = item
```

The built-in `help` object has a writable `__dict__`, so attributes such as
`help._`, `help.__`, and `help.________` make convenient scratch storage.

Generators are lazy, meaning nothing happens until they are consumed. I force
one to run with a membership test:

```python
... in generator
```

`Ellipsis` does not equal any of the values we generate, so Python consumes the
whole generator while searching for it.

Another useful detail is:

```python
"popitem".splitlines()
```

which returns:

```python
["popitem"]
```

That gives us a one-element iterable without needing square brackets or a
comma.

The following is the basic storage gadget used by the solver:

```python
... in (
    (
        0 in (0j for help._ in _.splitlines())
    ) + 0j
    for _ in dict.__dict__
)
```

Spaces are removed in the real expression, and each `0j for` is written as
`0jfor` so that its letters remain encodable.

## Turning method names into the word `input`

Iterating over `dict.__dict__` gives strings such as:

```text
__new__
__repr__
__init__
popitem
values
update
setdefault
clear
__doc__
```

Dictionary namespaces preserve insertion order. The final key is `__doc__`,
whose final character is `_`. I first saved those two values:

```text
help._  = "__doc__"
help.__ = "_"
```

The next problem was selecting specific method names. `str.center()` provides
a strange but useful length test in this exact Python build:

```python
s.center(n) is s
```

This is true when the requested width is no larger than the string. If padding
is required, `center()` returns a new string. Testing widths `n` and `n + 1`
therefore identifies an exact length.

Combining that test with whether `_` appears in a name let the payload collect:

```text
help.___     = "popitem"       # public name of length 7
help.____    = "update"        # last public name of length 6
help._____   = "__init__"      # last underscore name of length 8
help.______  = "setdefault"    # public name of length 10
help._______ = "clear"         # last public name of length 5
```

I then iterated over their characters and used string membership as tiny set
operations:

```text
i = character in popitem and __init__, but not update
n = character in __init__, but not popitem or __doc__
p = character in popitem and update, but not __init__ or setdefault
u = character in update, but not popitem, __doc__, or clear
t = character in popitem, update, and __init__
```

Those characters were stored in more attributes:

```text
help.________     = "i"
help._________    = "n"
help.__________   = "p"
help.___________  = "u"
help.____________ = "t"
```

Concatenating them gives:

```python
"input"
```

## Getting unrestricted Python

We already have the permitted built-in `eval`. Evaluating the constructed name
returns the real `input` function:

```python
eval("input")
```

Call it to read a second line, then evaluate that line:

```python
eval(eval("input")())
```

In the actual payload, `"input"` is the concatenation of the five attributes:

```python
eval(
    eval(
        help.________
        + help._________
        + help.__________
        + help.___________
        + help.____________
    )()
)
```

The original filter only checks the first line. The second line is therefore
completely unrestricted. I sent:

```python
__import__('os').system('cat /flag*')
```

## Solver

The complete generator and network client are in:

```text
solve_flagjail.py
```

It constructs the 2,572-character decoded expression, reverses it, converts
every letter pair into the corresponding country flag, and sends a 5,410-byte
wire payload.

Local testing:

```bash
docker compose up -d --build
python3 solve_flagjail.py
```

The testing service uses port `5606` and returned:

```text
jail{flag_will_be_here_on_remote}
```

Remote:

```bash
python3 solve_flagjail.py challs.pyjail.club 25626
```

The exploit works over an ordinary non-TTY socket and completes in under a
second.

## Flag

```text
jail{nicaragua_will_no_longer_exist_after_june_according_to_helloperson}
```

## Final thoughts

The fun part of this jail was that the obvious dangerous function, `help`, was
mostly a distraction. Its useful property was simply that it is a writable
object already available by name.

The real breakthrough was noticing that the filter's “letters must arrive in
pairs” rule does not mean Python must tokenize those letters as one identifier.
The `j` belongs to the `0j` number, while the remaining `for` becomes a keyword.
That tiny tokenizer disagreement unlocks comprehensions, assignments, string
construction, and finally unrestricted input.
