"""Haengende Auftraege am Geraet loeschen: richtige Adresse."""

from __future__ import annotations

import scanner


class _Resp:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_clear_stale_jobs_uses_job_uri_once(monkeypatch):
    xml = (
        "<scan:ScannerStatus><scan:Jobs><scan:JobInfo>"
        "<pwg:JobUri>/eSCL/ScanJobs/42</pwg:JobUri>"
        "</scan:JobInfo></scan:Jobs></scan:ScannerStatus>"
    )
    seen: list = []

    def urlopen(req, timeout=None, context=None):
        seen.append((req.get_method(), req.full_url))
        return _Resp()

    monkeypatch.setattr(scanner, "_status_xml", lambda *a, **k: xml)
    monkeypatch.setattr(scanner.urllib.request, "urlopen", urlopen)
    scanner.set_device(url="https://192.0.2.10/eSCL/")
    try:
        assert scanner.clear_stale_jobs() == 1
    finally:
        scanner.set_device()
    assert seen == [("DELETE", "https://192.0.2.10/eSCL/ScanJobs/42")]
