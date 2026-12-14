#!/usr/bin/env python3
"""Local chat for people and agents. Each room has a locked JSON Lines log."""

import argparse
import fcntl
import json
import os
import re
import select
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote


def directory():
    return Path(os.environ.get("COUNCIL_DIR") or Path.home() / ".council" / "rooms")


def room_path(room):
    room = room.strip()
    if not room or not room.isprintable() or room in (".", "..") or "/" in room:
        raise ValueError("use a nonempty room name without slashes")
    # Keep distinct names on case-insensitive filesystems too.
    slug = "".join(f"%{ord(c):02X}" if "A" <= c <= "Z" else quote(c) for c in room)
    return directory() / (slug + ".jsonl")


@contextmanager
def locked(file, mode):
    fcntl.flock(file, mode)
    try:
        yield
    finally:
        fcntl.flock(file, fcntl.LOCK_UN)


def last_record(file):
    """Find the last complete line and its end offset, even after a torn write."""
    size = file.seek(0, os.SEEK_END)
    start = size
    end = None
    while start:
        length = min(start, 8192)
        start -= length
        file.seek(start)
        block = file.read(length)
        if end is None:
            newline = block.rfind(b"\n")
            if newline < 0:
                continue
            end = start + newline + 1
            block = block[:newline]
        previous = block.rfind(b"\n")
        if previous >= 0 or start == 0:
            file.seek(start + previous + 1)
            return json.loads(file.readline()), end
    return None, 0


def ended(row):
    return row and row.get("kind") in ("close", "stop")


def post(name, room, message, *, agent=False, kind="message", through=None, config=None):
    name = name.strip()
    if not name or not name.isprintable() or not message.strip():
        raise ValueError("use a printable name and a nonempty message")
    if kind == "message" and not agent and message.strip().casefold() in ("/stop", "@all /stop"):
        kind = "stop"
    path = room_path(room)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a+b") as file, locked(file, fcntl.LOCK_EX):
        last, end = last_record(file)
        if ended(last):
            raise ValueError("room is closed")
        if kind == "open" and last:
            raise ValueError("room already exists. Choose a new name or resume the existing council")
        if kind == "stop" and agent:
            raise ValueError("only a human can stop the room")
        if kind == "close":
            file.seek(0)
            moderator = json.loads(file.readline()).get("moderator") if last else None
            if not agent or name != moderator:
                raise ValueError("only the named moderator can close the room")
            # A summary must account for messages posted while it was being written.
            if through != last["id"]:
                return None
        number = last["id"] if last else 0
        record = {
            "id": number + 1,
            "kind": kind,
            "time": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "name": name,
            "agent": agent,
            "message": message,
        }
        if config:
            record.update(config)
        if through is not None:
            record["through"] = through
        data = (json.dumps(record, ensure_ascii=False) + "\n").encode()
        if file.seek(0, os.SEEK_END) != end:
            file.truncate(end)
        file.write(data)
        file.flush()
        os.fsync(file)
        if number == 0:
            parent = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)
    return record


def read_from(room, offset):
    """Read a snapshot without holding a lock while a caller handles messages."""
    path = room_path(room)
    try:
        file = path.open("rb")
    except FileNotFoundError:
        return [], 0
    with file, locked(file, fcntl.LOCK_SH):
        if offset is None:
            last, end = last_record(file)
            return [last] if ended(last) else [], end
        file.seek(offset)
        data = file.read()
    data = data[: data.rfind(b"\n") + 1]
    return [json.loads(line) for line in data.splitlines()], offset + len(data)


def get(room, since=0):
    return [row for row in read_from(room, 0)[0] if row["id"] > since]


def listen(room, since=None, *, timeout=None, ready=None):
    deadline = None if timeout is None else time.monotonic() + timeout
    offset = None if since is None else 0
    rows, offset = read_from(room, offset)
    if ready:
        ready()
    while True:
        for row in rows:
            if since is None or row["id"] > since:
                yield row
            if ended(row):
                return
        if deadline is not None and time.monotonic() >= deadline:
            return
        time.sleep(0.2)
        rows, offset = read_from(room, offset)


def show(row, as_json=False):
    if as_json:
        print(json.dumps(row, ensure_ascii=False), flush=True)
    else:
        kind = row.get("kind", "message")
        label = "" if kind == "message" else f" [{kind}]"
        text = "".join(c if c.isprintable() or c in "\n\t" else " " for c in row["message"])
        print(f"[{row['time']}] {row['name']}{label}: {text}", flush=True)


