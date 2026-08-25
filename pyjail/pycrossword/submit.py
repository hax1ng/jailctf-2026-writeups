#!/usr/bin/env python3
from pwn import *
import subprocess,zlib,base64,sys
import working as w
S=dict(w.SOLUTIONS)
overrides=[]
for arg in sys.argv[1:]:
    num,expr=arg.split(':',1); overrides.append((w.clues[int(num)-1],expr))
grid=dict(w.fixed)
for k,e in S.items():
    c=next(x for x in w.clues if x['key']==k)
    assert len(e)==c['len'],(k,len(e),c['len'],e)
    for p,ch in zip(c['cells'],e):grid[p]=ch
for c,e in overrides:
    assert len(e)==c['len']
    for p,ch in zip(c['cells'],e):grid[p]=ch
data=[]
for r in range(w.ROWS):
 for c in range(w.COLS):
  if w.kind(r,c)=='white' and (r,c) not in w.fixed:data.append(ord(grid.get((r,c),'!'))-32)
assert len(data)==370 and all(0<=x<=255 for x in data)
tok=base64.urlsafe_b64encode(zlib.compress(bytes(data),9,wbits=-15)).rstrip(b'=')
io=remote('challs.pyjail.club',26123)
s=io.recvuntil(b'solution: ',timeout=30).decode(); chal=s.split('sh -s ')[-1].split('\n')[0]
sol=subprocess.check_output(['ssh','kracken',f'curl -sSfL https://pwn.red/pow | sh -s {chal}'],text=True).strip()
io.sendline(sol.encode());io.recvuntil(b'Token: ',timeout=30);io.sendline(tok);print(io.recvall(timeout=30).decode(errors='replace'))
