"""Run-length encode one line of lowercase letters, quickly.

The input shape decides the method, judged from three small samples:

- Rare repeats: bulk-interleave each letter with "1" (already the
  answer for one-letter runs) and rewrite just the longer runs.
  A big-integer xor against a one-byte shift marks every repeat
  with a zero byte, so those runs are found without scanning in
  Python.
- Dense runs, nearly all of length at most 9: count all runs at
  the same time using byte-packed big-integer masks, then keep
  only the letter/digit pairs at run starts via itertools.compress.
  A run longer than 9 leaves a ":" digit that is patched with its
  true count afterwards.
- Anything else: a tight byte loop appending output bytes to a
  list.

The program reads the sole file in /input and writes the matching
/output/<id>.out.
"""

import os

# Spelling of short counts, shared by every path so formatting a
# small number never happens in a hot loop.
COUNT_TEXT = (
    b"0", b"1", b"2", b"3", b"4", b"5", b"6", b"7", b"8", b"9",
    b"10", b"11", b"12", b"13", b"14", b"15", b"16", b"17", b"18",
)

# Translation table collapsing any nonzero byte to 1.
TO_FLAG = bytes([0] + [1] * 255)


def run_starts(data):
    """Flag bytes: 1 at the first letter of each run, else 0.

    Reading the line as a little-endian integer and XORing it with
    itself shifted by one byte gives zero exactly where a letter
    repeats its predecessor.
    """
    size = len(data)
    value = int.from_bytes(data, "little")
    shifted = (value ^ (value << 8)).to_bytes(size + 1, "little")
    return shifted[:size].translate(TO_FLAG)


def by_loop(data):
    result = []
    append = result.append
    counts = COUNT_TEXT
    letter = data[0]
    run = 0
    for byte in data + b"\n":
        if byte == letter:
            run += 1
            continue
        append(letter)
        if run < 10:
            append(48 + run)
        elif run < 19:
            result.extend(counts[run])
        else:
            result.extend(str(run).encode())
        letter = byte
        run = 1
    return bytes(result)


def by_segments(data):
    size = len(data)
    pairs = bytearray(2 * size)
    pairs[0::2] = data
    pairs[1::2] = b"1" * size
    flags = run_starts(data)
    find = flags.find
    counts = COUNT_TEXT
    result = bytearray()
    cursor = 0
    while True:
        repeat = find(b"\x00", cursor + 1)
        if repeat < 0:
            break
        start = repeat - 1
        stop = find(b"\x01", repeat)
        if stop < 0:
            stop = size
        result += pairs[2 * cursor:2 * start]
        result.append(data[start])
        run = stop - start
        result += counts[run] if run < 19 else str(run).encode()
        cursor = stop
    result += pairs[2 * cursor:]
    return bytes(result)


def by_packed_masks(data):
    from itertools import compress

    size = len(data)
    flags = run_starts(data)
    starts = int.from_bytes(flags, "little")
    ones = int.from_bytes(b"\x01" * size, "little")
    # Each round keeps a flag at starts whose run exceeds k; the
    # packed sum of those flags is every run length minus one,
    # capped at 9, which turns longer runs into a ":" digit.
    alive = starts
    extra = 0
    for k in range(1, 10):
        alive &= ones ^ (starts >> (8 * k))
        extra += alive
        if not alive:
            break
    digits = (49 * starts + extra).to_bytes(size, "little")
    pairs = bytearray(2 * size)
    pairs[0::2] = data
    pairs[1::2] = digits
    keep = bytearray(2 * size)
    keep[0::2] = flags
    keep[1::2] = flags
    result = bytes(compress(pairs, keep))
    if b":" not in result:
        return result
    pieces = []
    written = 0
    scanned = 0
    run_number = 0
    at = digits.find(58)
    while at >= 0:
        run_number += flags.count(1, scanned, at)
        stop = flags.find(1, at + 1)
        if stop < 0:
            stop = size
        marker = 2 * run_number + 1
        pieces.append(result[written:marker])
        pieces.append(str(stop - at).encode())
        written = marker + 1
        scanned = at + 1
        run_number += 1
        at = digits.find(58, at + 1)
    pieces.append(result[written:])
    return b"".join(pieces)


def encode(data):
    size = len(data)
    if size < 4096:
        return by_loop(data) if size else b""
    repeated = 0
    over_nine = 0
    sampled = 0
    sample_offsets = (0, size // 2, max(0, size - 8192))
    for offset in sample_offsets:
        flags = run_starts(data[offset:offset + 8192])
        repeated += flags.count(b"\x01\x00") + (flags[1] == 0)
        over_nine += flags.count(b"\x01" + b"\x00" * 9)
        sampled += len(flags)
    if repeated * 12 < sampled:
        return by_segments(data)
    if over_nine * 250 < sampled:
        return by_packed_masks(data)
    return by_loop(data)


def main():
    name = os.listdir("/input")[0]
    with open("/input/" + name, "rb") as source:
        line = source.read().rstrip(b"\r\n")
    os.makedirs("/output", exist_ok=True)
    stem = name[:-3] if name.endswith(".in") else name
    with open("/output/" + stem + ".out", "wb") as sink:
        sink.write(encode(line) + b"\n")


if __name__ == "__main__":
    main()