def read_input(name, room):
    """Return False on detach, or the posted row when there is input."""
    line = sys.stdin.readline()
    if not line or line.strip() == "/quit":
        return False
    if line.strip():
        return post(name, room, line.rstrip("\n"))


def chat(name, room):
    if not name.strip() or not name.isprintable():
        raise ValueError("use a printable name")
    offset = 0
    last_sent = None
    print(f"Chatting in {room!r} as {name}. /quit leaves. /stop ends the room.", file=sys.stderr)
    while True:
        rows, offset = read_from(room, offset)
        for row in rows:
            if row["id"] != last_sent:
                show(row)
            if ended(row):
                return
        if select.select([sys.stdin], [], [], 0.2)[0]:
            sent = read_input(name, room)
            if sent is False:
                return
            if sent and sys.stdin.isatty():
                last_sent = sent["id"]


def main():
    runner = Path(__file__).resolve().parents[2] / "council" / "scripts" / "council.py"
    actions = {
        "start": "start a moderated discussion",
        "resume": "restart an open council",
        "providers": "list available agent CLIs",
    }
    if len(sys.argv) > 1 and sys.argv[1] in actions:
        os.execv(sys.executable, [sys.executable, "-B", str(runner), *sys.argv[1:]])
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action, help_text in actions.items():
        commands.add_parser(action, help=help_text)
    commands.add_parser("rooms", help="list rooms with saved messages")
    for command, help_text in [
        ("post", "send a message"),
        ("chat", "type and read messages interactively"),
        ("get", "print the room history"),
        ("listen", "stream new messages until closure or Ctrl+C"),
        ("join", "announce an agent and print its starting message ID"),
        ("wait", "wait for the next room event from someone else"),
        ("stop", "end the room immediately as a human"),
    ]:
        sub = commands.add_parser(command, help=help_text)
        if command in ("post", "chat", "join", "wait", "stop"):
            sub.add_argument("name")
        sub.add_argument("room")
        if command == "post":
            sub.add_argument("message", nargs="*")
            sub.add_argument("--file", type=Path, help="read a message from a UTF-8 file")
            sub.add_argument("--agent", action="store_true", help="mark this as an agent reply")
        if command in ("listen", "get"):
            sub.add_argument("--json", action="store_true", help="print JSON Lines with IDs")
        if command in ("listen", "get", "wait"):
            sub.add_argument(
                "--since", type=int, required=command == "wait", help="exclude IDs up to this ID"
            )
        if command == "wait":
            sub.add_argument("--timeout", type=int, default=45, help="seconds to wait (default 45)")

    args = parser.parse_args()
    if args.command == "rooms":
        for room in sorted(unquote(p.stem) for p in directory().glob("*.jsonl")):
            print(room)
        return
    if (getattr(args, "since", None) or 0) < 0:
        parser.error("--since must be nonnegative")
    if args.command in ("join", "wait") and (
        not re.fullmatch(r"[\w-]+", args.name) or args.name.casefold() == "all"
    ):
        parser.error(
            "choose an agent handle using letters, digits, _ or - and reserve all for broadcasts"
        )
    if args.command == "join":
        print(post(args.name, args.room, "Joined the room.", agent=True, kind="join")["id"])
    elif args.command == "stop":
        post(args.name, args.room, "/stop")
    elif args.command == "wait":
        if args.timeout < 0:
            parser.error("--timeout must be nonnegative")
        for row in listen(args.room, args.since, timeout=args.timeout):
            if ended(row) or not row["agent"] or row["name"].casefold() != args.name.casefold():
                show(row, True)
                return
    elif args.command == "chat":
        chat(args.name, args.room)
    elif args.command == "post":
        if args.file and args.message:
            parser.error("choose either --file or message text")
        message = args.file.read_text(encoding="utf-8") if args.file else " ".join(args.message)
        post(args.name, args.room, message, agent=args.agent)
    elif args.command == "get":
        for row in get(args.room, args.since or 0):
            show(row, args.json)
    else:

        def ready():
            print(f"Listening in {args.room!r}. Press Ctrl+C to stop.", file=sys.stderr, flush=True)

        for row in listen(args.room, args.since, ready=ready):
            show(row, args.json)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"council: {error}")
