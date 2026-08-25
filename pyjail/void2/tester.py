#!/usr/local/bin/python3
# Faithful reproduction of void2 harness, but driven by a payload file so we can
# test many candidates. Mirrors main.py: single module top-level exec(x) with the
# same filter, same namespace (module globals of THIS module + name x).
import sys, site, os, json

def filter_ok(x):
    banned = set("[](){}.@")
    if banned & set(x):
        return (False, "REJECT_BANNED_CHAR")
    if len(x) == 0:
        return (False, "REJECT_EMPTY")
    if not (min(x) > " "):
        return (False, "REJECT_WHITESPACE")
    return (True, "")

def run_one(x):
    ok, why = filter_ok(x)
    if not ok:
        return {"filter": why}
    # Reproduce main.py module-top-level exec as closely as possible:
    # exec(x) with NO globals arg means it uses the caller's globals.
    # In main.py that's the __main__ module dict (builtins present, name x present).
    # We emulate by exec-ing in a copy of a module-like dict.
    import types
    m = types.ModuleType("__main__")
    m.__dict__['x'] = x
    # ensure builtins accessible as bare names (default: __builtins__ present)
    try:
        exec(x, m.__dict__)
        return {"result": "OK_NO_EXC"}
    except BaseException as e:
        import traceback
        tb = traceback.format_exc()
        return {"result": "EXC", "type": type(e).__name__, "repr": repr(e),
                "tb_tail": tb.strip().splitlines()[-3:]}

if __name__ == "__main__":
    payloads = json.load(sys.stdin)
    out = []
    for p in payloads:
        try:
            r = run_one(p)
        except BaseException as e:
            r = {"harness_error": repr(e)}
        out.append({"payload": p, **r})
    print(json.dumps(out, indent=1, default=str))
