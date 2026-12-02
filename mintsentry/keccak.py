"""Minimal pure-Python Keccak-256 (NOT NIST SHA3-256).

Needed to compute EVM function selectors without pulling in web3 /
eth-hash. Verified against known selectors in tests/test_keccak.py:
  owner()                    -> 0x8da5cb5b
  transfer(address,uint256)  -> 0xa9059cbb
  totalSupply()              -> 0x18160ddd
  balanceOf(address)         -> 0x70a08231
"""

_MASK = (1 << 64) - 1

_ROUNDS = 24

_RC = [
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A,
    0x8000000080008000, 0x000000000000808B, 0x0000000080000001,
    0x8000000080008081, 0x8000000000008009, 0x000000000000008A,
    0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089,
    0x8000000000008003, 0x8000000000008002, 0x8000000000000080,
    0x000000000000800A, 0x800000008000000A, 0x8000000080008081,
    0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
]

_R = [
    [0, 36, 3, 41, 18],
    [1, 44, 10, 45, 2],
    [62, 6, 43, 15, 61],
    [28, 55, 25, 21, 56],
    [27, 20, 39, 8, 14],
]

# Pi: lane (x, y) moves to (y, (2x+3y) mod 5); flat dest = y + 5*((2x+3y)%5).
# Computed, not copied: _PI[x][y] = y + 5 * ((2*x + 3*y) % 5).
_PI = [
    [0, 16, 7, 23, 14],
    [10, 1, 17, 8, 24],
    [20, 11, 2, 18, 9],
    [5, 21, 12, 3, 19],
    [15, 6, 22, 13, 4],
]


def _rol(x: int, n: int) -> int:
    return ((x << n) | (x >> (64 - n))) & _MASK


def _keccak_f1600(state):
    for rnd in range(_ROUNDS):
        # Theta
        c = [state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20]
             for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rol(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                state[x + 5 * y] ^= d[x]
        # Rho + Pi
        b = [0] * 25
        for x in range(5):
            for y in range(5):
                b[_PI[x][y]] = _rol(state[x + 5 * y], _R[x][y])
        # Chi
        for x in range(5):
            for y in range(5):
                state[x + 5 * y] = b[x + 5 * y] ^ ((~b[(x + 1) % 5 + 5 * y]) & b[(x + 2) % 5 + 5 * y])
        # Iota
        state[0] ^= _RC[rnd]
    return state


def keccak_256(data: bytes) -> bytes:
    """Keccak-256 digest of data (Ethereum's hash, pre-NIST padding 0x01)."""
    rate = 136  # bytes for Keccak-256
    state = [0] * 25
    # pad10*1 with domain 0x01
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % rate != rate - 1:
        padded.append(0x00)
    padded.append(0x80)
    for off in range(0, len(padded), rate):
        block = padded[off:off + rate]
        for i in range(rate // 8):
            word = int.from_bytes(block[i * 8:(i + 1) * 8], "little")
            state[i] ^= word
        state = _keccak_f1600(state)
    out = b"".join(state[i].to_bytes(8, "little") for i in range(4))
    return out


def selector(signature: str) -> str:
    """First 4 bytes of keccak256(signature), as 0x-prefixed hex."""
    return "0x" + keccak_256(signature.encode()).hex()[:8]
