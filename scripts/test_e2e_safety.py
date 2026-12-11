"""Synthetic security checks for recorder artefacts and cache isolation."""

import importlib.util
import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path


def load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent / file)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RecorderSafetyTests(unittest.TestCase):
    def test_trace_scrub_removes_credentials_and_response_blobs(self):
        # #given synthetic trace credentials and a private response payload
        scrubber = load("scrubber", "e2e-scrub-trace.py")
        with tempfile.TemporaryDirectory() as directory:
            source, target = Path(directory) / "raw.zip", Path(directory) / "clean.zip"
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr(
                    "0.trace",
                    json.dumps(
                        {
                            "params": {
                                "message": "URL https://person:PRIVATE@example.com/page?token=PRIVATE#PRIVATE",
                                "headers": [{"name": "cookie", "value": "PRIVATE"}],
                                "postData": "PRIVATE",
                            }
                        }
                    ),
                )
                archive.writestr(
                    "0.network",
                    json.dumps(
                        {
                            "response": {
                                "content": {"text": "PRIVATE", "_sha1": "private-blob"}
                            }
                        }
                    ),
                )
                archive.writestr("resources/private-blob", "PRIVATE")
            # #when retaining a sanitised trace
            scrubber.scrub(source, target)
            with zipfile.ZipFile(target) as archive:
                saved = "".join(
                    archive.read(name).decode() for name in archive.namelist()
                )
                # #then no credential or raw body remains
                self.assertNotIn("PRIVATE", saved)
                self.assertNotIn("resources/private-blob", archive.namelist())

    def test_prepare_copies_market_evidence_without_private_tables_or_source_writes(
        self,
    ):
        # #given a synthetic source with a private strategy
        sandbox = load("sandbox", "e2e-sandbox.py")
        with tempfile.TemporaryDirectory() as directory:
            source, target = (
                Path(directory) / "source.sqlite",
                Path(directory) / "test.sqlite",
            )
            db = sqlite3.connect(source)
            db.executescript(
                "CREATE TABLE pools(pool_id TEXT PRIMARY KEY, network TEXT, address TEXT, fetched_at INTEGER); INSERT INTO pools VALUES ('synthetic-pool', 'solana', 'synthetic-pool', 1); CREATE TABLE saved_strategies(id TEXT); INSERT INTO saved_strategies VALUES ('PRIVATE');"
            )
            db.close()
            before = source.read_bytes()
            # #when preparing the isolated database
            sandbox.prepare(target, source)
            copied = sqlite3.connect(target)
            # #then private records never migrate and the original is unchanged
            self.assertEqual(
                copied.execute("SELECT count(*) FROM saved_strategies").fetchone()[0], 0
            )
            self.assertEqual(
                copied.execute("SELECT pool_id FROM pools").fetchone()[0],
                "synthetic-pool",
            )
            self.assertEqual(source.read_bytes(), before)
            copied.close()


if __name__ == "__main__":
    unittest.main()
