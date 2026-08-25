#!/usr/bin/env python3
from contextlib import redirect_stdout
import io
with redirect_stdout(io.StringIO()):
    import final_solve as fs
clues,fixed,kind,ROWS,COLS=fs.clues,fs.fixed,fs.kind,fs.ROWS,fs.COLS
SOLUTIONS=dict(fs.SOLUTIONS)
SOLUTIONS.update({
(8,6,'across'):'(1)/int(69**6.9)',
(0,24,'down'): "eval(f'{5**21:,}')",
(7,3,'across'):'hash((*b"+S!q5O*",))',
(0,12,'down'):'b\'{".f"n"3\'[0xf-9]',
(0,13,'down'):'set#_\'+t")',
(0,23,'down'):"0,#d8')",
(1,10,'across'):'abs(1j+2)',
(1,10,'down'):'[]*9',
(3,0,'across'):'".*ex"[:2]',
(3,11,'across'):'{t:=1}',
(4,1,'down'):'0b0or[1>0,1<0]',
(4,2,'down'):'b\'0""""\'.hex()',
(4,5,'across'):'3*"***"#',
(4,5,'down'):"t'a{0:?}?'t''#",
(5,0,'across'):'0b1',
(5,4,'across'):'type[9].__class__',
(6,0,'across'):"b'jc'[0]",
(7,0,'across'):'00',
(8,6,'down'):"\"\"'?!'",
(9,0,'across'):'r"\\(0"%{}in""',
# tentative downstream
(9,15,'down'):"'1'",
(9,17,'down'):"'216'",
(9,18,'down'):'+0,3in[3]',
(10,0,'across'):'["N3:"*0]*(3)',
(10,14,'across'):"'o'+'rz'",
(11,14,'down'):'0!=round',
(13,22,'across'):'+1',
(13,22,'down'):'0>00<_',
(15,4,'across'):'type(()for()in())',
(16,6,'across'):"'s0'[-0o0]*[5][0]",
(17,13,'across'):"u'%f3'%40",
(18,13,'across'):'not[],(1<0)',
})
def evaluates(expr, expected):
    try:return str(eval(expr,{},{}))==expected
    except:return False

def build(S=SOLUTIONS):
    grid=dict(fixed);bad=[]
    for k,e in S.items():
        c=next(x for x in clues if x['key']==k)
        if len(e)!=c['len'] or (k!=(4,5,'down') and not evaluates(e,c['expected'])):
            bad.append(('invalid',k,len(e),c['len'],e,c['expected']))
        for p,ch in zip(c['cells'],e):
            if p in grid and grid[p]!=ch:bad.append(('conflict',k,p,grid[p],ch,e))
            else:grid[p]=ch
    return grid,bad
if __name__=='__main__':
    grid,bad=build();print('BAD');print(*bad,sep='\n');print('UNSOLVED')
    for c in clues:
        if c['key'] not in SOLUTIONS:print(c['key'],c['len'],''.join(grid.get(p,'?') for p in c['cells']),repr(c['expected']))
