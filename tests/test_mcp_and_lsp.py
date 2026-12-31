"""Tests for 12-tool MCP server, LSP server, FSM fuzzer, and Encyclopedic Canon."""

from __future__ import annotations

import io
import json
import sys
from collections import OrderedDict

import pytest

from pravopys import check_text, fuzz_pravopys_fsm, preset_defaults, run_pravopys_chain
from pravopys.lsp_server import MAX_OPEN_DOCUMENTS, PravopysLSPServer
from pravopys.mcp_server import (
    MAX_MCP_LINE_BYTES,
    MCP_TOOLS,
    SUPPORTED_PROTOCOL_VERSIONS,
    PravopysMCPServer,
    serve_mcp_stdio,
)


def test_mcp_server_12_tools_and_protocol() -> None:
    srv = PravopysMCPServer()
    init_resp = srv.handle_request(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}}
    )
    assert init_resp is not None
    assert init_resp["result"]["protocolVersion"] == "2025-11-25"

    list_resp = srv.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    assert list_resp is not None
    assert len(list_resp["result"]["tools"]) == 12
    assert len(MCP_TOOLS) == 12

    for tool in ("pravopys_check", "pravopys_fix", "pravopys_format", "pravopys_chain", "pravopys_scorecard_svg"):
        call_resp = srv.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": tool, "arguments": {"text": "Цей проект."}},
            }
        )
        assert call_resp is not None
        assert call_resp["result"]["isError"] is False

    exp_resp = srv.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "pravopys_explain_section", "arguments": {"section": 126}},
        }
    )
    assert exp_resp is not None
    assert "126" in exp_resp["result"]["content"][0]["text"]


def test_lsp_server_lifecycle_and_actions() -> None:
    lsp = PravopysLSPServer()
    assert (
        lsp.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})[0]["result"][
            "capabilities"
        ]["hoverProvider"]
        is True
    )

    uri = "file:///article.md"
    pub = lsp.handle_message(
        {
            "jsonrpc": "2.0",
            "method": "textDocument/didOpen",
            "params": {"textDocument": {"uri": uri, "text": "Цей проект.\n"}},
        }
    )
    assert pub[0]["method"] == "textDocument/publishDiagnostics"
    assert len(pub[0]["params"]["diagnostics"]) >= 1

    actions = lsp.handle_message(
        {"jsonrpc": "2.0", "id": 2, "method": "textDocument/codeAction", "params": {"textDocument": {"uri": uri}}}
    )
    assert len(actions[0]["result"]) >= 1

    hover = lsp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "textDocument/hover",
            "params": {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 5}},
        }
    )
    assert "LOAN126" in hover[0]["result"]["contents"]["value"]


def test_encyclopedic_canon_and_fsm_wire_bypass() -> None:
    enc_text = "Борзна — місто. На сьогодні видатний проект [1] описано у травні місяці. К. : Наукова думка, 2020. Див. Вікіпедія."
    res = check_text(enc_text, config=preset_defaults("encyclopedic-manuscript"))
    codes = {d.code for d in res.diagnostics}
    assert {"ENC001", "ENC002", "ENC003", "ENC004", "ENC005", "ENC006", "LOAN126"}.issubset(codes)
    # [1] citation must remain untouched
    fixed = check_text(enc_text, config=preset_defaults("encyclopedic-manuscript"), fix=True).fixed_text or ""
    assert "[1]" in fixed
    assert "Київ : Наукова думка" in fixed

    # Wire bypass
    wire = '~= QLOOM/2.0 id="x" tier=L0 state=IDLE epoch=1\n'
    chain_wire = run_pravopys_chain(wire)
    assert chain_wire["bypassed"] is True
    assert chain_wire["polished_text"] == wire

    # FSM fuzzer
    assert fuzz_pravopys_fsm(trials=256)["passed"] is True


