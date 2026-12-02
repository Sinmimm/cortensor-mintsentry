"""Regression tests for the CLI's provider wiring.

Covers the GATE 1 failure of 2 Des 2026: the SDK's httpx client
(trust_env=True) raised `InvalidURL: Invalid port: ':1]'` because the
stock NO_PROXY contains bracketed IPv6 literals ([::1], [fd8b:...]).
"""

import os

import pytest

from mintsentry.cli import _raise_provider_timeout, _sanitize_no_proxy


def test_raise_provider_timeout_patches_providers_section(tmp_path):
    cfg = {"providers": {"ollama": {"timeout_seconds": 60, "model": "qwen2.5:1.5b"}},
           "models": {}}
    path = tmp_path / "agents.json"
    path.write_text(__import__("json").dumps(cfg))
    assert _raise_provider_timeout(str(path), "ollama") is True
    out = __import__("json").loads(path.read_text())
    assert out["providers"]["ollama"]["timeout_seconds"] == 900


def test_raise_provider_timeout_models_section_alone_is_not_enough(tmp_path):
    # Regression: patching ONLY "models" silently did nothing (2 Des 2026).
    # The helper must hit "providers"; a config with the block only under
    # "models" is still patched there as a fallback.
    cfg = {"models": {"ollama": {"timeout_seconds": 60}}}
    path = tmp_path / "agents.json"
    path.write_text(__import__("json").dumps(cfg))
    assert _raise_provider_timeout(str(path), "ollama") is True
    out = __import__("json").loads(path.read_text())
    assert out["models"]["ollama"]["timeout_seconds"] == 900


def test_sanitize_no_proxy_strips_bracketed_entries(monkeypatch):
    monkeypatch.setenv(
        "NO_PROXY",
        "localhost,127.0.0.1,::1,[::1],198.19.0.1,[fd8b:4f84:7d32:99::1]",
    )
    monkeypatch.setenv("no_proxy", "[::1],localhost")
    _sanitize_no_proxy()
    assert os.environ["NO_PROXY"] == "localhost,127.0.0.1,::1,198.19.0.1"
    assert os.environ["no_proxy"] == "localhost"


def test_sanitize_no_proxy_keeps_clean_value(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1")
    _sanitize_no_proxy()
    assert os.environ["NO_PROXY"] == "localhost,127.0.0.1"
