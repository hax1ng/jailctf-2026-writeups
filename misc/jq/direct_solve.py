import json,time,sys
from collections import defaultdict
from ortools.sat.python import cp_model
D=json.load(open('state_backup/real_multisets.json'))
C={int(k):v for k,v in D['char'].items()}; F={int(k):v for k,v in D['F'].items()};R={int(k):v for k,v in D['R'].items()}
# debug-amplifier remeasurement: F[98] is one occurrence, not two.
F[98]=1
Fsat={111,142,144,154,156,163}; Rsat={156,217}
n=142; vals=sorted(C)
NF=json.load(open('state_backup/nF_set.json')); nfextra=set(NF['present']); nfall=set(range(33))|nfextra
m=cp_model.CpModel(); X={}; byp=defaultdict(list);byc=defaultdict(list);byf=defaultdict(list);byr=defaultdict(list);bynf=defaultdict(list)
anchors={0:106,1:97,2:105,3:108,4:123,141:125}
for p in range(n):
 for c in vals:
  if p in anchors and c!=anchors[p]:continue
  f=c+p;r=c+n-1-p;q=min(c,p)
  if f not in F or r not in R or q not in nfall:continue
  x=m.NewBoolVar(f'x_{p}_{c}');X[p,c]=x;byp[p].append(x);byc[c].append(x);byf[f].append(x);byr[r].append(x);bynf[q].append(x)
for p in range(n):
 if not byp[p]: print('EMPTY POSITION',p);sys.exit(1)
 m.Add(sum(byp[p])==1)
# exact non-saturated diagonal multiplicities; saturated values are >=3.
for f,cnt in F.items():m.Add(sum(byf[f])>=3 if f in Fsat else sum(byf[f])==cnt)
for r,cnt in R.items():m.Add(sum(byr[r])>=3 if r in Rsat else sum(byr[r])==cnt)
# One char-count measurement moved a char A to A+7. Preserve the independently verified charset.
fixes=[a for a in vals if a+7 in C and C[a]>=2]
y={a:m.NewBoolVar(f'fix_{a}_{a+7}') for a in fixes};m.Add(sum(y.values())==1)
for c,cnt in C.items():
 # actual[c] = base[c] - y[c] + y[c-7]
 m.Add(sum(byc[c]) == cnt - y.get(c,0) + y.get(c-7,0))
# Independent min-forward diagonal set. Every observed extra value occurs, and absent extras cannot occur (domain already filtered).
for q in nfextra:m.Add(sum(bynf[q])>=1)
print('vars',len(X),'domains min/max',min(map(len,byp.values())),max(map(len,byp.values())),'fixes',fixes,flush=True)
s=cp_model.CpSolver();s.parameters.max_time_in_seconds=int(sys.argv[1]) if len(sys.argv)>1 else 120;s.parameters.num_search_workers=20;s.parameters.log_search_progress=False
s.parameters.random_seed=int(sys.argv[2]) if len(sys.argv)>2 else 1
t=time.time();st=s.Solve(m);print(s.StatusName(st),'time',time.time()-t,flush=True)
if st in (cp_model.FEASIBLE,cp_model.OPTIMAL):
 flag=''.join(chr(next(c for c in vals if (p,c) in X and s.Value(X[p,c]))) for p in range(n));fix=next(a for a in fixes if s.Value(y[a]));print('FIX',fix,'->',fix+7);print('FLAG',flag)
 # projection details
 print('Fsat',{v:sum(1 for p,c in enumerate(map(ord,flag)) if c+p==v) for v in Fsat});print('Rsat',{v:sum(1 for p,c in enumerate(map(ord,flag)) if c+141-p==v) for v in Rsat})