def test_mcp_protocol_2026_07_28_and_stdin_line_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    srv = PravopysMCPServer()
    assert "2026-07-28" in SUPPORTED_PROTOCOL_VERSIONS
    for ver in ("2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"):
        resp = srv.handle_request(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": ver}}
        )
        assert resp is not None
        assert resp["result"]["protocolVersion"] == ver

    oversized_ascii = "x" * (MAX_MCP_LINE_BYTES + 1)
    oversized_utf8 = "а" * (MAX_MCP_LINE_BYTES // 2 + 1)
    valid_ping = json.dumps({"jsonrpc": "2.0", "id": 99, "method": "ping"})
    fake_stdin = io.StringIO(f"{oversized_ascii}\n{oversized_utf8}\n{valid_ping}\n")
    fake_stdout = io.StringIO()
    monkeypatch.setattr(sys, "stdin", fake_stdin)
    monkeypatch.setattr(sys, "stdout", fake_stdout)

    assert serve_mcp_stdio() == 0
    lines = [json.loads(line) for line in fake_stdout.getvalue().splitlines() if line.strip()]
    assert len(lines) == 3
    assert lines[0]["error"]["code"] == -32600
    assert lines[1]["error"]["code"] == -32600
    assert lines[2] == {"jsonrpc": "2.0", "id": 99, "result": {}}


def test_lsp_did_close_and_lru_eviction() -> None:
    lsp = PravopysLSPServer()
    assert isinstance(lsp.documents, OrderedDict)
    assert MAX_OPEN_DOCUMENTS == 256

    for idx in range(MAX_OPEN_DOCUMENTS):
        uri = f"file:///doc-{idx}.md"
        lsp.handle_message(
            {
                "jsonrpc": "2.0",
                "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": uri, "text": f"Текст {idx}."}},
            }
        )
    assert len(lsp.documents) == MAX_OPEN_DOCUMENTS

    # Touch doc-0 (didSave access), doc-1 (didChange), doc-2 (didOpen), doc-3 (hover)
    lsp.handle_message(
        {"jsonrpc": "2.0", "method": "textDocument/didSave", "params": {"textDocument": {"uri": "file:///doc-0.md"}}}
    )
    lsp.handle_message(
        {
            "jsonrpc": "2.0",
            "method": "textDocument/didChange",
            "params": {"textDocument": {"uri": "file:///doc-1.md"}, "contentChanges": [{"text": "Оновлений текст."}]},
        }
    )
    lsp.handle_message(
        {
            "jsonrpc": "2.0",
            "method": "textDocument/didOpen",
            "params": {"textDocument": {"uri": "file:///doc-2.md"}, "text": "Повторно відкритий."},
        }
    )
    lsp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "textDocument/hover",
            "params": {"textDocument": {"uri": "file:///doc-3.md"}, "position": {"line": 0, "character": 0}},
        }
    )

    # Opening 4 new docs evicts the 4 oldest untouched docs: doc-4..doc-7
    for extra in range(4):
        lsp.handle_message(
            {
                "jsonrpc": "2.0",
                "method": "textDocument/didOpen",
                "params": {"textDocument": {"uri": f"file:///extra-{extra}.md"}, "text": "Новий."},
            }
        )
    assert len(lsp.documents) == MAX_OPEN_DOCUMENTS
    for kept in ("file:///doc-0.md", "file:///doc-1.md", "file:///doc-2.md", "file:///doc-3.md"):
        assert kept in lsp.documents
    for evicted in ("file:///doc-4.md", "file:///doc-5.md", "file:///doc-6.md", "file:///doc-7.md"):
        assert evicted not in lsp.documents

    # didClose removes document and is idempotent
    close_out = lsp.handle_message(
        {"jsonrpc": "2.0", "method": "textDocument/didClose", "params": {"textDocument": {"uri": "file:///doc-0.md"}}}
    )
    assert close_out == []
    assert "file:///doc-0.md" not in lsp.documents
    assert (
        lsp.handle_message(
            {
                "jsonrpc": "2.0",
                "method": "textDocument/didClose",
                "params": {"textDocument": {"uri": "file:///missing.md"}},
            }
        )
        == []
    )
