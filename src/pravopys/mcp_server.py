"""Zero-dependency 12-tool Stdio JSON-RPC 2.0 MCP Server for pravopys (`pravopys mcp`)."""

from __future__ import annotations

import json
import sys
import time
from typing import Any

from ._version import __version__
from .config import export_json_schema, preset_defaults
from .data import get_section_map, lookup_index
from .formatter import format_text
from .fsm import fuzz_pravopys_fsm
from .linter import check_text
from .pipeline import run_pravopys_chain
from .rules.catalog import PREFIX_DESCRIPTIONS, get_rule, list_rules
from .rust_bridge import is_rust_available, scan_text_fast
from .svg import render_scorecard_svg

SUPPORTED_PROTOCOL_VERSIONS = ("2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
MAX_MCP_LINE_BYTES = 4_194_304

MCP_TOOLS: tuple[dict[str, Any], ...] = (
    {
        "name": "pravopys_check",
        "description": "Lint Ukrainian text against SDM-2026 (§§ 1-168) and optional encyclopedic canon.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "profile": {"type": "string", "default": "general"},
                "variant_policy": {"type": "string", "default": "preserve"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "pravopys_fix",
        "description": "Apply deterministic safe (or unsafe) orthographic fixes to Ukrainian text.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "profile": {"type": "string", "default": "general"},
                "unsafe_fixes": {"type": "boolean", "default": False},
            },
            "required": ["text"],
        },
    },
    {
        "name": "pravopys_format",
        "description": "Idempotently format guillemets, dashes, apostrophes, spaces, and non-breaking spaces.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "profile": {"type": "string", "default": "general"},
                "range": {"type": "string"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "pravopys_chain",
        "description": "Run the full 6-stage orthographic pipeline (wire gate -> fix -> format -> lint -> FSM -> SHA-256 receipt).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "profile": {"type": "string", "default": "general"},
                "unsafe_fixes": {"type": "boolean", "default": False},
            },
            "required": ["text"],
        },
    },
    {
        "name": "pravopys_rule",
        "description": "Inspect full normative documentation and examples for a specific rule code (e.g. LOAN126, CMP036).",
        "inputSchema": {
            "type": "object",
            "properties": {"code": {"type": "string"}},
            "required": ["code"],
        },
    },
    {
        "name": "pravopys_rules_catalog",
        "description": "List all 16 rule prefixes and registered rules (filterable by prefix or profile).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prefix": {"type": "string"},
                "profile": {"type": "string"},
            },
        },
    },
    {
        "name": "pravopys_lookup_index",
        "description": "Search the compiled 8,545-entry SDM-2026 Покажчик orthographic word index.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 15},
            },
            "required": ["query"],
        },
    },
    {
        "name": "pravopys_explain_section",
        "description": "Retrieve the normative summary and metadata for any SDM-2026 section (§ 1..168).",
        "inputSchema": {
            "type": "object",
            "properties": {"section": {"type": "integer", "minimum": 1, "maximum": 168}},
            "required": ["section"],
        },
    },
    {
        "name": "pravopys_fsm",
        "description": "Run the 7-Law Orthographic FSM and stochastic path fuzzer.",
        "inputSchema": {
            "type": "object",
            "properties": {"trials": {"type": "integer", "default": 256}},
        },
    },
    {
        "name": "pravopys_config",
        "description": "Return resolved defaults for a profile or export the TOML JSON Schema.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "profile": {"type": "string", "default": "general"},
                "schema": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "pravopys_scorecard_svg",
        "description": "Render an SVG scorecard summarizing orthographic quality for a Ukrainian text.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "profile": {"type": "string", "default": "general"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "pravopys_benchmark",
        "description": "Benchmark Pure Safe Rust (#![forbid(unsafe_code)]) scanner vs pure-Python fallback latency.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "iterations": {"type": "integer", "default": 200},
            },
        },
    },
)


