#!/usr/bin/env python3
"""Persistent, transactional app build numbers; run only on the counter host."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys

MAX_NUMBER = 2_100_000_000
SCHEMA = 1


def identity(value, label):
    if (not isinstance(value, str) or not value or value != value.strip()
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise ValueError(f"{label} must be a nonempty trimmed single-line value.")
    if label == "Counter key" and (":" not in value or value.split(":", 1)[0] not in ("android", "ios", "web") or not value.split(":", 1)[1]):
        raise ValueError("Counter key must be platform:app-identity for android, ios or web.")
    return value


def database_path(value):
    path = Path(value)
    if not path.is_absolute() or path.is_symlink():
        raise ValueError("Counter database must use an absolute path, not a symlink.")
    return path


def connect(path):
    # mode=rw deliberately refuses to recreate lost state during a normal build.
    if not path.is_file():
        raise ValueError("Build counter database is missing; initialize or restore it before building.")
    connection = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=30)
    try:
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection
    except sqlite3.Error:
        connection.close()
        raise


def check_schema(connection):
    if connection.execute("PRAGMA user_version").fetchone()[0] != SCHEMA:
        raise ValueError("Unsupported or uninitialized build counter database.")


def initialize(database, key, last_used):
    """Create a stream or raise its floor; existing reservations are never deleted."""
    identity(key, "Counter key")
    if type(last_used) is not int or not 0 <= last_used <= MAX_NUMBER:
        raise ValueError(f"Last-used number must be between 0 and {MAX_NUMBER}.")
    path = database_path(database)
    if not path.exists():
        missing = []
        parent = path.parent
        while not parent.exists():
            missing.append(parent)
            parent = parent.parent
        for folder in reversed(missing):
            try:
                folder.mkdir(mode=0o700)
            except FileExistsError:
                if not folder.is_dir():
                    raise
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor)
        except FileExistsError:
            pass  # A concurrent initializer won; SQLite serializes initialization.
    connection = None
    try:
        connection = connect(path)
        connection.execute("BEGIN IMMEDIATE")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            if connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
                raise ValueError("Refusing to initialize an unrelated database.")
            connection.execute("CREATE TABLE counters (key TEXT PRIMARY KEY, last_used INTEGER NOT NULL CHECK(last_used BETWEEN 0 AND 2100000000))")
            connection.execute("CREATE TABLE reservations (key TEXT NOT NULL REFERENCES counters(key), run_id TEXT NOT NULL, number INTEGER NOT NULL, reserved_at TEXT NOT NULL, PRIMARY KEY(key, run_id), UNIQUE(key, number))")
            connection.execute(f"PRAGMA user_version={SCHEMA}")
        check_schema(connection)
        connection.execute("INSERT INTO counters(key,last_used) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET last_used=max(counters.last_used,excluded.last_used)", (key, last_used))
        connection.commit()
        os.chmod(path, 0o600)
        return status(path, key)
    except sqlite3.Error as error:
        raise ValueError("Cannot initialize build counters; verify database health and storage permissions.") from error
    finally:
        if connection is not None:
            connection.close()


def reserve(database, key, run_id):
    """Persist one reservation per run/identity, including across Pipeline retries."""
    identity(key, "Counter key")
    identity(run_id, "Run ID")
    path = database_path(database)
    connection = None
    try:
        connection = connect(path)
        connection.execute("BEGIN IMMEDIATE")
        check_schema(connection)
        previous = connection.execute("SELECT number FROM reservations WHERE key=? AND run_id=?", (key, run_id)).fetchone()
        if previous:
            connection.commit()
            return previous[0]
        current = connection.execute("SELECT last_used FROM counters WHERE key=?", (key,)).fetchone()
        if current is None:
            raise ValueError("Counter key is not initialized; seed it above previously distributed builds.")
        if current[0] >= MAX_NUMBER:
            raise ValueError("Build counter exhausted; no number was allocated.")
        number = current[0] + 1
        connection.execute("UPDATE counters SET last_used=? WHERE key=?", (number, key))
        connection.execute("INSERT INTO reservations(key,run_id,number,reserved_at) VALUES (?,?,?,?)", (key, run_id, number, datetime.now(timezone.utc).isoformat()))
        connection.commit()
        return number
    except sqlite3.Error as error:
        raise ValueError("Cannot reserve build number; verify database health and storage permissions.") from error
    finally:
        if connection is not None:
            connection.close()


def status(database, key):
    identity(key, "Counter key")
    connection = None
    try:
        connection = connect(database_path(database))
        check_schema(connection)
        row = connection.execute("SELECT last_used FROM counters WHERE key=?", (key,)).fetchone()
        if row is None:
            raise ValueError("Counter key is not initialized.")
        return {"key": key, "last_used": row[0]}
    except sqlite3.Error as error:
        raise ValueError("Cannot read build counter; verify database health and storage permissions.") from error
    finally:
        if connection is not None:
            connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "reserve", "status"))
    parser.add_argument("--db", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--last-used", type=int)
    parser.add_argument("--run-id")
    args = parser.parse_args()
    try:
        if args.action == "init":
            if args.last_used is None or args.run_id is not None:
                parser.error("init requires --last-used and does not accept --run-id")
            print(json.dumps(initialize(args.db, args.key, args.last_used)))
        elif args.action == "reserve":
            if args.run_id is None or args.last_used is not None:
                parser.error("reserve requires --run-id and does not accept --last-used")
            print(reserve(args.db, args.key, args.run_id))
        else:
            if args.run_id is not None or args.last_used is not None:
                parser.error("status does not accept --run-id or --last-used")
            print(json.dumps(status(args.db, args.key)))
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
