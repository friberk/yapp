import json
import os
import sys
from typing import Iterator, Tuple, Optional

import pytest
from yapp.parse import parse_regex
import pcre as pcre1


# ---------------------------
# Helpers
# ---------------------------
def _iter_patterns(jsonl_path: str, limit: Optional[int] = None) -> Iterator[Tuple[int, str]]:
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f, start=1):
            if limit is not None and idx > limit:
                break
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                pattern = obj.get("pattern")
                if isinstance(pattern, str):
                    yield idx, pattern
            except Exception:
                # Malformed JSONL line; skip
                continue


def _ensure_output_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def _compile_pcre(pattern: str) -> tuple[bool, Optional[str]]:
    try:
        pcre1.compile(pattern)
        return True, None
    except Exception as e:
        return False, str(e)


def _parse_yapp(pattern: str) -> tuple[bool, Optional[str]]:
    try:
        parse_regex(pattern)
        return True, None
    except Exception as e:
        return False, str(e)


def _print_live(msg: str) -> None:
    # Print immediately; visible with `-s` or `-o log_cli=true` depending on config
    print(msg, flush=True)
    sys.stdout.flush()


def _write_jsonl_line(fh, obj, *, counter: int, fsync_every: int) -> None:
    fh.write(json.dumps(obj, ensure_ascii=False) + "\n")
    # make it visible to tailers immediately
    fh.flush()
    if fsync_every and counter % fsync_every == 0:
        try:
            os.fsync(fh.fileno())
        except OSError:
            # ignore if filesystem doesn't support it
            pass


@pytest.mark.pcre_compat
def test_pcre_yapp_compat_single_pass(request):
    data_path = os.path.join("tests", "data", "pcre_compat_regexes.jsonl")
    assert os.path.exists(data_path), f"Missing data file: {data_path}"

    limit = request.config.getoption("--pcre-compat-limit")
    output_dir = request.config.getoption("--pcre-compat-output-dir")
    progress_every = request.config.getoption("--pcre-compat-progress-every")
    live = request.config.getoption("--pcre-compat-live")
    fsync_every = request.config.getoption("--pcre-compat-fsync-every")
    _ensure_output_dir(output_dir)

    pcre_only_path = os.path.join(output_dir, "parses_in_pcre_but_not_in_yapp.jsonl")
    yapp_only_path = os.path.join(output_dir, "parses_in_yapp_but_not_in_pcre.jsonl")
    summary_path = os.path.join(output_dir, "summary.json")

    processed = 0
    pcre_only = 0
    yapp_only = 0

    # buffering note: we still call flush() on each write, so default buffering is fine.
    with open(pcre_only_path, "w", encoding="utf-8") as pcre_only_out, \
         open(yapp_only_path, "w", encoding="utf-8") as yapp_only_out:

        for line_no, pattern in _iter_patterns(data_path, limit=limit):
            processed += 1

            p_ok, p_err = _compile_pcre(pattern)
            y_ok, y_err = _parse_yapp(pattern)

            if p_ok and not y_ok:
                pcre_only += 1
                _write_jsonl_line(
                    pcre_only_out,
                    {
                        "line": line_no,
                        "pattern": pattern,
                        "pcre": "ok",
                        "yapp": "error",
                        "yapp_error": y_err,
                    },
                    counter=pcre_only,
                    fsync_every=fsync_every,
                )
                if live:
                    _print_live(f"[PCRE-only] line={line_no} yapp_error={y_err!r}")

            elif y_ok and not p_ok:
                yapp_only += 1
                _write_jsonl_line(
                    yapp_only_out,
                    {
                        "line": line_no,
                        "pattern": pattern,
                        "pcre": "error",
                        "yapp": "ok",
                        "pcre_error": p_err,
                    },
                    counter=yapp_only,
                    fsync_every=fsync_every,
                )
                if live:
                    _print_live(f"[YAPP-only] line={line_no} pcre_error={p_err!r}")

            if progress_every and progress_every > 0 and processed % progress_every == 0:
                _print_live(
                    f"Progress: processed={processed} PCRE-only={pcre_only} YAPP-only={yapp_only}"
                )

    summary = {
        "processed": processed,
        "pcre_only_parses": pcre_only,
        "yapp_only_parses": yapp_only,
        "outputs": {
            "pcre_only": pcre_only_path,
            "yapp_only": yapp_only_path,
        },
    }
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(
        f"Processed: {processed}; PCRE-only: {pcre_only} -> {pcre_only_path}; "
        f"YAPP-only: {yapp_only} -> {yapp_only_path}; Summary: {summary_path}",
        flush=True,
    )
    assert True
