import json,sys,time
from collections import defaultdict
from pysat.formula import CNF,IDPool
from pysat.card import CardEnc,EncType
from pysat.solvers import Solver
D=json.load(open('/tmp/state_backup/real_multisets.json'));C={int(k):v for k,v in D['char'].items()};Fset=set(map(int,D['F']));R0={int(k):v for k,v in D['R'].items()};Rc=dict(R0)
for v in [125,141,152,199]:Rc[v]+=1
Rc[156]=5;Rc[217]=3
Fc={int(k):v for k,v in json.load(open(sys.argv[1])).items()};XS=json.load(open('/tmp/state_backup/xsets.json'));xFs=set(XS['xF']);xRs=set(XS['xR']);NS=json.load(open('/tmp/state_backup/nsets_partial.json'));nfP=set(NS['nF']['present']);nfA=set(NS['nF']['absent']);nrP=set(NS['nR']['present']);nrA=set(NS['nR']['absent'])
vals=sorted(C);anc={0:106,1:97,2:105,3:108,4:123,141:125};X=[];G=defaultdict(list)
for p in range(142):
 for c in vals:
  if p in anc and c!=anc[p]:continue
  f=c+p;r=c+141-p;nf=min(p,c);nr=min(141-p,c);xf=max(p,c);xr=max(141-p,c)
  if f not in Fset or r not in R0 or xf not in xFs or xr not in xRs or nf in nfA or nr in nrA:continue
  X.append((p,c));lit=len(X)
  for key in [('p',p),('c',c),('f',f),('r',r),('nf',nf),('nr',nr),('xf',xf),('xr',xr)]:G[key].append(lit)
cnf=CNF();pool=IDPool(start_from=len(X)+1)
encname=sys.argv[3] if len(sys.argv)>3 else 'seqcounter'
enc=getattr(EncType,encname)
def eq(lits,k):cnf.extend(CardEnc.equals(lits=lits,bound=k,vpool=pool,encoding=enc).clauses)
for p in range(142):eq(G['p',p],1)
for c,n in C.items():eq(G['c',c],n)
for v,n in Fc.items():eq(G['f',v],n)
for v,n in Rc.items():eq(G['r',v],n)
for tag,S in [('nf',nfP),('nr',nrP),('xf',xFs),('xr',xRs)]:
 for v in S:cnf.append(G[tag,v])
name=sys.argv[2] if len(sys.argv)>2 else 'cadical195';print('X',len(X),'vars',pool.top,'clauses',len(cnf.clauses),'solver',name,'enc',encname,flush=True);t=time.time()
with Solver(name=name,bootstrap_with=cnf.clauses) as s:
 ok=s.solve();print('SAT?',ok,'t',time.time()-t,'stats',s.accum_stats(),flush=True)
 if ok:
  M=set(x for x in s.get_model() if x>0);flag=''.join(chr(next(c for i,(pp,c) in enumerate(X,1) if pp==p and i in M)) for p in range(142));print('FLAG',flag)
