"""Claim and certify tests for which the caller supplies complete input fingerprints."""

import json
import re
import threading
import time
from pathlib import Path
from uuid import uuid4

import pytest


class ProofSession:
    def __init__(self, rpc, execution, manifest, recheck):
        self.rpc = rpc
        self.execution = execution
        self.manifest = manifest
        self.recheck = recheck
        self.token = str(uuid4())
        self.claimed = set()
        self.reused = set()
        self.pending = {}
        self.lock = threading.Lock()
        self.stopped = threading.Event()
        self.thread = None
        self.failure = None

    @classmethod
    def from_file(cls, rpc, execution, path, recheck=None):
        try:
            manifest = json.loads(Path(path).read_text(encoding="utf-8"))
        except (ValueError, OSError) as error:
            raise pytest.UsageError(
                f"Cannot read Testmon proof manifest: {error}"
            ) from error
        if (
            not isinstance(manifest, dict)
            or any(
                not node
                or not isinstance(key, str)
                or not re.fullmatch(r"[0-9a-f]{64}", key)
                for node, key in manifest.items()
            )
            or len(set(manifest.values())) != len(manifest)
        ):
            raise pytest.UsageError(
                "Testmon proof manifest needs unique SHA-256 fingerprints per test"
            )
        return cls(rpc, execution, manifest, recheck)

    def select(self, ids):
        candidates = {
            self.manifest[node]: node for node in ids if node in self.manifest
        }
        if not candidates:
            return set()
        deadline = time.monotonic() + 3600
        refresh = [
            key
            for key, name in candidates.items()
            if self.recheck is None or name in self.recheck
        ]
        try:
            while True:
                result = self.rpc(
                    "claim_test_proofs",
                    self.execution,
                    self.token,
                    list(candidates),
                    refresh,
                )
                if not result["waiting"]:
                    self.claimed = set(result["claimed"])
                    self.reused = {candidates[key] for key in result["passed"]}
                    break
                if time.monotonic() >= deadline:
                    pytest.exit(
                        "Timed out waiting for another Testmon execution to prove the same inputs",
                        returncode=2,
                    )
                time.sleep(3)
        except Exception as error:
            pytest.exit(f"Could not claim Testmon proofs: {error}", returncode=2)
        if self.claimed:
            self.thread = threading.Thread(target=self._maintain, daemon=True)
            self.thread.start()
        return self.reused

    def _flush(self):
        if not self.pending:
            return
        count = self.rpc("report_test_proofs", self.execution, self.token, self.pending)
        if count != len(self.pending):
            raise RuntimeError("Testmon proof claims expired before reporting")
        self.claimed.difference_update(self.pending)
        self.pending.clear()

    def _maintain(self):
        while not self.stopped.wait(25):
            with self.lock:
                try:
                    self._flush()
                    if self.claimed and self.rpc(
                        "renew_test_proofs", self.execution, self.token
                    ) != len(self.claimed):
                        raise RuntimeError("Testmon proof claims expired")
                except Exception as error:
                    self.failure = error
                    return

    def report(self, node, phases):
        key = self.manifest.get(node)
        with self.lock:
            if self.failure is not None:
                pytest.exit(
                    f"Lost the Testmon proof claim: {self.failure}", returncode=2
                )
            if key not in self.claimed:
                return
            if any(report.failed for report in phases.values()):
                self.pending[key] = "failed"
            elif all(
                phase in phases
                and phases[phase].passed
                and not getattr(phases[phase], "wasxfail", False)
                for phase in ("setup", "call", "teardown")
            ):
                self.pending[key] = "passed"
            else:
                self.pending[key] = "skipped"
            if len(self.pending) >= 256:
                self._flush()

    def finish(self):
        if self.thread is None:
            return
        self.stopped.set()
        self.thread.join()
        with self.lock:
            if self.failure is not None:
                raise self.failure
            self._flush()
