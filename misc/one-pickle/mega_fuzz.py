#!/usr/bin/env python3
"""Broad differential fuzz with the REAL 3-gate oracle.
Looking for: modelscan PASS + picklescan PASS + fickling PASS + C resolves a DANGEROUS global.
Seeds with dangerous & innocuous globals and perturbs with frames, memo ops, stack manip.
Runs quietly; prints any all-gate-pass-with-dangerous-C hit.
"""
import io, os, struct, random, sys
import _pickle, pickletools
import modelscan.settings, modelscan.modelscan
from picklescan.scanner import scan_pickle_bytes, SafetyLevel, _unsafe_globals
import fickling
from fickling.fickle import Pickled
from fickling.analysis import check_safety, Severity

MS = modelscan.modelscan.ModelScan(settings=modelscan.settings.DEFAULT_SETTINGS)

def is_dangerous(m,n):
    uf=_unsafe_globals.get(m)
    if uf is None and "." in m:
        parts=m.split(".")
        for i in range(1,len(parts)):
            if _unsafe_globals.get(".".join(parts[:i]))=="*": uf="*"; break
    return uf is not None and (uf=="*" or n in uf)

class Sent:
    def __init__(s,t=None): s.t=t
    def __call__(s,*a,**k): return s
    def __getattr__(s,n): return Sent((s.t,n))
    def __setstate__(s,st): pass

def c_dangerous(data):
    seen=[]
    class U(_pickle.Unpickler):
        def find_class(s,m,n): seen.append((m,n)); return Sent((m,n))
        def persistent_load(s,p): return Sent(('p',p))
    try: U(io.BytesIO(data)).load()
    except Exception: pass
    return any(is_dangerous(m,n) for (m,n) in seen), seen

def modelscan_pass(data):
    open('/tmp/mf.pkl','wb').write(data)
    try:
        r=MS.scan('/tmp/mf.pkl')
        return not (r['issues'] or r['errors'])
    except Exception:
        return False

def picklescan_pass(data):
    try:
        r=scan_pickle_bytes(io.BytesIO(data),1337)
        return not (r.scan_err or r.issues_count>0 or any(g.safety!=SafetyLevel.Innocuous for g in r.globals))
    except Exception:
        return False

def fickling_pass(data):
    open('/tmp/mf.pkl','wb').write(data)
    try:
        return bool(fickling.is_likely_safe('/tmp/mf.pkl'))
    except Exception:
        return False

def all_pass(data):
    # cheapest checks first, and require C-dangerous
    cd, seen = c_dangerous(data)
    if not cd: return False, seen
    if not picklescan_pass(data): return False, seen
    if not modelscan_pass(data): return False, seen
    if not fickling_pass(data): return False, seen
    return True, seen

def sbu(s):
    b=s.encode(); return b'\x8c'+bytes([len(b)])+b

DANGER=[("os","system"),("posix","system"),("builtins","eval"),("subprocess","Popen"),
        ("operator","attrgetter"),("_io","FileIO")]
INNOC=[("collections","OrderedDict"),("numpy","dtype"),("numpy._core.multiarray","_reconstruct")]

FRAG=[b'\x94',b'0',b'2',b'(',b')',b'N',b']',b'}',b'\x88',b'K\x05',b'h\x00',b'q\x00',
      b'\x8f',b'\x91',b'\x85',b'R',b'b',b'e',b'a',b'\x90',b'.',b's',b'u',b'\x93']

def rand_global():
    m,n = random.choice(DANGER+INNOC)
    form = random.random()
    if form<0.5:
        return b'c'+m.encode()+b'\n'+n.encode()+b'\n'
    else:
        return sbu(m)+sbu(n)+b'\x93'  # STACK_GLOBAL

def rand_pickle():
    parts=[b'\x80\x04']
    # optional frame
    body=[]
    for _ in range(random.randint(1,7)):
        r=random.random()
        if r<0.4: body.append(rand_global())
        else: body.append(random.choice(FRAG))
    body_b=b''.join(body)
    if random.random()<0.5:
        fl=random.randint(0,len(body_b)+3)
        parts.append(b'\x95'+struct.pack('<Q',fl))
    parts.append(body_b)
    if not body_b.endswith(b'.'):
        parts.append(b'.')
    return b''.join(parts)

def main():
    N=int(sys.argv[1]) if len(sys.argv)>1 else 200000
    random.seed(1337)
    hits=0
    for i in range(N):
        data=rand_pickle()
        ok,seen=all_pass(data)
        if ok:
            hits+=1
            print(f"*** ALL-GATE HIT #{hits}: {data.hex()}  C_seen={seen}")
            with open('/tmp/mega_hits.txt','a') as f:
                f.write(data.hex()+"  "+repr(seen)+"\n")
        if i%20000==0 and i>0:
            print(f"  ...{i} tested, {hits} hits", file=sys.stderr)
    print(f"DONE tested={N} hits={hits}")

if __name__=='__main__':
    main()
