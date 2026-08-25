import sys
data = open(sys.argv[1],"rb").read()
if data.endswith(b"\n"): data = data[:-1]
x = data.decode("utf-8")
# EXACT challenge line semantics:
{*"[](){}.@"} & set(x) or min(x)>" ">exec(x)