def call_mcp_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Execute one of the 12 pravopys MCP tools."""
    if name == "pravopys_check":
        text = str(arguments.get("text", ""))
        profile = str(arguments.get("profile", "general"))
        cfg = preset_defaults(profile)
        res = check_text(text, config=cfg, fix=False)
        return res.to_dict()

    if name == "pravopys_fix":
        text = str(arguments.get("text", ""))
        profile = str(arguments.get("profile", "general"))
        aggressive = bool(arguments.get("unsafe_fixes", False))
        cfg = preset_defaults(profile)
        res = check_text(text, config=cfg, fix=True, unsafe_fixes=aggressive)
        out = res.to_dict()
        out["fixed_text"] = res.fixed_text
        return out

    if name == "pravopys_format":
        text = str(arguments.get("text", ""))
        profile = str(arguments.get("profile", "general"))
        rng = arguments.get("range")
        cfg = preset_defaults(profile)
        formatted = format_text(text, cfg, range_spec=str(rng) if rng else None)
        return {"formatted_text": formatted, "changed": formatted != text, "profile": profile}

    if name == "pravopys_chain":
        text = str(arguments.get("text", ""))
        profile = str(arguments.get("profile", "general"))
        aggressive = bool(arguments.get("unsafe_fixes", False))
        return run_pravopys_chain(text, profile=profile, apply_unsafe_fixes=aggressive)

    if name == "pravopys_rule":
        code = str(arguments.get("code", ""))
        spec = get_rule(code)
        if spec is None:
            return {"error": f"Unknown rule code: {code}"}
        return spec.to_dict()

    if name == "pravopys_rules_catalog":
        prefix_arg = arguments.get("prefix")
        profile_arg = arguments.get("profile")
        rules = list_rules(
            prefix=str(prefix_arg) if prefix_arg else None,
            profile=str(profile_arg) if profile_arg else None,
        )
        return {
            "prefixes": PREFIX_DESCRIPTIONS,
            "total_rules": len(rules),
            "rules": [r.to_dict() for r in rules],
        }

    if name == "pravopys_lookup_index":
        q = str(arguments.get("query", ""))
        limit = int(arguments.get("limit", 15))
        hits = lookup_index(q, limit=limit)
        return {"query": q, "count": len(hits), "matches": hits}

    if name == "pravopys_explain_section":
        sec = int(arguments.get("section", 1))
        sec_map = get_section_map()
        if sec not in sec_map:
            return {"error": f"Section § {sec} not found (expected 1..168)."}
        return sec_map[sec]

    if name == "pravopys_fsm":
        trials = int(arguments.get("trials", 256))
        return fuzz_pravopys_fsm(trials=max(1, min(trials, 5000)))

    if name == "pravopys_config":
        if arguments.get("schema"):
            return export_json_schema()
        profile = str(arguments.get("profile", "general"))
        return preset_defaults(profile).to_dict()

    if name == "pravopys_scorecard_svg":
        text = str(arguments.get("text", ""))
        profile = str(arguments.get("profile", "general"))
        chain_res = run_pravopys_chain(text, profile=profile)
        return {"svg": render_scorecard_svg(chain_res), "score": chain_res["score"], "passed": chain_res["passed"]}

    if name == "pravopys_benchmark":
        iters = max(10, min(int(arguments.get("iterations", 200)), 5000))
        sample = "Цей проект об'єднує пів-Києва, 2010-2026 рр., веб-сайт і `code` [1]." * 10
        t0 = time.perf_counter()
        for _ in range(iters):
            scan_text_fast(sample, force_python=True)
        py_ms = (time.perf_counter() - t0) * 1000.0
        rust_ok = is_rust_available()
        rust_ms = None
        if rust_ok:
            t1 = time.perf_counter()
            for _ in range(iters):
                scan_text_fast(sample, force_python=False)
            rust_ms = (time.perf_counter() - t1) * 1000.0
        return {
            "iterations": iters,
            "rust_available": rust_ok,
            "python_total_ms": round(py_ms, 2),
            "rust_total_ms": round(rust_ms, 2) if rust_ms is not None else None,
            "speedup": round(py_ms / rust_ms, 2) if rust_ms and rust_ms > 0 else None,
        }

    raise ValueError(f"Unknown MCP tool: {name}")


class PravopysMCPServer:
    """Newline-delimited JSON-RPC 2.0 MCP Server."""

    def handle_request(self, req: dict[str, Any]) -> dict[str, Any] | None:
        method = str(req.get("method", ""))
        req_id = req.get("id")
        params = req.get("params") or {}

        if method.startswith("notifications/"):
            return None

        if method == "initialize":
            client_proto = str(params.get("protocolVersion", "2024-11-05"))
            proto = client_proto if client_proto in SUPPORTED_PROTOCOL_VERSIONS else SUPPORTED_PROTOCOL_VERSIONS[0]
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": proto,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "pravopys-mcp", "version": __version__},
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": list(MCP_TOOLS)}}

        if method == "tools/call":
            tool_name = str(params.get("name", ""))
            args = params.get("arguments") or {}
            try:
                result = call_mcp_tool(tool_name, args if isinstance(args, dict) else {})
                is_err = isinstance(result, dict) and "error" in result
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                        "isError": is_err,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps({"error": str(exc)}, ensure_ascii=False)}],
                        "isError": True,
                    },
                }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }


def _write_mcp_response(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def serve_mcp_stdio() -> int:
    """Serve JSON-RPC 2.0 MCP requests over stdin/stdout."""
    srv = PravopysMCPServer()
    while True:
        raw_line = sys.stdin.readline(MAX_MCP_LINE_BYTES + 3)
        if not raw_line:
            break
        oversized = not raw_line.endswith("\n") and len(raw_line) > MAX_MCP_LINE_BYTES + 2
        if oversized:
            while True:
                chunk = sys.stdin.readline(65536)
                if not chunk or chunk.endswith("\n"):
                    break
        raw_content = raw_line.rstrip("\r\n")
        if oversized or len(raw_content.encode("utf-8")) > MAX_MCP_LINE_BYTES:
            _write_mcp_response(
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {
                        "code": -32600,
                        "message": f"Request line exceeds maximum length of {MAX_MCP_LINE_BYTES} bytes",
                    },
                }
            )
            continue
        line = raw_content.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            _write_mcp_response({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}})
            continue
        out = srv.handle_request(req)
        if out is not None:
            _write_mcp_response(out)
    return 0
