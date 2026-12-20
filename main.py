import os

# Run-length encode one line of lowercase letters, as fast as stdlib allows.
# Reads /input/<id>.in (MAKEFUN_INPUT_DIR), writes /output/<id>.out.
#
# Idea: never loop over letters or runs in Python.  Viewing the line as a
# little-endian integer, x ^ (x >> 8) has a zero byte exactly where a letter
# equals the next one, so one C-level xor marks every run boundary.
# Translating that to 'A' inside runs and NUL at run ends lets bytes.split
# hand back one segment per run (segment length + 1 = run length), and
# masking the original integer with 0xFF at run starts plus deleting NULs
# yields the run-start letters.  Counts below 10 become digits by table
# translation and are interleaved with the letters by strided slice
# assignment; the rare counts of 10 or more are patched in afterwards.

TSPLIT = b"A" + b"\0" * 255          # equal-to-next -> 'A', run end -> NUL
TFF = b"\0" + b"\xff" * 255          # run end -> 0xFF mask byte
TDIG = bytes(range(49, 58)) + b"?" * 247  # run length-1 -> digit, >=9 -> '?'
T01 = b"\0" + b"\1" * 255            # nonzero -> 1

env = os.environ
indir = env.get("MAKEFUN_INPUT_DIR", "/input")
outdir = env.get("MAKEFUN_OUTPUT_DIR", "/output")
names = os.listdir(indir)
name = names[0]
for cand in names:
    if cand.endswith(".in"):
        name = cand
        break
fd = os.open(indir + "/" + name, os.O_RDONLY)
data = os.read(fd, 1000001)
while len(data) == 1000001:
    more = os.read(fd, 1000001)
    if not more:
        break
    data += more
data = data.rstrip(b"\r\n")
n = len(data)

if n == 0:
    out = b""
else:
    x = int.from_bytes(data, "little")
    d = (x ^ (x >> 8)).to_bytes(n, "little")
    if d.find(b"\0") < 0:
        # Every run has length 1: interleave letters with '1'.
        out = bytearray(2 * n)
        out[0::2] = data
        out[1::2] = b"1" * n
    else:
        s = d.translate(TSPLIT)
        if s.find(b"\0") == n - 1:
            # One run for the whole line.
            out = data[:1] + str(n).encode()
        else:
            segs = s.split(b"\0")
            mask = b"\xff" + d.translate(TFF)[:-1]
            starts = (x & int.from_bytes(mask, "little")).to_bytes(
                n, "little").translate(None, b"\0")
            if s.find(b"A" * 256) < 0:
                lens = bytes(map(len, segs))[:-1]
                digits = lens.translate(TDIG)
                out = bytearray(2 * len(starts))
                out[0::2] = starts
                out[1::2] = digits
                i = digits.find(b"?")
                if i >= 0:
                    fixes = []
                    while i >= 0:
                        fixes.append(i)
                        i = digits.find(b"?", i + 1)
                    parts = []
                    last = 0
                    view = memoryview(out)
                    for i in fixes:
                        parts.append(view[last:2 * i + 1])
                        parts.append(str(lens[i] + 1).encode())
                        last = 2 * i + 2
                    parts.append(view[last:])
                    out = b"".join(parts)
            else:
                # Some run is longer than 256: keep full lengths in an
                # array (imported only on this branch) and patch every
                # count of 10 or more, including ones whose low byte
                # alone would look like a single digit.
                from array import array
                arr = array("I", map(len, segs))
                raw = arr.tobytes()
                digits = raw[0::4][:-1].translate(TDIG)
                out = bytearray(2 * len(starts))
                out[0::2] = starts
                out[1::2] = digits
                fixes = set()
                i = digits.find(b"?")
                while i >= 0:
                    fixes.add(i)
                    i = digits.find(b"?", i + 1)
                for off in (1, 2, 3):
                    high = raw[off::4][:-1].translate(T01)
                    i = high.find(b"\1")
                    while i >= 0:
                        fixes.add(i)
                        i = high.find(b"\1", i + 1)
                parts = []
                last = 0
                view = memoryview(out)
                for i in sorted(fixes):
                    parts.append(view[last:2 * i + 1])
                    parts.append(str(arr[i] + 1).encode())
                    last = 2 * i + 2
                parts.append(view[last:])
                out = b"".join(parts)

outname = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
try:
    fd = os.open(outdir + "/" + outname,
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
except FileNotFoundError:
    os.makedirs(outdir, exist_ok=True)
    fd = os.open(outdir + "/" + outname,
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
os.write(fd, out)
os._exit(0)
