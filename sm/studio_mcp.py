"""Minimal MCP client for Roblox Studio's built-in StudioMCP.exe (stdio JSON-RPC), so `run.py` can drive Studio
without a Claude session: run Luau, start/stop playtests, record video, save the place.

    with Studio() as s:
        sid = s.studio_id("scene.rbxl")
        s.luau(sid, "return 1 + 1")
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
from pathlib import Path


class StudioError(RuntimeError):
    pass


def _launcher() -> list[str]:
    bat = Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "mcp.bat"
    if not bat.exists():
        raise StudioError(f"{bat} not found: Roblox Studio's MCP isn't installed")
    return ["cmd.exe", "/c", str(bat)]


class Studio:
    def __init__(self, timeout: float = 120.0):
        self.timeout = timeout
        self._id = 0
        self._p: subprocess.Popen | None = None
        self._q: queue.Queue = queue.Queue()

    # -- plumbing ---------------------------------------------------------------------------------------------
    def __enter__(self) -> "Studio":
        self._p = subprocess.Popen(_launcher(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self._reader, daemon=True).start()
        self._request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                     "clientInfo": {"name": "story-machine", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return self

    def __exit__(self, *exc) -> None:
        if self._p:
            try:
                self._p.stdin.close()
                self._p.wait(timeout=5)
            except Exception:
                self._p.kill()
            self._p = None

    def _reader(self) -> None:
        for line in self._p.stdout:
            line = line.strip()
            if line:
                try:
                    self._q.put(json.loads(line))
                except json.JSONDecodeError:
                    pass
        self._q.put(None)

    def _send(self, msg: dict) -> None:
        self._p.stdin.write((json.dumps(msg) + "\n").encode())
        self._p.stdin.flush()

    def _request(self, method: str, params: dict, timeout: float | None = None) -> dict:
        self._id += 1
        rid = self._id
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        while True:
            try:
                msg = self._q.get(timeout=timeout or self.timeout)
            except queue.Empty:
                raise StudioError(f"Studio MCP: no answer to {method} in {timeout or self.timeout:.0f} s") from None
            if msg is None:
                raise StudioError("Studio MCP closed the connection")
            if msg.get("id") != rid:
                continue                                    # notifications / stale answers
            if "error" in msg:
                raise StudioError(f"Studio MCP {method}: {msg['error'].get('message', msg['error'])}")
            return msg.get("result", {})

    def call(self, tool: str, args: dict, timeout: float | None = None) -> str:
        """Call a tool; returns its text output (raises on tool errors)."""
        res = self._request("tools/call", {"name": tool, "arguments": args}, timeout)
        text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        if res.get("isError"):
            raise StudioError(f"{tool}: {text}")
        return text

    # -- tools ------------------------------------------------------------------------------------------------
    def studios(self) -> list[dict]:
        return json.loads(self.call("list_roblox_studios", {})).get("studios", [])

    def studio_id(self, place_file: str) -> str:
        """The open Studio whose place file is `place_file` (basename)."""
        all_ = self.studios()
        found = [s for s in all_ if s.get("file") == place_file]
        if not found:
            open_ = [s.get("file") or s.get("name") for s in all_]
            raise StudioError(f"no Studio has {place_file} open (open: {open_}); open the story's place in Studio first")
        return found[0]["id"]

    def luau(self, sid: str, code: str, dm: str = "Edit", timeout: float | None = None) -> str:
        return self.call("execute_luau", {"studio_id": sid, "code": code, "datamodel_type": dm}, timeout)

    def play(self, sid: str, on: bool) -> str:
        return self.call("start_stop_play", {"studio_id": sid, "is_start": on})

    def record(self, sid: str, on: bool) -> str:
        return self.call("video_capture", {"studio_id": sid, "datamodel_type": "Client", "is_start": on})

    def save(self, sid: str) -> str:
        return self.call("save_place", {"studio_id": sid})


if __name__ == "__main__":
    with Studio() as s:
        print(json.dumps(s.studios(), indent=1))
