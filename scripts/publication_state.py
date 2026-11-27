#!/usr/bin/env python3
"""Persist native publishing order and uncertain outcomes in the counter database."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import sqlite3
import sys

import build_numbers


def native_key(value):
    build_numbers.identity(value, "Counter key")
    if value.split(":", 1)[0] not in ("android", "ios"):
        raise ValueError("Publication key must identify an android or ios app.")
    return value


def number_value(value, zero=False):
    if type(value) is not int or not (0 if zero else 1) <= value <= build_numbers.MAX_NUMBER:
        raise ValueError("Publication number must be a valid app build number.")
    return value


@contextmanager
def transaction(database):
    connection = None
    try:
        connection = build_numbers.connect(build_numbers.database_path(database))
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN IMMEDIATE")
        build_numbers.check_schema(connection)
        yield connection
        connection.commit()
    except sqlite3.Error as error:
        raise ValueError("Cannot access publication state; initialize the stream or verify database health and permissions.") from error
    finally:
        if connection is not None:
            connection.close()


def stream(connection, key):
    row = connection.execute("SELECT * FROM publication_streams WHERE key=?", (key,)).fetchone()
    if row is None:
        raise ValueError("Publication stream is not initialized; reconcile previously published builds before enabling uploads.")
    return row


def pending(connection, row):
    if row["pending_attempt"] is None:
        return None
    attempt = connection.execute("SELECT * FROM publication_attempts WHERE id=?", (row["pending_attempt"],)).fetchone()
    if attempt is None or attempt["outcome"] != "pending":
        raise ValueError("Publication state is inconsistent; reconcile it before publishing.")
    return attempt


def snapshot(connection, key):
    row = stream(connection, key)
    attempt = pending(connection, row)
    return {"key": key, "last_published": row["last_published"],
            "pending": None if attempt is None else {"run_id": attempt["run_id"], "number": attempt["number"], "started_at": attempt["started_at"]}}


def initialize(database, key, last_published):
    native_key(key)
    number_value(last_published, zero=True)
    with transaction(database) as connection:
        counter = connection.execute("SELECT last_used FROM counters WHERE key=?", (key,)).fetchone()
        if counter is None or last_published > counter["last_used"]:
            raise ValueError("Initialize the counter at or above the published number before initializing publishing.")
        connection.execute("CREATE TABLE IF NOT EXISTS publication_streams (key TEXT PRIMARY KEY REFERENCES counters(key), last_published INTEGER NOT NULL CHECK(last_published BETWEEN 0 AND 2100000000), pending_attempt INTEGER)")
        connection.execute("CREATE TABLE IF NOT EXISTS publication_attempts (id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL REFERENCES publication_streams(key), run_id TEXT NOT NULL, number INTEGER NOT NULL, started_at TEXT NOT NULL, resolved_at TEXT, outcome TEXT NOT NULL CHECK(outcome IN ('pending','published','not-published')))")
        row = connection.execute("SELECT * FROM publication_streams WHERE key=?", (key,)).fetchone()
        if row is None:
            connection.execute("INSERT INTO publication_streams(key,last_published) VALUES (?,?)", (key, last_published))
        elif row["pending_attempt"] is not None and last_published > row["last_published"]:
            raise ValueError("Resolve the pending publication before raising its published floor.")
        else:
            connection.execute("UPDATE publication_streams SET last_published=max(last_published,?) WHERE key=?", (last_published, key))
        return snapshot(connection, key)


def begin(database, key, run_id, number):
    native_key(key)
    build_numbers.identity(run_id, "Run ID")
    number_value(number)
    with transaction(database) as connection:
        row = stream(connection, key)
        if pending(connection, row) is not None:
            raise ValueError("A publication has an uncertain/pending outcome; inspect the provider and explicitly resolve it before publishing again.")
        reservation = connection.execute("SELECT number FROM reservations WHERE key=? AND run_id=?", (key, run_id)).fetchone()
        if reservation is None or reservation["number"] != number:
            raise ValueError("Publication must match this run's persisted app build-number reservation.")
        if number <= row["last_published"]:
            raise ValueError("Publication build number must be greater than the last published number.")
        cursor = connection.execute("INSERT INTO publication_attempts(key,run_id,number,started_at,outcome) VALUES (?,?,?,?,'pending')", (key, run_id, number, datetime.now(timezone.utc).isoformat()))
        connection.execute("UPDATE publication_streams SET pending_attempt=? WHERE key=?", (cursor.lastrowid, key))
        return snapshot(connection, key)


def complete(database, key, run_id, number, outcome, idempotent=False):
    native_key(key)
    build_numbers.identity(run_id, "Run ID")
    number_value(number)
    if outcome not in ("published", "not-published"):
        raise ValueError("Resolution outcome must be published or not-published after inspecting the provider.")
    with transaction(database) as connection:
        row = stream(connection, key)
        attempt = pending(connection, row)
        # Repeating a successful finish must not clear a newer pending publication.
        if idempotent and connection.execute("SELECT id FROM publication_attempts WHERE key=? AND run_id=? AND number=? AND outcome='published'", (key, run_id, number)).fetchone():
            return snapshot(connection, key)
        if attempt is None or attempt["run_id"] != run_id or attempt["number"] != number:
            raise ValueError("Publication completion must match the exact pending run and build number.")
        connection.execute("UPDATE publication_attempts SET outcome=?,resolved_at=? WHERE id=?", (outcome, datetime.now(timezone.utc).isoformat(), attempt["id"]))
        connection.execute("UPDATE publication_streams SET pending_attempt=NULL,last_published=max(last_published,?) WHERE key=?", (number if outcome == "published" else row["last_published"], key))
        return snapshot(connection, key)


def finish(database, key, run_id, number):
    return complete(database, key, run_id, number, "published", idempotent=True)


def resolve(database, key, run_id, number, outcome):
    return complete(database, key, run_id, number, outcome)


def status(database, key):
    native_key(key)
    with transaction(database) as connection:
        return snapshot(connection, key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "status", "begin", "finish", "resolve"))
    parser.add_argument("--db", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--last-published", type=int)
    parser.add_argument("--run-id")
    parser.add_argument("--number", type=int)
    parser.add_argument("--outcome", choices=("published", "not-published"))
    args = parser.parse_args()
    try:
        if args.action == "init":
            if args.last_published is None or any(value is not None for value in (args.run_id, args.number, args.outcome)):
                parser.error("init requires only --last-published in addition to --db and --key")
            result = initialize(args.db, args.key, args.last_published)
        elif args.action == "status":
            if any(value is not None for value in (args.last_published, args.run_id, args.number, args.outcome)):
                parser.error("status accepts only --db and --key")
            result = status(args.db, args.key)
        else:
            if args.run_id is None or args.number is None or args.last_published is not None or (args.action == "resolve") != (args.outcome is not None):
                parser.error("begin/finish require --run-id and --number; resolve also requires --outcome")
            result = resolve(args.db, args.key, args.run_id, args.number, args.outcome) if args.action == "resolve" else {"begin": begin, "finish": finish}[args.action](args.db, args.key, args.run_id, args.number)
        print(json.dumps(result))
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
