"""Tests for the pure-Python Keccak-256 (known EVM selectors)."""

from mintsentry.keccak import keccak_256, selector


def test_keccak_empty():
    assert keccak_256(b"").hex() == (
        "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
    )


def test_known_selectors():
    assert selector("owner()") == "0x8da5cb5b"
    assert selector("transfer(address,uint256)") == "0xa9059cbb"
    assert selector("totalSupply()") == "0x18160ddd"
    assert selector("balanceOf(address)") == "0x70a08231"
    assert selector("totalMinted()") == "0xa2309ff8"
