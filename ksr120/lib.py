"""ctypes front end for engine.c"""
import ctypes as C, hashlib
from pathlib import Path
L = C.CDLL(str(Path(__file__).resolve().parent / "engine.so"))
class Tree(C.Structure): _fields_ = [("n", C.c_uint8), ("op", C.c_uint8 * 64)]
class Suite(C.Structure): _fields_ = [("dom", C.c_int * 4), ("nd", C.c_int), ("nt", C.c_int), ("bud", C.c_int), ("hard", C.c_int), ("ts", C.c_uint64)]
class Pool(C.Structure): _fields_ = [("p", Tree * 6), ("f", C.c_double * 6), ("n", C.c_int), ("mem", Tree * 32), ("nm", C.c_int)]
L.util.restype = C.c_double; L.rtree.argtypes = [C.POINTER(Tree), C.c_uint64, C.c_int]
L.meta.argtypes = [C.POINTER(Tree), C.POINTER(Pool), C.c_int, C.POINTER(Suite), C.c_uint64, C.c_uint, C.c_int, C.POINTER(C.c_int)]
OPS = ["P", "M", "B", "R", "MEM", "SUB", "PUT", "PT", "IF", "U", "0", ".25", ".5", ".75", "BLAME", "STALL", "SIZE", "LT"]
AR = [0, 0, 0, 0, 0, 2, 3, 2, 3, 0, 0, 0, 0, 0, 1, 0, 1, 2]
def h64(*k): return int.from_bytes(hashlib.sha256("|".join(map(str, k)).encode()).digest()[:8], "big")
def T(s):
    """parse prefix text such as 'PUT P U R'"""
    t = Tree(); w = s.split(); t.n = len(w)
    for i, x in enumerate(w): t.op[i] = OPS.index(x)
    assert L.valid(C.byref(t)), s
    return t
def S(t): return " ".join(OPS[t.op[i]] for i in range(t.n))
def suite(dom, nt, bud, ts, hard=4):
    s = Suite(); s.nd = len(dom); s.nt, s.bud, s.hard, s.ts = nt, bud, hard, ts
    for i, d in enumerate(dom): s.dom[i] = d
    return s
def U(t, s):
    z = C.c_double(); return L.util(C.byref(t), C.byref(s), C.byref(z)), z.value
def pool(ts):
    p = Pool(); p.n = len(ts)
    for i, t in enumerate(ts): p.p[i] = t
    return p
def meta(who, p, n, s, sd, off=0, keepmem=1):
    u = C.c_int(); L.meta(C.byref(who) if who is not None else None, C.byref(p), n, C.byref(s), sd, off, keepmem, C.byref(u)); return u.value
BASE = T("PUT P U R")                                                             # frozen predecessor: random subtree replacement
HUMAN = T("IF U PUT P U SUB M U IF U PUT P U R PT P U")                           # textbook GP: 50% crossover, 25% subtree, 25% point
HUMAN2 = T("IF U PUT P U SUB B U IF U PUT P BLAME P R PT P U")
