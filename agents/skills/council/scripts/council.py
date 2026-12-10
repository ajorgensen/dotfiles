#!/usr/bin/env python3
"""Turn-based relay runner for multi-agent council discussions."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from typing import Any
import uuid

PROVIDERS = ("claude", "codex", "agy")
MODES = ("debate", "review")
DEFAULT_MAX_ROUNDS = {"debate": 3, "review": 1}
PROVIDER_ENV_VARS = {
    "claude": "COUNCIL_CLAUDE_BIN",
    "codex": "COUNCIL_CODEX_BIN",
    "agy": "COUNCIL_AGY_BIN",
}
ALLOWED_SEAT_KEYS = frozenset({"provider", "name", "model", "effort", "role"})
STATUS_REGEXES = {
    "debate": re.compile(
        r"(?im)^\s*(?:\*\*)?STATUS(?:\*\*)?\s*:\s*(?:\*\*)?(AGREE|CONDITIONAL|DISAGREE|ESCALATE)\b"
    ),
    "review": re.compile(
        r"(?im)^\s*(?:\*\*)?(?:STATUS|VERDICT)(?:\*\*)?\s*:\s*(?:\*\*)?(APPROVE|COMMENT|REQUEST_CHANGES)\b"
    ),
}
SEAT_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
KV_SPLIT_RE = re.compile(r",(?=[a-z_]+=)")

DEBATE_CONTRACT = """\
## Turn rules

- You are a read-only panelist. Inspect files in the repository to verify claims, \
but do not modify files.
- Be concrete and concise. Cite file paths, line numbers, or failure modes when pushing back.
- Do not concede just to reach agreement. If a trade-off depends on product priority or \
user preference rather than technical merit, mark it ESCALATE.
- Structure your response with:
  - `### Position` — your concrete proposal or specific diff to the current proposal
  - `### Disagreements` — numbered objections or risks (write `None.` if none remain)
  - Final line: `STATUS: AGREE | CONDITIONAL | DISAGREE | ESCALATE`
"""

REVIEW_CONTRACT = """\
## Review rules

- You are a read-only code reviewer. Inspect the diff and surrounding repository files \
to verify every claim, and do not modify files.
- Focus on real defects, regressions, edge cases, contract mismatches, and maintainability risks. \
Skip style nits that linters or formatters enforce.
- Cite exact file paths and line numbers for every finding. State the concrete failure mode \
and a minimal fix.
- Structure your response with:
  - `### Findings` — numbered list; prefix each item with `[BLOCKING]` or `[ADVISORY]` and \
include `file:line`, what fails, and how to fix it (write `None.` if no findings)
  - `### Summary` — short overall assessment
  - Final line: `STATUS: APPROVE | COMMENT | REQUEST_CHANGES`
