"""Exercise publication ordering and uncertain outcomes with real SQLite."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_numbers
import publication_state as publishing


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name).resolve() / "state/counters.sqlite3"
        self.key = "android:com.example.app"
        build_numbers.initialize(self.db, self.key, 126)
        publishing.initialize(self.db, self.key, 126)
        self.old = build_numbers.reserve(self.db, self.key, "old-run")
        self.new = build_numbers.reserve(self.db, self.key, "new-run")

    def test_newer_completed_blocks_older_and_finish_is_idempotent(self):
        publishing.begin(self.db, self.key, "new-run", self.new)
        state = publishing.finish(self.db, self.key, "new-run", self.new)
        self.assertEqual(state["last_published"], 128)
        self.assertIsNone(state["pending"])
        self.assertEqual(publishing.finish(self.db, self.key, "new-run", self.new), state)
        with self.assertRaisesRegex(ValueError, "greater than"):
            publishing.begin(self.db, self.key, "old-run", self.old)
        publishing.initialize(self.db, self.key, 100)
        self.assertEqual(publishing.status(self.db, self.key)["last_published"], 128)

    def test_pending_blocks_newer_and_same_run_after_restart(self):
        publishing.begin(self.db, self.key, "old-run", self.old)
        for run_id, number in (("new-run", self.new), ("old-run", self.old)):
            with self.subTest(run_id=run_id), self.assertRaisesRegex(ValueError, "uncertain/pending"):
                publishing.begin(self.db, self.key, run_id, number)
        output = subprocess.check_output([sys.executable, "-B", publishing.__file__, "status", "--db", str(self.db), "--key", self.key], text=True)
        self.assertEqual(json.loads(output)["pending"]["number"], 127)
        with self.assertRaises(ValueError):
            publishing.initialize(self.db, self.key, 128)
        self.assertEqual(publishing.status(self.db, self.key)["pending"]["run_id"], "old-run")

    def test_operator_resolution_preserves_audit_and_floor(self):
        publishing.begin(self.db, self.key, "old-run", self.old)
        resolved = publishing.resolve(self.db, self.key, "old-run", self.old, "not-published")
        self.assertEqual(resolved["last_published"], 126)
        self.assertIsNone(resolved["pending"])
        # A confirmed non-upload can be retried using its existing artifact/reservation.
        publishing.begin(self.db, self.key, "old-run", self.old)
        resolved = publishing.resolve(self.db, self.key, "old-run", self.old, "published")
        self.assertEqual(resolved["last_published"], 127)
        publishing.begin(self.db, self.key, "new-run", self.new)
        # Delayed duplicate finish for an old successful call cannot release the new pending slot.
        self.assertEqual(publishing.finish(self.db, self.key, "old-run", self.old)["pending"]["number"], 128)
        publishing.finish(self.db, self.key, "new-run", self.new)
        with sqlite3.connect(self.db) as connection:
            audit = connection.execute("SELECT number,outcome,resolved_at FROM publication_attempts ORDER BY id").fetchall()
        self.assertEqual([(row[0], row[1]) for row in audit], [(127, "not-published"), (127, "published"), (128, "published")])
        self.assertTrue(all(row[2].endswith("+00:00") for row in audit))

    def test_wrong_run_number_unseeded_and_missing_database_fail(self):
        for run_id, number in (("unknown", 127), ("old-run", 128)):
            with self.subTest(run_id=run_id), self.assertRaises(ValueError):
                publishing.begin(self.db, self.key, run_id, number)
        publishing.begin(self.db, self.key, "old-run", 127)
        for operation in (publishing.finish, lambda db, key, run, number: publishing.resolve(db, key, run, number, "not-published")):
            for run_id, number in (("new-run", 127), ("old-run", 128)):
                with self.assertRaises(ValueError):
                    operation(self.db, self.key, run_id, number)
        self.assertEqual(publishing.status(self.db, self.key)["pending"]["number"], 127)
        unseeded = "ios:com.example.app"
        build_numbers.initialize(self.db, unseeded, 0)
        number = build_numbers.reserve(self.db, unseeded, "ios-run")
        with self.assertRaises(ValueError):
            publishing.begin(self.db, unseeded, "ios-run", number)
        with self.assertRaises(ValueError):
            publishing.initialize(self.db, unseeded, 2)
        missing = self.db.parent / "missing.sqlite3"
        with self.assertRaises(ValueError):
            publishing.initialize(missing, self.key, 0)
        self.assertFalse(missing.exists())
        empty = self.db.parent / "allocator-only.sqlite3"
        build_numbers.initialize(empty, self.key, 0)
        with self.assertRaises(ValueError):
            publishing.begin(empty, self.key, "run", 1)
        with sqlite3.connect(empty) as connection:
            self.assertFalse(connection.execute("SELECT name FROM sqlite_master WHERE name LIKE 'publication_%'").fetchall())

    def test_concurrent_begin_allows_exactly_one_pending(self):
        base = [sys.executable, "-B", publishing.__file__, "begin", "--db", str(self.db), "--key", self.key]
        processes = [subprocess.Popen(base + ["--run-id", run_id, "--number", str(number)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for run_id, number in (("old-run", self.old), ("new-run", self.new))]
        self.addCleanup(lambda: [p.kill() for p in processes if p.poll() is None])
        results = [process.communicate(timeout=30) for process in processes]
        self.assertEqual(sorted(process.returncode for process in processes), [0, 1], results)
        state = publishing.status(self.db, self.key)
        self.assertIn(state["pending"]["number"], (127, 128))
        with sqlite3.connect(self.db) as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM publication_attempts").fetchone()[0], 1)

    def test_initialization_and_input_validation(self):
        with self.assertRaises(ValueError):
            publishing.initialize(self.db, "ios:missing", 0)
        with self.assertRaises(ValueError):
            publishing.initialize(self.db, self.key, 129)
        for key in ("web:app", "", "android:", "android:app\n"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                publishing.status(self.db, key)
        for value in (0, -1, True, build_numbers.MAX_NUMBER + 1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                publishing.begin(self.db, self.key, "old-run", value)
        publishing.begin(self.db, self.key, "old-run", 127)
        with self.assertRaises(ValueError):
            publishing.resolve(self.db, self.key, "old-run", 127, "unknown")
        self.assertEqual(build_numbers.status(self.db, self.key)["last_used"], 128)


if __name__ == "__main__":
    unittest.main()
