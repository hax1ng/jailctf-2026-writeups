#!/usr/bin/env python3
"""Ground-truth oracle: replicate main.py gates exactly, report which gate each pickle hits.
Usage: ./venv/bin/python3 oracle_test.py <hexstring>   OR import and call check(bytes)."""
import sys, io, traceback

def check(data: bytes, do_load=False, verbose=True):
    """Returns dict of gate results. Mirrors main.py order."""
    out = {}
    # write to a temp path like main.py
    path = '/tmp/oracle_malicious.pkl'
    open(path, 'wb').write(data)

    # --- Gate 1: modelscan ---
    try:
        import modelscan.settings, modelscan.modelscan
        scan = modelscan.modelscan.ModelScan(settings=modelscan.settings.DEFAULT_SETTINGS)
        result = scan.scan(path)
        out['modelscan_issues'] = len(result['issues'])
        out['modelscan_errors'] = result['errors']
        out['modelscan_pass'] = not (result['issues'] or result['errors'])
    except Exception as e:
        out['modelscan_exc'] = f"{type(e).__name__}: {e}"
        out['modelscan_pass'] = False

    # --- Gate 2: picklescan ---
    try:
        from picklescan.scanner import scan_pickle_bytes, SafetyLevel
        r = scan_pickle_bytes(open(path, 'rb'), 1337)
        out['ps_globals'] = [(g.module, g.name, g.safety.name) for g in r.globals]
        out['ps_scan_err'] = r.scan_err
        out['ps_issues'] = r.issues_count
        out['ps_pass'] = not (r.scan_err or r.issues_count > 0 or
                              not all(g.safety == SafetyLevel.Innocuous for g in r.globals))
    except Exception as e:
        out['ps_exc'] = f"{type(e).__name__}: {e}"
        out['ps_pass'] = False

    # --- Gate 3: fickling ---
    try:
        import fickling
        v = fickling.is_likely_safe(path)
        out['fickling_result'] = v
        out['fickling_pass'] = bool(v)
    except Exception as e:
        out['fickling_exc'] = f"{type(e).__name__}: {e}"
        out['fickling_pass'] = False   # a crash here = main.py crash = NO flag

    out['ALL_GATES_PASS'] = out.get('modelscan_pass') and out.get('ps_pass') and out.get('fickling_pass')

    # --- actual pickle.load (only if requested; sandboxed sort of) ---
    if do_load:
        try:
            import pickle
            obj = pickle.load(open(path, 'rb'))
            out['load_ok'] = True
            out['load_repr'] = repr(obj)[:200]
        except Exception as e:
            out['load_exc'] = f"{type(e).__name__}: {e}"
            out['load_tb'] = traceback.format_exc()[-500:]
    if verbose:
        for k, val in out.items():
            print(f"  {k}: {val}")
    return out

if __name__ == '__main__':
    hx = sys.argv[1] if len(sys.argv) > 1 else open('exploit.hex').read().strip()
    data = bytes.fromhex(hx)
    print(f"[*] {len(data)} bytes")
    import pickletools
    try:
        pickletools.dis(io.BytesIO(data))
    except Exception as e:
        print("  (dis failed:", e, ")")
    print("--- gates ---")
    check(data, do_load=('--load' in sys.argv))
