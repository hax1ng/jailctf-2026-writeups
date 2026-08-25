import json,sys,time,random
from collections import defaultdict
from ortools.linear_solver import pywraplp
D=json.load(open('/tmp/state_backup/real_multisets.json'));C={int(k):v for k,v in D['char'].items()};Fset=set(map(int,D['F']));R0={int(k):v for k,v in D['R'].items()};Rc=dict(R0)
for v in [125,141,152,199]:Rc[v]+=1
Rc[156]=5;Rc[217]=3
Fc={int(k):v for k,v in json.load(open(sys.argv[1])).items()};XS=json.load(open('/tmp/state_backup/xsets.json'));xFs=set(XS['xF']);xRs=set(XS['xR']);NS=json.load(open('/tmp/state_backup/nsets_partial.json'));nfP=set(NS['nF']['present']);nfA=set(NS['nF']['absent']);nrP=set(NS['nR']['present']);nrA=set(NS['nR']['absent']);Hc={152:7,153:9,154:3,155:9,161:12,162:4}
vals=sorted(C);anc={0:106,1:97,2:105,3:108,4:123,141:125};E=[];G=defaultdict(list)
for p in range(142):
 for c in vals:
  if p in anc and c!=anc[p]:continue
  f=c+p;r=c+141-p;nf=min(p,c);nr=min(141-p,c);xf=max(p,c);xr=max(141-p,c);h=sum(map(ord,str(sum(map(ord,f'[[{p}],{c}]')))))
  if f not in Fset or r not in R0 or xf not in xFs or xr not in xRs or nf in nfA or nr in nrA or h not in range(152,166):continue
  i=len(E);E.append((p,c));
  for k in [('p',p),('c',c),('f',f),('r',r),('nf',nf),('nr',nr),('xf',xf),('xr',xr),('h',h)]:G[k].append(i)
s=pywraplp.Solver.CreateSolver('SCIP');s.SetTimeLimit(600000);s.SetNumThreads(6);x=[s.BoolVar('x%d'%i) for i in range(len(E))]
def con(ids,lo,hi):s.Add(sum(x[i] for i in ids)>=lo);s.Add(sum(x[i] for i in ids)<=hi)
for p in range(142):con(G['p',p],1,1)
for c,n in C.items():con(G['c',c],n,n)
for v,n in Fc.items():con(G['f',v],n,n)
for v,n in Rc.items():con(G['r',v],n,n)
for v,n in Hc.items():con(G['h',v],n,n)
for tag,S in [('nf',nfP),('nr',nrP),('xf',xFs),('xr',xRs)]:
 for v in S:con(G[tag,v],1,s.infinity())
r=random.Random(int(sys.argv[2]) if len(sys.argv)>2 else 1);obj=s.Objective()
for z in x:obj.SetCoefficient(z,r.randint(0,1000))
obj.SetMinimization();print('vars',len(x),'cons',s.NumConstraints(),flush=True);t=time.time();st=s.Solve();print('status',st,'t',time.time()-t,'nodes',s.nodes(),flush=True)
if st in (s.FEASIBLE,s.OPTIMAL):
 flag=''.join(chr(next(c for i,(pp,c) in enumerate(E) if pp==p and x[i].solution_value()>.5)) for p in range(142));print('FLAG',flag);print('H',{v:sum(1 for p,c in enumerate(map(ord,flag)) if sum(map(ord,str(sum(map(ord,f"[[{p}],{c}]")))))==v) for v in range(152,166)});print('F',{v:sum(1 for p,c in enumerate(map(ord,flag)) if c+p==v) for v in sorted(Fset)})
