"""Persistent allocator tests using real SQLite and concurrent CLI processes."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_numbers as numbers


class BuildNumberTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.db = self.root / "protected/build-numbers.sqlite3"
        self.key = "android:com.example.app"

    def test_seed_increment_restart_and_failure_gaps(self):
        numbers.initialize(self.db, self.key, 126)
        self.assertEqual(numbers.reserve(self.db, self.key, "job-a/1"), 127)
        # The consumer may fail after this reservation; no rollback/release API exists.
        self.assertEqual(numbers.reserve(self.db, self.key, "job-b/1"), 128)
        output = subprocess.check_output([sys.executable, "-B", numbers.__file__, "reserve", "--db", str(self.db), "--key", self.key, "--run-id", "job-a/2"], text=True)
        self.assertEqual(output.strip(), "129")
        self.assertEqual(numbers.status(self.db, self.key)["last_used"], 129)
        if os.name == "posix":
            self.assertEqual(self.db.stat().st_mode & 0o777, 0o600)
            self.assertEqual(self.db.parent.stat().st_mode & 0o777, 0o700)

    def test_idempotency_and_independent_identities(self):
        numbers.initialize(self.db, self.key, 10)
        self.assertEqual(numbers.reserve(self.db, self.key, "same-run"), 11)
        self.assertEqual(numbers.reserve(self.db, self.key, "same-run"), 11)
        for key in ("ios:com.example.app", "android:com.example.app.staging", "web:https://example.test/app.git#apps/mobile"):
            numbers.initialize(self.db, key, 0)
            self.assertEqual(numbers.reserve(self.db, key, "same-run"), 1)
        with sqlite3.connect(self.db) as connection:
            row = connection.execute("SELECT run_id,number,reserved_at FROM reservations WHERE key=?", (self.key,)).fetchone()
        self.assertEqual(row[:2], ("same-run", 11))
        self.assertTrue(row[2].endswith("+00:00"))

    def test_seed_cannot_decrease_and_can_raise(self):
        numbers.initialize(self.db, self.key, 20)
        numbers.initialize(self.db, self.key, 3)
        self.assertEqual(numbers.reserve(self.db, self.key, "run-1"), 21)
        numbers.initialize(self.db, self.key, 30)
        self.assertEqual(numbers.reserve(self.db, self.key, "run-2"), 31)
        self.assertEqual(numbers.reserve(self.db, self.key, "run-1"), 21)

    def test_concurrent_jobs_share_sequence(self):
        numbers.initialize(self.db, self.key, 100)
        commands = [[sys.executable, "-B", numbers.__file__, "reserve", "--db", str(self.db), "--key", self.key, "--run-id", f"job-{index}/1"] for index in range(12)]
        processes = [subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for command in commands]
        self.addCleanup(lambda: [p.kill() for p in processes if p.poll() is None])
        allocated = []
        for process in processes:
            out, err = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 0, err)
            allocated.append(int(out))
        self.assertEqual(sorted(allocated), list(range(101, 113)))
        self.assertEqual(numbers.status(self.db, self.key)["last_used"], 112)

    def test_concurrent_retries_reserve_only_once(self):
        numbers.initialize(self.db, self.key, 40)
        command = [sys.executable, "-B", numbers.__file__, "reserve", "--db", str(self.db), "--key", self.key, "--run-id", "same-run"]
        processes = [subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(6)]
        self.addCleanup(lambda: [p.kill() for p in processes if p.poll() is None])
        for process in processes:
            out, err = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 0, err)
            self.assertEqual(out.strip(), "41")
        self.assertEqual(numbers.status(self.db, self.key)["last_used"], 41)

    def test_missing_corrupt_unknown_and_exhausted_fail_closed(self):
        with self.assertRaises(ValueError):
            numbers.reserve(self.db, self.key, "run")
        self.assertFalse(self.db.exists())
        numbers.initialize(self.db, self.key, numbers.MAX_NUMBER - 1)
        self.assertEqual(numbers.reserve(self.db, self.key, "last"), numbers.MAX_NUMBER)
        with self.assertRaises(ValueError):
            numbers.reserve(self.db, self.key, "next")
        self.assertEqual(numbers.reserve(self.db, self.key, "last"), numbers.MAX_NUMBER)
        with self.assertRaises(ValueError):
            numbers.reserve(self.db, "ios:com.example.app", "run")
        corrupt = self.root / "corrupt.sqlite3"
        corrupt.write_bytes(b"corrupt data")
        with self.assertRaises(ValueError):
            numbers.reserve(corrupt, self.key, "run")
        self.assertEqual(corrupt.read_bytes(), b"corrupt data")
        unrelated = self.root / "other.sqlite3"
        with sqlite3.connect(unrelated) as connection:
            connection.execute("CREATE TABLE unrelated(value TEXT)")
        with self.assertRaises(ValueError):
            numbers.initialize(unrelated, self.key, 0)

    def test_invalid_inputs_and_cli_status(self):
        for key in ("", "android:", "other:app", "android:app\n", " android:app"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                numbers.initialize(self.db, key, 0)
        for value in (-1, numbers.MAX_NUMBER + 1, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                numbers.initialize(self.db, self.key, value)
        with self.assertRaises(ValueError):
            numbers.initialize(Path("relative.sqlite3"), self.key, 0)
        numbers.initialize(self.db, self.key, 0)
        for run_id in ("", "run\n", " run"):
            with self.subTest(run_id=run_id), self.assertRaises(ValueError):
                numbers.reserve(self.db, self.key, run_id)
        output = subprocess.check_output([sys.executable, "-B", numbers.__file__, "status", "--db", str(self.db), "--key", self.key], text=True)
        self.assertEqual(json.loads(output), {"key": self.key, "last_used": 0})


if __name__ == "__main__":
    unittest.main()
