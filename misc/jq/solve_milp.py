import json,sys,time,numpy as np
from collections import defaultdict,Counter
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import lil_matrix
D=json.load(open('/tmp/state_backup/real_multisets.json'));C={int(k):v for k,v in D['char'].items()};Fset=set(map(int,D['F']));R0={int(k):v for k,v in D['R'].items()};Rc=dict(R0)
for v in [125,141,152,199]:Rc[v]+=1
Rc[156]=5;Rc[217]=3
Fc={int(k):v for k,v in json.load(open(sys.argv[1])).items()}
XS=json.load(open('/tmp/state_backup/xsets.json'));xFs=set(XS['xF']);xRs=set(XS['xR']);NS=json.load(open('/tmp/state_backup/nsets_partial.json'));nfP=set(NS['nF']['present']);nfA=set(NS['nF']['absent']);nrP=set(NS['nR']['present']);nrA=set(NS['nR']['absent'])
vals=sorted(C);anc={0:106,1:97,2:105,3:108,4:123,141:125};X=[]; groups=defaultdict(list)
for p in range(142):
 for c in vals:
  if p in anc and c!=anc[p]:continue
  f=c+p;r=c+141-p;nf=min(p,c);nr=min(141-p,c);xf=max(p,c);xr=max(141-p,c)
  if f not in Fset or r not in R0 or xf not in xFs or xr not in xRs or nf in nfA or nr in nrA:continue
  i=len(X);X.append((p,c));
  for key in [('p',p),('c',c),('f',f),('r',r),('nf',nf),('nr',nr),('xf',xf),('xr',xr)]:groups[key].append(i)
rows=[];lo=[];hi=[]
def add(ids,l,h):rows.append(ids);lo.append(l);hi.append(h)
for p in range(142):add(groups['p',p],1,1)
for c,n in C.items():add(groups['c',c],n,n)
for v,n in Fc.items():add(groups['f',v],n,n)
for v,n in Rc.items():add(groups['r',v],n,n)
for tag,S in [('nf',nfP),('nr',nrP),('xf',xFs),('xr',xRs)]:
 for v in S:add(groups[tag,v],1,np.inf)
A=lil_matrix((len(rows),len(X)),dtype=float)
for j,ids in enumerate(rows):A[j,ids]=1
print('vars',len(X),'rows',len(rows),flush=True);t=time.time()
res=milp(c=np.zeros(len(X)),integrality=np.ones(len(X)),bounds=Bounds(0,1),constraints=LinearConstraint(A.tocsr(),np.array(lo),np.array(hi)),options={'time_limit':300,'presolve':True,'mip_rel_gap':0})
print(res.message,'t',time.time()-t,flush=True)
if res.x is not None:
 flag=''.join(chr(next(c for i,(pp,c) in enumerate(X) if pp==p and res.x[i]>.5)) for p in range(142));print('FLAG',flag);print('fun',res.fun,'maxfrac',max(min(abs(x),abs(1-x)) for x in res.x))