"""


def provider_binary(provider: str) -> str:
    env_var = PROVIDER_ENV_VARS[provider]
    return os.environ.get(env_var) or provider


def resolve_provider_binary(provider: str) -> str | None:
    binary = provider_binary(provider)
    if os.path.sep in binary:
        return binary if os.access(binary, os.X_OK) else None
    return shutil.which(binary)


def parse_seat_spec(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if not text:
        raise ValueError("seat spec cannot be empty")

    if text.startswith("{"):
        try:
            spec = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON seat spec: {exc}") from exc
        if not isinstance(spec, dict):
            raise ValueError("JSON seat spec must be an object")
    else:
        if ":" in text:
            provider, rest = text.split(":", 1)
            spec = {"provider": provider.strip()}
            for item in KV_SPLIT_RE.split(rest.strip()):
                if "=" not in item:
                    raise ValueError(f"invalid seat option {item!r}; expected key=value")
                key, value = item.split("=", 1)
                spec[key.strip()] = value.strip()
        else:
            spec = {"provider": text}

    unknown = set(spec) - ALLOWED_SEAT_KEYS
    if unknown:
        raise ValueError(f"unknown seat option(s): {', '.join(sorted(unknown))}")

    provider = str(spec.get("provider", "")).strip()
    if provider not in PROVIDERS:
        raise ValueError(f"unsupported provider {provider!r}; expected one of {', '.join(PROVIDERS)}")

    effort = spec.get("effort")
    if effort is not None:
        effort = str(effort).strip() or None

    model = spec.get("model")
    if model is not None:
        model = str(model).strip() or None

    role = spec.get("role")
    if role is not None:
        role = str(role).strip() or None

    name = spec.get("name")
    if name is not None:
        name = str(name).strip().lower() or None
        if name and not SEAT_NAME_RE.match(name):
            raise ValueError(
                f"invalid seat name {name!r}; use lowercase letters, digits, hyphens, or underscores"
            )

    return {
        "provider": provider,
        "name": name,
        "model": model,
        "effort": effort,
        "role": role,
        "session_id": None,
    }


def assign_seat_names(seats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    provider_totals: dict[str, int] = {}
    for seat in seats:
        if not seat["name"]:
            provider_totals[seat["provider"]] = provider_totals.get(seat["provider"], 0) + 1

    provider_counts: dict[str, int] = {}
    seen: set[str] = set()
    named: list[dict[str, Any]] = []
    for seat in seats:
        entry = dict(seat)
        if not entry["name"]:
            provider = entry["provider"]
            if provider_totals[provider] == 1:
                candidate = provider
            else:
                provider_counts[provider] = provider_counts.get(provider, 0) + 1
                candidate = f"{provider}-{provider_counts[provider]}"
            entry["name"] = candidate
        if entry["name"] in seen:
            raise ValueError(f"duplicate seat name {entry['name']!r}")
        seen.add(entry["name"])
        named.append(entry)
    return named


def extract_json_object(text: str) -> dict[str, Any] | None:
    stripped = text.strip()
    if not stripped:
        return None
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Some CLIs print warning lines (for example policy warnings) before emitting JSON.
    decoder = json.JSONDecoder()
    last_obj: dict[str, Any] | None = None
    idx = 0
    length = len(stripped)
    while idx < length:
        brace = stripped.find("{", idx)
        if brace == -1:
            break
        try:
            parsed, end = decoder.raw_decode(stripped, brace)
        except json.JSONDecodeError:
            idx = brace + 1
            continue
        if isinstance(parsed, dict):
            last_obj = parsed
        idx = end
    return last_obj


def parse_codex_jsonl(stdout: str, output_file: Path) -> tuple[str | None, str | None, str | None]:
    session_id: str | None = None
    last_agent_message: str | None = None
    error_message: str | None = None

    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue

        event_type = event.get("type")
        if event_type == "thread.started":
            session_id = event.get("thread_id") or event.get("session_id") or session_id
        elif "thread_id" in event and not session_id:
            session_id = event.get("thread_id")
        elif "session_id" in event and not session_id:
            session_id = event.get("session_id")

        if event_type == "item.completed":
            item = event.get("item")
            if isinstance(item, dict) and item.get("type") == "agent_message":
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    last_agent_message = text
        elif event_type in ("error", "turn.failed"):
            err = event.get("error") or event.get("message")
            if isinstance(err, dict):
                error_message = str(err.get("message") or err)
            elif err:
                error_message = str(err)

    response: str | None = None
    if output_file.exists():
        file_text = output_file.read_text(encoding="utf-8").strip()
        if file_text:
            response = file_text
    if response is None:
        response = last_agent_message
    return session_id, response, error_message


def parse_status(markdown: str, mode: str = "debate") -> str:
    pattern = STATUS_REGEXES.get(mode, STATUS_REGEXES["debate"])
    matches = pattern.findall(markdown)
    if not matches:
        return "UNKNOWN"
    return matches[-1].upper()


def build_round_prompt(
    mode: str,
    round_num: int,
    seat: dict[str, Any],
    brief: str,
    prior_responses: list[tuple[dict[str, Any], str | None, str | None]],
    chair_note: str | None,
) -> str:
    parts: list[str] = []
    if mode == "review":
        if round_num == 1:
            parts.append(f"You are reviewer `{seat['name']}` in an independent multi-agent code review (Round 1 — blind review).")
            if seat.get("role"):
                parts.append(f"Your assigned focus: {seat['role']}")
            parts.append(REVIEW_CONTRACT.strip())
            parts.append("## Review brief\n\n" + brief.strip())
            if chair_note:
                parts.append("## Chair note\n\n" + chair_note.strip())
            parts.append("Inspect the diff and relevant repository files, then report your findings.")
            return "\n\n".join(parts) + "\n"

        parts.append(f"Code review Round {round_num} (cross-check). Review your fellow reviewers' Round {round_num - 1} findings.")
        if seat.get("role"):
            parts.append(f"Keep applying your focus: {seat['role']}")
        if chair_note:
            parts.append("## Chair note\n\n" + chair_note.strip())

        for peer, content, err in prior_responses:
            header = f"## Reviewer `{peer['name']}` ({peer['provider']}"
            if peer.get("model"):
                header += f", model={peer['model']}"
            if peer.get("role"):
                header += f", focus={peer['role']}"
            header += ")"
            if content is not None:
                parts.append(f"{header}\n\n{content.strip()}")
            else:
                parts.append(f"{header}\n\n[No response in Round {round_num - 1}: {err or 'failed'}]")

        parts.append(
            "Verify peer findings against the actual code, refute false positives with citations, "
            "surface any remaining blocking defects, and end with "
            "`STATUS: APPROVE | COMMENT | REQUEST_CHANGES`."
        )
        return "\n\n".join(parts) + "\n"

    if round_num == 1:
        parts.append(f"You are panelist `{seat['name']}` in a technical design council (Round 1 — blind proposal).")
        if seat.get("role"):
            parts.append(f"Your assigned lens: {seat['role']}")
        parts.append(DEBATE_CONTRACT.strip())
        parts.append("## Problem brief\n\n" + brief.strip())
        if chair_note:
            parts.append("## Chair note\n\n" + chair_note.strip())
        parts.append("Inspect any relevant files in the workspace and provide your Round 1 proposal.")
        return "\n\n".join(parts) + "\n"

    parts.append(f"Council Round {round_num}. Review your fellow panelists' Round {round_num - 1} responses.")
    if seat.get("role"):
        parts.append(f"Keep applying your lens: {seat['role']}")
    if chair_note:
        parts.append("## Chair note\n\n" + chair_note.strip())

    for peer, content, err in prior_responses:
        header = f"## Panelist `{peer['name']}` ({peer['provider']}"
        if peer.get("model"):
            header += f", model={peer['model']}"
        if peer.get("role"):
            header += f", lens={peer['role']}"
        header += ")"
        if content is not None:
            parts.append(f"{header}\n\n{content.strip()}")
        else:
            parts.append(f"{header}\n\n[No response in Round {round_num - 1}: {err or 'failed'}]")

    parts.append(
        "Update your proposal where another panelist made a stronger point, refute weak points with "
        "concrete failure modes or repo citations, and end with "
        "`STATUS: AGREE | CONDITIONAL | DISAGREE | ESCALATE`."
    )
    return "\n\n".join(parts) + "\n"


def invoke_seat(
    seat: dict[str, Any],
    prompt: str,
    cwd: str,
    run_dir: Path,
    round_num: int,
    timeout: int,
    mode: str = "debate",
) -> dict[str, Any]:
    provider = seat["provider"]
    seat_name = seat["name"]
    binary = resolve_provider_binary(provider)
    started = time.monotonic()
    prompt_path = run_dir / f"round-{round_num}-{seat_name}.prompt.md"
    output_path = run_dir / f"round-{round_num}-{seat_name}.md"
    prompt_path.write_text(prompt, encoding="utf-8")

    if not binary:
        return {
            "seat": seat_name,
            "provider": provider,
            "ok": False,
            "status": "ERROR",
            "session_id": seat.get("session_id"),
            "output_path": None,
            "error": f"binary not found on PATH: {provider_binary(provider)}",
            "duration_seconds": round(time.monotonic() - started, 2),
        }

    session_id = seat.get("session_id")
    model = seat.get("model")
    effort = seat.get("effort")
    codex_last_msg = run_dir / f".round-{round_num}-{seat_name}.codex-last.md"
    stdin_data: str | None = None

    if provider == "claude":
        cmd = [
            binary,
            "-p",
            "--permission-mode",
            "plan",
            "--output-format",
            "json",
            "--disable-slash-commands",
        ]
        if model:
            cmd.extend(["--model", model])
        if effort:
            cmd.extend(["--effort", effort])
        if session_id:
            cmd.extend(["--resume", session_id])
        stdin_data = prompt
    elif provider == "codex":
        if session_id:
            # `codex exec resume` has no --sandbox flag; enforce read-only via config override.
            cmd = [
                binary,
                "exec",
                "resume",
                "--skip-git-repo-check",
                "--json",
                "-o",
                str(codex_last_msg),
                "-c",
                'sandbox_mode="read-only"',
            ]
            if model:
                cmd.extend(["-m", model])
            if effort:
                cmd.extend(["-c", f"model_reasoning_effort={json.dumps(effort)}"])
            cmd.extend([session_id, "-"])
        else:
            cmd = [
                binary,
                "exec",
                "--sandbox",
                "read-only",
                "--skip-git-repo-check",
                "--json",
                "-o",
                str(codex_last_msg),
            ]
            if model:
                cmd.extend(["-m", model])
            if effort:
                cmd.extend(["-c", f"model_reasoning_effort={json.dumps(effort)}"])
            cmd.append("-")
        stdin_data = prompt
    elif provider == "agy":
        cmd = [
            binary,
            "--mode",
            "plan",
            "--disable-slash-commands",
            "--output-format",
            "json",
        ]
        if model:
            cmd.extend(["--model", model])
        if effort:
            cmd.extend(["--effort", effort])
        if session_id:
            cmd.extend(["--conversation", session_id])
        # `agy --print` consumes the next token as the prompt unless attached with `=`.
        cmd.append(f"--print={prompt}")
    else:
        return {
            "seat": seat_name,
            "provider": provider,
            "ok": False,
            "status": "ERROR",
            "session_id": session_id,
            "output_path": None,
            "error": f"unsupported provider: {provider}",
            "duration_seconds": round(time.monotonic() - started, 2),
        }

    try:
        proc = subprocess.run(
            cmd,
            input=stdin_data,
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "seat": seat_name,
            "provider": provider,
            "ok": False,
            "status": "ERROR",
            "session_id": session_id,
            "output_path": None,
            "error": f"timed out after {timeout}s",
            "duration_seconds": round(time.monotonic() - started, 2),
        }
    except OSError as exc:
        return {
            "seat": seat_name,
            "provider": provider,
            "ok": False,
            "status": "ERROR",
            "session_id": session_id,
            "output_path": None,
            "error": str(exc),
            "duration_seconds": round(time.monotonic() - started, 2),
        }

    new_session_id: str | None = session_id
    response_text: str | None = None
    error_message: str | None = None

    if provider == "codex":
        parsed_sid, response_text, error_message = parse_codex_jsonl(proc.stdout, codex_last_msg)
        if parsed_sid:
            new_session_id = parsed_sid
        if codex_last_msg.exists():
            codex_last_msg.unlink()
    else:
        payload = extract_json_object(proc.stdout)
        if payload is None:
            if proc.returncode == 0:
                error_message = "could not parse JSON output"
        elif provider == "claude":
            new_session_id = payload.get("session_id") or new_session_id
            result = payload.get("result")
            if isinstance(result, str):
                response_text = result
            if payload.get("is_error"):
                error_message = response_text or str(payload.get("error") or "claude returned is_error=true")
        elif provider == "agy":
            new_session_id = payload.get("conversation_id") or payload.get("session_id") or new_session_id
            resp = payload.get("response")
            if isinstance(resp, str):
                response_text = resp
            status = str(payload.get("status") or "").upper()
            if status and status not in ("SUCCESS", "OK", "COMPLETED"):
                error_message = str(payload.get("error") or f"agy returned status={status}")

    duration = round(time.monotonic() - started, 2)
    if proc.returncode != 0 and not error_message:
        stderr_lines = [line.strip() for line in proc.stderr.splitlines() if line.strip()]
        stderr_snippet = stderr_lines[0] if stderr_lines else ""
        error_message = f"exited with code {proc.returncode}" + (f": {stderr_snippet}" if stderr_snippet else "")

    if error_message or response_text is None:
        raw_log = run_dir / f"round-{round_num}-{seat_name}.error.log"
        raw_log.write_text(
            f"CMD: {cmd}\nEXIT: {proc.returncode}\n\n--- STDOUT ---\n{proc.stdout}\n\n--- STDERR ---\n{proc.stderr}\n",
            encoding="utf-8",
        )
        return {
            "seat": seat_name,
            "provider": provider,
            "ok": False,
            "status": "ERROR",
            "session_id": new_session_id,
            "output_path": None,
            "error_log": str(raw_log),
            "error": error_message or "empty response",
            "duration_seconds": duration,
        }

    output_path.write_text(response_text.strip() + "\n", encoding="utf-8")
    return {
        "seat": seat_name,
        "provider": provider,
        "ok": True,
        "status": parse_status(response_text, mode),
        "session_id": new_session_id,
        "output_path": str(output_path),
        "error": None,
        "duration_seconds": duration,
    }


def load_state(run_dir: Path) -> dict[str, Any]:
    state_path = run_dir / "state.json"
    if not state_path.exists():
        raise FileNotFoundError(f"missing state.json in {run_dir}")
    return json.loads(state_path.read_text(encoding="utf-8"))


def save_state(run_dir: Path, state: dict[str, Any]) -> None:
    state_path = run_dir / "state.json"
    tmp_path = run_dir / "state.json.tmp"
    tmp_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(state_path)


def cmd_providers(_args: argparse.Namespace) -> int:
    rows = []
    for provider in PROVIDERS:
        resolved = resolve_provider_binary(provider)
        rows.append(
            {
                "provider": provider,
                "available": resolved is not None,
                "binary": resolved,
            }
        )
    print(json.dumps({"providers": rows}, indent=2))
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    cwd = Path(args.cwd).expanduser().resolve()
    if not cwd.is_dir():
        print(f"error: cwd does not exist: {cwd}", file=sys.stderr)
        return 1

    if args.brief_file:
        brief_src = Path(args.brief_file).expanduser()
        if not brief_src.is_file():
            print(f"error: brief file does not exist: {brief_src}", file=sys.stderr)
            return 1
        brief = brief_src.read_text(encoding="utf-8").strip()
    elif args.brief:
        brief = args.brief.strip()
    else:
        print("error: provide --brief or --brief-file", file=sys.stderr)
        return 1

    if not brief:
        print("error: brief cannot be empty", file=sys.stderr)
        return 1

    mode = args.mode
    max_rounds = args.max_rounds if args.max_rounds is not None else DEFAULT_MAX_ROUNDS[mode]
    if max_rounds < 1:
        print("error: --max-rounds must be at least 1", file=sys.stderr)
        return 1

    try:
        seats = assign_seat_names([parse_seat_spec(raw) for raw in args.seat])
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if len(seats) < 2:
        print("error: provide at least 2 --seat entries", file=sys.stderr)
        return 1

    if args.run_dir:
        run_dir = Path(args.run_dir).expanduser().resolve()
    else:
        base = Path(os.environ.get("COUNCIL_TMP_DIR") or "/tmp/council")
        slug_src = args.slug or brief.splitlines()[0]
        slug = re.sub(r"[^a-z0-9]+", "-", slug_src.lower()).strip("-")[:32] or "run"
        run_dir = base / f"{slug}-{uuid.uuid4().hex[:8]}"

    run_dir.mkdir(parents=True, exist_ok=True)
    brief_path = run_dir / "brief.md"
    brief_path.write_text(brief + "\n", encoding="utf-8")

    state = {
        "run_dir": str(run_dir),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "cwd": str(cwd),
        "mode": mode,
        "max_rounds": max_rounds,
        "current_round": 0,
        "seats": seats,
        "rounds": [],
    }
    save_state(run_dir, state)
    print(json.dumps(state, indent=2))
    return 0


def run_seats_parallel(
    seats: list[dict[str, Any]],
    prompts: dict[str, str],
    cwd: str,
    run_dir: Path,
    round_num: int,
    timeout: int,
    mode: str = "debate",
) -> dict[str, dict[str, Any]]:
    seat_names = ", ".join(seat["name"] for seat in seats)
    print(f"[council] round {round_num}: running {seat_names}", file=sys.stderr, flush=True)

    results_by_seat: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=len(seats)) as pool:
        future_map = {
            pool.submit(
                invoke_seat,
                seat,
                prompts[seat["name"]],
                cwd,
                run_dir,
                round_num,
                timeout,
                mode,
            ): seat["name"]
            for seat in seats
        }
        for future in as_completed(future_map):
            res = future.result()
            results_by_seat[res["seat"]] = res
            if res["ok"]:
                print(
                    f"[council] round {round_num}: {res['seat']} finished ({res['status']}, {res['duration_seconds']}s)",
                    file=sys.stderr,
                    flush=True,
                )
            else:
                print(
                    f"[council] round {round_num}: {res['seat']} failed ({res['duration_seconds']}s): {res['error']}",
                    file=sys.stderr,
                    flush=True,
                )
    return results_by_seat


def summarize_round(
    mode: str,
    run_dir: Path,
    round_num: int,
    max_rounds: int,
    chair_note: str | None,
    results: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any], bool]:
    all_ok = all(res["ok"] for res in results)
    # Round 1 is blind; in debate mode seats must see peer proposals before declaring consensus.
    consensus = mode == "debate" and round_num >= 2 and all_ok and all(res["status"] == "AGREE" for res in results)
    needs_escalation = mode == "debate" and any(res["status"] == "ESCALATE" for res in results)
    reached_max_rounds = round_num >= max_rounds

    round_record = {
        "round": round_num,
        "chair_note": chair_note,
        "consensus": consensus,
        "needs_escalation": needs_escalation,
        "reached_max_rounds": reached_max_rounds,
        "results": results,
    }
    summary = {
        "run_dir": str(run_dir),
        "mode": mode,
        "round": round_num,
        "max_rounds": max_rounds,
        "all_ok": all_ok,
        "consensus": consensus,
        "needs_escalation": needs_escalation,
        "reached_max_rounds": reached_max_rounds,
        "results": results,
    }
    return round_record, summary, all_ok


def cmd_round(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser().resolve()
    try:
        state = load_state(run_dir)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    chair_note: str | None = None
    if args.note_file:
        note_path = Path(args.note_file).expanduser()
        if not note_path.is_file():
            print(f"error: note file does not exist: {note_path}", file=sys.stderr)
            return 1
        chair_note = note_path.read_text(encoding="utf-8").strip() or None
    elif args.note:
        chair_note = args.note.strip() or None

    mode = str(state.get("mode") or "debate")
    brief = (run_dir / "brief.md").read_text(encoding="utf-8")
    next_round = int(state["current_round"]) + 1
    seats: list[dict[str, Any]] = state["seats"]

    prev_outputs: dict[str, tuple[str | None, str | None]] = {}
    if next_round > 1 and state["rounds"]:
        last_round = state["rounds"][-1]
        for res in last_round["results"]:
            content: str | None = None
            if res.get("ok") and res.get("output_path"):
                out_file = Path(res["output_path"])
                if out_file.exists():
                    content = out_file.read_text(encoding="utf-8")
            prev_outputs[res["seat"]] = (content, res.get("error"))

    prompts: dict[str, str] = {}
    for seat in seats:
        peers = [
            (peer, prev_outputs.get(peer["name"], (None, None))[0], prev_outputs.get(peer["name"], (None, None))[1])
            for peer in seats
            if peer["name"] != seat["name"]
        ]
        prompts[seat["name"]] = build_round_prompt(mode, next_round, seat, brief, peers, chair_note)

    results_by_seat = run_seats_parallel(seats, prompts, state["cwd"], run_dir, next_round, args.timeout, mode)
    results = [results_by_seat[seat["name"]] for seat in seats]

    for seat in seats:
        res = results_by_seat[seat["name"]]
        if res.get("session_id"):
            seat["session_id"] = res["session_id"]

    round_record, summary, all_ok = summarize_round(
        mode,
        run_dir,
        next_round,
        int(state["max_rounds"]),
        chair_note,
        results,
    )
    state["current_round"] = next_round
    state["rounds"].append(round_record)
    save_state(run_dir, state)

    print(json.dumps(summary, indent=2))
    return 0 if all_ok else 2


def cmd_retry(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser().resolve()
    try:
        state = load_state(run_dir)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not state["rounds"]:
        print("error: no completed round to retry; run 'round' first", file=sys.stderr)
        return 1

    mode = str(state.get("mode") or "debate")
    last_round = state["rounds"][-1]
    round_num = int(last_round["round"])
    seats: list[dict[str, Any]] = state["seats"]
    seats_by_name = {seat["name"]: seat for seat in seats}
    results_by_seat = {res["seat"]: res for res in last_round["results"]}

    if args.seat:
        unknown = [name for name in args.seat if name not in seats_by_name]
        if unknown:
            print(f"error: unknown seat(s): {', '.join(unknown)}", file=sys.stderr)
            return 1
        target_names = list(dict.fromkeys(args.seat))
    else:
        target_names = [res["seat"] for res in last_round["results"] if not res.get("ok")]
        if not target_names:
            print("error: no failed seats in the latest round; pass --seat <name> to re-run one", file=sys.stderr)
            return 1

    target_seats = [seats_by_name[name] for name in target_names]
    prompts: dict[str, str] = {}
    for seat in target_seats:
        prompt_path = run_dir / f"round-{round_num}-{seat['name']}.prompt.md"
        if not prompt_path.is_file():
            print(f"error: missing saved prompt for retry: {prompt_path}", file=sys.stderr)
            return 1
        prompts[seat["name"]] = prompt_path.read_text(encoding="utf-8")

    retried = run_seats_parallel(target_seats, prompts, state["cwd"], run_dir, round_num, args.timeout, mode)
    for seat in target_seats:
        res = retried[seat["name"]]
        results_by_seat[seat["name"]] = res
        if res.get("session_id"):
            seat["session_id"] = res["session_id"]

    results = [results_by_seat[seat["name"]] for seat in seats]
    round_record, summary, all_ok = summarize_round(
        mode,
        run_dir,
        round_num,
        int(state["max_rounds"]),
        last_round.get("chair_note"),
        results,
    )
    state["rounds"][-1] = round_record
    save_state(run_dir, state)

    print(json.dumps(summary, indent=2))
    return 0 if all_ok else 2


def cmd_status(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser().resolve()
    try:
        state = load_state(run_dir)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(state, indent=2))
    return 0


def cmd_transcript(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir).expanduser().resolve()
    try:
        state = load_state(run_dir)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    brief = (run_dir / "brief.md").read_text(encoding="utf-8").strip()
    lines = [
        "# Council Transcript",
        "",
        f"- Mode: `{state.get('mode', 'debate')}`",
        f"- Workspace: `{state['cwd']}`",
        f"- Rounds completed: {state['current_round']} / {state['max_rounds']}",
        "- Panelists:",
    ]
    for seat in state["seats"]:
        details = [seat["provider"]]
        if seat.get("model"):
            details.append(f"model={seat['model']}")
        if seat.get("effort"):
            details.append(f"effort={seat['effort']}")
        if seat.get("role"):
            details.append(f"lens={seat['role']}")
        lines.append(f"  - `{seat['name']}` ({', '.join(details)})")

    lines.extend(["", "## Brief", "", brief])

    for round_rec in state["rounds"]:
        lines.extend(["", f"## Round {round_rec['round']}"])
        if round_rec.get("chair_note"):
            lines.extend(["", f"> Chair note: {round_rec['chair_note']}"])
        for res in round_rec["results"]:
            lines.extend(["", f"### `{res['seat']}` — {res['status']}"])
            if res.get("ok") and res.get("output_path") and Path(res["output_path"]).exists():
                lines.extend(["", Path(res["output_path"]).read_text(encoding="utf-8").strip()])
            else:
                lines.extend(["", f"_Error: {res.get('error') or 'no output'}_"])

    transcript_text = "\n".join(lines) + "\n"
    out_path = Path(args.output).expanduser().resolve() if args.output else run_dir / "transcript.md"
    out_path.write_text(transcript_text, encoding="utf-8")
    print(json.dumps({"transcript_path": str(out_path)}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Multi-agent council relay runner.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_providers = sub.add_parser("providers", help="List available panelist CLIs.")
    p_providers.set_defaults(func=cmd_providers)

    p_init = sub.add_parser("init", help="Initialize an ephemeral council run.")
    p_init.add_argument("--cwd", default=".", help="Repository working directory for read-only panelists.")
    p_init.add_argument(
        "--mode",
        choices=MODES,
        default="debate",
        help="Council mode: 'debate' (default max-rounds 3) or 'review' (default max-rounds 1).",
    )
    p_init.add_argument("--brief", help="Inline brief text.")
    p_init.add_argument("--brief-file", help="Path to markdown brief file.")
    p_init.add_argument("--seat", action="append", required=True, help="Panelist spec (repeat for each seat).")
    p_init.add_argument("--max-rounds", type=int, default=None, help="Maximum rounds (default: 3 for debate, 1 for review).")
    p_init.add_argument("--slug", help="Optional run directory slug.")
    p_init.add_argument("--run-dir", help="Explicit run directory path (default: /tmp/council/<slug>-<id>).")
    p_init.set_defaults(func=cmd_init)

    p_round = sub.add_parser("round", help="Execute the next council round in parallel.")
    p_round.add_argument("run_dir", help="Council run directory created by init.")
    p_round.add_argument("--note", help="Optional Chair steering note for this round.")
    p_round.add_argument("--note-file", help="Path to file containing Chair steering note.")
    p_round.add_argument("--timeout", type=int, default=600, help="Per-seat timeout in seconds (default: 600).")
    p_round.set_defaults(func=cmd_round)

    p_retry = sub.add_parser("retry", help="Retry failed (or named) seats in the latest round.")
    p_retry.add_argument("run_dir", help="Council run directory.")
    p_retry.add_argument("--seat", action="append", help="Specific seat name to re-run (default: all failed seats).")
    p_retry.add_argument("--timeout", type=int, default=600, help="Per-seat timeout in seconds (default: 600).")
    p_retry.set_defaults(func=cmd_retry)

    p_status = sub.add_parser("status", help="Show council run state JSON.")
    p_status.add_argument("run_dir", help="Council run directory.")
    p_status.set_defaults(func=cmd_status)

    p_transcript = sub.add_parser("transcript", help="Write combined markdown transcript.")
    p_transcript.add_argument("run_dir", help="Council run directory.")
    p_transcript.add_argument("--output", help="Optional output path (default: <run-dir>/transcript.md).")
    p_transcript.set_defaults(func=cmd_transcript)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
