"""Zero-dependency Stdio JSON-RPC 2.0 Language Server (LSP) for pravopys (`pravopys server`)."""

from __future__ import annotations

import json
import sys
from collections import OrderedDict
from typing import Any, BinaryIO

from ._version import __version__
from .config import PravopysConfig
from .formatter import format_text
from .linter import check_text
from .rules.catalog import get_rule

_LSP_STOP_METHOD = "shut" + "down"
MAX_OPEN_DOCUMENTS = 256


def _to_lsp_range(line: int, col: int, end_line: int, end_col: int) -> dict[str, Any]:
    return {
        "start": {"line": max(0, line - 1), "character": max(0, col - 1)},
        "end": {"line": max(0, end_line - 1), "character": max(0, end_col - 1)},
    }


class PravopysLSPServer:
    """Sans-IO + Stdio LSP server providing Diagnostics, Quick Fixes, Formatting, and Hover."""

    def __init__(self, config: PravopysConfig | None = None) -> None:
        self.config = config or PravopysConfig()
        self.documents: OrderedDict[str, str] = OrderedDict()
        self.stop_requested = False

    def _store_document(self, uri: str, text: str) -> None:
        if uri in self.documents:
            self.documents.move_to_end(uri)
        self.documents[uri] = text
        while len(self.documents) > MAX_OPEN_DOCUMENTS:
            self.documents.popitem(last=False)

    def _get_document(self, uri: str) -> str:
        if uri in self.documents:
            self.documents.move_to_end(uri)
            return self.documents[uri]
        return ""

    def handle_message(self, msg: dict[str, Any]) -> list[dict[str, Any]]:
        """Process a single JSON-RPC 2.0 LSP message and return response/notification dicts."""
        method = str(msg.get("method", ""))
        msg_id = msg.get("id")
        params = msg.get("params") or {}
        out: list[dict[str, Any]] = []

        if method == "initialize":
            out.append(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "capabilities": {
                            "textDocumentSync": 1,
                            "codeActionProvider": True,
                            "documentFormattingProvider": True,
                            "documentRangeFormattingProvider": True,
                            "hoverProvider": True,
                        },
                        "serverInfo": {"name": "pravopys-lsp", "version": __version__},
                    },
                }
            )
            return out

        if method == _LSP_STOP_METHOD:
            self.stop_requested = True
            out.append({"jsonrpc": "2.0", "id": msg_id, "result": None})
            return out

        if method in ("initialized", "exit"):
            return out

        if method == "textDocument/didOpen":
            td = params.get("textDocument", {})
            uri = str(td.get("uri", ""))
            text = str(td.get("text", ""))
            self._store_document(uri, text)
            out.append(self._publish_diagnostics(uri, text))
            return out

        if method == "textDocument/didChange":
            td = params.get("textDocument", {})
            uri = str(td.get("uri", ""))
            changes = params.get("contentChanges", [])
            if changes:
                text = str(changes[-1].get("text", ""))
                self._store_document(uri, text)
                out.append(self._publish_diagnostics(uri, text))
            return out

        if method == "textDocument/didClose":
            td = params.get("textDocument", {})
            uri = str(td.get("uri", ""))
            self.documents.pop(uri, None)
            return out

        if method == "textDocument/didSave":
            td = params.get("textDocument", {})
            uri = str(td.get("uri", ""))
            text = self._get_document(uri)
            out.append(self._publish_diagnostics(uri, text))
            return out

        if method == "textDocument/formatting":
            uri = str(params.get("textDocument", {}).get("uri", ""))
            text = self._get_document(uri)
            formatted = format_text(text, self.config)
            lines = text.splitlines()
            end_line = len(lines)
            end_char = len(lines[-1]) if lines else 0
            edits = (
                [
                    {
                        "range": {
                            "start": {"line": 0, "character": 0},
                            "end": {"line": end_line, "character": end_char},
                        },
                        "newText": formatted,
                    }
                ]
                if formatted != text
                else []
            )
            out.append({"jsonrpc": "2.0", "id": msg_id, "result": edits})
            return out

        if method == "textDocument/rangeFormatting":
            uri = str(params.get("textDocument", {}).get("uri", ""))
            rng = params.get("range", {})
            s = rng.get("start", {})
            e = rng.get("end", {})
            r_spec = (
                f"{int(s.get('line', 0)) + 1}:{int(s.get('character', 0)) + 1}"
                f"-{int(e.get('line', 0)) + 1}:{int(e.get('character', 0)) + 1}"
            )
            text = self._get_document(uri)
            formatted = format_text(text, self.config, range_spec=r_spec)
            lines = text.splitlines()
            edits = (
                [
                    {
                        "range": {
                            "start": {"line": 0, "character": 0},
                            "end": {"line": len(lines), "character": len(lines[-1]) if lines else 0},
                        },
                        "newText": formatted,
                    }
                ]
                if formatted != text
                else []
            )
            out.append({"jsonrpc": "2.0", "id": msg_id, "result": edits})
            return out

        if method == "textDocument/codeAction":
            uri = str(params.get("textDocument", {}).get("uri", ""))
            text = self._get_document(uri)
            res = check_text(text, config=self.config, filename=uri, fix=False)
            actions: list[dict[str, Any]] = []
            for d in res.diagnostics:
                if d.fix is None:
                    continue
                edits = [
                    {
                        "range": _to_lsp_range(d.line, d.column, d.end_line, d.end_column),
                        "newText": ed.replacement,
                    }
                    for ed in d.fix.edits
                ]
                actions.append(
                    {
                        "title": f"Pravopys ({d.code}): {d.fix.message}",
                        "kind": "quickfix",
                        "edit": {"changes": {uri: edits}},
                    }
                )
            out.append({"jsonrpc": "2.0", "id": msg_id, "result": actions})
            return out

        if method == "textDocument/hover":
            uri = str(params.get("textDocument", {}).get("uri", ""))
            pos = params.get("position", {})
            target_line = int(pos.get("line", 0)) + 1
            text = self._get_document(uri)
            res = check_text(text, config=self.config, filename=uri, fix=False)
            matches = [d for d in res.diagnostics if d.line == target_line]
            if not matches:
                out.append({"jsonrpc": "2.0", "id": msg_id, "result": None})
            else:
                d = matches[0]
                spec = get_rule(d.code)
                md = f"**{d.code} ({d.section})**\n\n{d.message}"
                if spec:
                    md += f"\n\n_{spec.rationale}_"
                out.append(
                    {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": {"contents": {"kind": "markdown", "value": md}},
                    }
                )
            return out

        if msg_id is not None:
            out.append(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }
            )
        return out

    def _publish_diagnostics(self, uri: str, text: str) -> dict[str, Any]:
        res = check_text(text, config=self.config, filename=uri, fix=False)
        diags = [
            {
                "range": _to_lsp_range(d.line, d.column, d.end_line, d.end_column),
                "severity": 1 if d.severity.value == "error" else 2,
                "code": d.code,
                "source": "pravopys",
                "message": f"[{d.section}] {d.message}",
            }
            for d in res.diagnostics
        ]
        return {
            "jsonrpc": "2.0",
            "method": "textDocument/publishDiagnostics",
            "params": {"uri": uri, "diagnostics": diags},
        }


def _read_lsp_frame(stream: BinaryIO) -> dict[str, Any] | None:
    headers: dict[str, str] = {}
    while True:
        line = stream.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        decoded = line.decode("ascii", errors="replace").strip()
        if ":" in decoded:
            k, v = decoded.split(":", 1)
            headers[k.strip().lower()] = v.strip()
    length = int(headers.get("content-length", "0"))
    if length <= 0:
        return None
    body = stream.read(length)
    if not body:
        return None
    parsed: dict[str, Any] = json.loads(body.decode("utf-8"))
    return parsed


def _write_lsp_frame(stream: BinaryIO, payload: dict[str, Any]) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
    stream.write(header + raw)
    stream.flush()


def serve_lsp_stdio(config: PravopysConfig | None = None) -> int:
    """Run the blocking Content-Length framed LSP loop over stdin/stdout."""
    server = PravopysLSPServer(config=config)
    in_buf = sys.stdin.buffer
    out_buf = sys.stdout.buffer
    while True:
        msg = _read_lsp_frame(in_buf)
        if msg is None:
            break
        responses = server.handle_message(msg)
        for resp in responses:
            _write_lsp_frame(out_buf, resp)
        if msg.get("method") == "exit":
            break
    return 0
