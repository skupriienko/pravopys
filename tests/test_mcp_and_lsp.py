"""Tests for 12-tool MCP server, LSP server, FSM fuzzer, and VUE Canon."""

from __future__ import annotations

from pravopys import check_text, fuzz_pravopys_fsm, preset_defaults, run_pravopys_chain
from pravopys.lsp_server import PravopysLSPServer
from pravopys.mcp_server import MCP_TOOLS, PravopysMCPServer


def test_mcp_server_12_tools_and_protocol() -> None:
    srv = PravopysMCPServer()
    init_resp = srv.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}})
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
    assert lsp.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})[0]["result"]["capabilities"]["hoverProvider"] is True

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

    actions = lsp.handle_message({"jsonrpc": "2.0", "id": 2, "method": "textDocument/codeAction", "params": {"textDocument": {"uri": uri}}})
    assert len(actions[0]["result"]) >= 1

    hover = lsp.handle_message({"jsonrpc": "2.0", "id": 3, "method": "textDocument/hover", "params": {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 5}}})
    assert "LOAN126" in hover[0]["result"]["contents"]["value"]


def test_vue_canon_and_fsm_wire_bypass() -> None:
    vue_text = "Борзна — місто. На сьогодні видатний проект [1] описано у травні місяці. К. : Наукова думка, 2020. Див. Вікіпедія."
    res = check_text(vue_text, config=preset_defaults("vue-manuscript"))
    codes = {d.code for d in res.diagnostics}
    assert {"VUE001", "VUE002", "VUE003", "VUE004", "VUE005", "VUE006", "LOAN126"}.issubset(codes)
    # [1] citation must remain untouched
    fixed = check_text(vue_text, config=preset_defaults("vue-manuscript"), fix=True).fixed_text or ""
    assert "[1]" in fixed
    assert "Київ : Наукова думка" in fixed

    # Wire bypass
    wire = '~= QLOOM/2.0 id="x" tier=L0 state=IDLE epoch=1\n'
    chain_wire = run_pravopys_chain(wire)
    assert chain_wire["bypassed"] is True
    assert chain_wire["polished_text"] == wire

    # FSM fuzzer
    assert fuzz_pravopys_fsm(trials=256)["passed"] is True
