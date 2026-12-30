"""Nachgebildetes scanimage fuer die Scan-Tests (kein Geraet, kein Netz)."""

from __future__ import annotations

import io

import scanner


class FakeProc:
    """Popen-Ersatz: liefert vorgegebene stderr-Zeilen und einen Exit-Code."""

    def __init__(self, cmd, stderr_lines, returncode):
        self.cmd = cmd
        self.stderr = io.StringIO("".join(line + "\n" for line in stderr_lines))
        self.returncode = returncode
        self.pid = 0

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode


def install(monkeypatch, tmp_path, script):
    """`script(cmd)` -> (stderr_lines, returncode); liefert die Liste der Aufrufe.

    Zusaetzlich: kein Warten, kein Aufwecken, Geraet immer "Idle".
    """
    calls: list = []

    def popen(cmd, **kwargs):
        calls.append(cmd)
        lines, code = script(cmd)
        return FakeProc(cmd, lines, code)

    monkeypatch.setenv("ABZUG_DEBUG_LOG", str(tmp_path / "last-scan.log"))
    monkeypatch.setattr(scanner, "scanimage", lambda: "scanimage")
    monkeypatch.setattr(scanner.subprocess, "Popen", popen)
    monkeypatch.setattr(scanner, "ensure_ready", lambda *a, **k: None)
    monkeypatch.setattr(scanner, "clear_stale_jobs", lambda: 0)
    monkeypatch.setattr(
        scanner, "state", lambda: {"reachable": True, "state": "Idle", "adf": None, "jobs": 0}
    )
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    # Faehigkeiten unbekannt, solange ein Test nichts anderes vorgibt.
    monkeypatch.setattr(scanner, "_escl_sources", lambda base, timeout: None)
    monkeypatch.setattr(scanner, "_sane_sources", lambda dev, timeout=40: None)
    return calls


def device_of(cmd) -> str:
    return cmd[cmd.index("-d") + 1]


def source_of(cmd) -> str:
    return cmd[cmd.index("--source") + 1]
