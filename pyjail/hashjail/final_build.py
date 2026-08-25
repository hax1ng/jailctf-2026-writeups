from hashlib import sha256
import ast
from semantic import F
# Candidate maps from GPU scan.
short={}; chars={}; kinds={}
for line in open('m2-all.out'):
    k,pos,aux,tok=line.split(); k=int(k); pos=int(pos); aux=int(aux)
    d=sha256(repr(tok).encode()).digest()
    if k==3:
        p=d[pos+1:pos+3]; short.setdefault(p,tok)
    elif k==4:
        assert d[pos+1] in b"'\"" and d[pos+3]==d[pos+1]
        chars.setdefault(chr(aux),tok)
    else:kinds.setdefault(k,tok)
# mro B's huge-result emission was disabled; this old-format candidate was captured before disabling.
kinds[15]='x00000201af'
ids={
 'ID:new':(kinds[10],kinds[11]),
 'ID:self':(kinds[12],kinds[13]),
 'ID:mro':(kinds[14],kinds[15]),
 'ID:dict':(kinds[16],kinds[17]),
}
header=['x00004f4a47','x00931f420f','x2877dad721']
tokens=header[:]
for x in F:
    if x.startswith('ID:'):tokens.extend(ids[x])
    elif len(x)>=2 and x[0] in "'\"" and x[-1]==x[0]:
        c=ast.literal_eval(x); assert len(c)==1
        tokens.append(chars[c])
    else:
        assert len(x)<=2
        p=(x if len(x)==2 else x+' ').encode()
        tokens.append(short[p])
source=b''.join(sha256(repr(t).encode()).digest() for t in tokens)
open('final_input.txt','w').write(' '.join(tokens)+'\n')
open('final_source.bin','wb').write(source)
print('tokens',len(tokens),'input bytes',sum(map(len,tokens))+len(tokens),'source bytes',len(source))
print('ids',ids)
print('all structural',sorted((k.decode(),v) for k,v in short.items()))
print('all chars',sorted(chars))
print('header',repr(source[:96]))
# Show exact logical code extracted line by line after decoding.
text=source.decode('iso8859-4')
for i,line in enumerate(text.splitlines()):
    code=line.split('#',1)[0]
    if code: print(f'{i+1:03}: {code!r}')
try:
    compile(source,'<hashjail>','eval');print('compile OK')
    print('local eval:',eval(source,{'__builtins__':{}}))
except Exception as e:
    print('local:',type(e).__name__,e)
