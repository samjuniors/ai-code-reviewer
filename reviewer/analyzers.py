"""Opt-in, read-only wrappers for already-installed external static analyzers.

Security & trust boundaries:
- Disabled by default; callers must opt in explicitly (`--analyzers`).
- Never installs packages, calls the network, or invokes a shell (`shell=False`).
- Every subprocess has a strict timeout and bounded stdout/stderr spooling.
- Only regular files strictly inside the repository (no symlink escapes) are scanned.
- Analyzers are split into:
  * isolated/config-safe: ``ruff`` (--isolated), ``bandit``, ``gitleaks`` (--redact),
    ``semgrep`` (requires explicit local config path; ``--metrics=off``).
  * repo-trust tools: ``mypy``, ``eslint``, ``tsc``, ``go_vet`` (require explicit
    ``allow_repo_tools=True`` because they inspect repo config/imports/packages).
- Secret matches from ``gitleaks`` never echo matched values or secret text.
- Findings are normalized, scrubbed for secrets/controls, tagged with ``in_diff``
  against canonical added lines, and labeled ``verification_status="analyzer_evidence"``.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .experiment import _sensitive

MAX_ANALYZER_OUTPUT_BYTES = 200_000
MAX_ANALYZER_FINDINGS = 100
MAX_SUMMARY_CHARS = 300
MAX_SCANNED_FILES = 50
MAX_STAGED_FILE_BYTES = 512_000
DEFAULT_TIMEOUT_SECONDS = 30
MAX_TIMEOUT_SECONDS = 120

SUPPORTED_ANALYZERS: tuple[str, ...] = (
    "ruff",
    "mypy",
    "bandit",
    "semgrep",
    "gitleaks",
    "eslint",
    "tsc",
    "go_vet",
)

# Normalized aliases accepted from CLI input (e.g. "go-vet" -> "go_vet").
ANALYZER_ALIASES: dict[str, str] = {
    "ruff": "ruff",
    "mypy": "mypy",
    "bandit": "bandit",
    "semgrep": "semgrep",
    "gitleaks": "gitleaks",
    "eslint": "eslint",
    "tsc": "tsc",
    "go_vet": "go_vet",
    "go-vet": "go_vet",
    "govet": "go_vet",
}

ISOLATED_ANALYZERS: frozenset[str] = frozenset({"ruff", "bandit", "gitleaks", "semgrep"})
REPO_TRUST_ANALYZERS: frozenset[str] = frozenset({"mypy", "eslint", "tsc", "go_vet"})

_EXTS: dict[str, tuple[str, ...]] = {
    "ruff": (".py", ".pyi"),
    "mypy": (".py", ".pyi"),
    "bandit": (".py",),
    "eslint": (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"),
    "tsc": (".ts", ".tsx", ".mts", ".cts"),
    "go_vet": (".go",),
}

_MYPY_RE = re.compile(r"^(?P<path>.+?):(?P<line>\d+)(?::\d+)?:\s*(?P<level>error|warning|note):\s*(?P<msg>.+?)(?:\s+\[(?P<code>[^\]]+)\])?\s*$")
_TSC_RE = re.compile(r"^(?P<path>.+?)\((?P<line>\d+),\d+\):\s*(?P<level>error|warning)\s+(?P<code>TS\d+):\s*(?P<msg>.+)$")
_GO_POS_RE = re.compile(r"^(?P<path>.+?):(?P<line>\d+)(?::\d+)?$")

RunnerResult = tuple[int, bytes, bytes, bool]  # (returncode, stdout, stderr, timed_out)
RunnerFn = Callable[[list[str], Path, int, int], RunnerResult]


class AnalyzerError(ValueError):
    """Sanitized analyzer configuration or execution error."""


@dataclass(frozen=True)
class AnalyzerSpec:
    name: str
    binary: str
    requires_repo_trust: bool
    extensions: tuple[str, ...] | None  # None = any non-binary text file


SPECS: dict[str, AnalyzerSpec] = {
    "ruff": AnalyzerSpec("ruff", "ruff", False, _EXTS["ruff"]),
    "mypy": AnalyzerSpec("mypy", "mypy", True, _EXTS["mypy"]),
    "bandit": AnalyzerSpec("bandit", "bandit", False, _EXTS["bandit"]),
    "semgrep": AnalyzerSpec("semgrep", "semgrep", False, None),
    "gitleaks": AnalyzerSpec("gitleaks", "gitleaks", False, None),
    "eslint": AnalyzerSpec("eslint", "eslint", True, _EXTS["eslint"]),
    "tsc": AnalyzerSpec("tsc", "tsc", True, _EXTS["tsc"]),
    "go_vet": AnalyzerSpec("go_vet", "go", True, _EXTS["go_vet"]),
}


def parse_analyzer_selection(raw: str | None) -> tuple[str, ...]:
    """Parse CLI ``--analyzers`` value into a deduplicated tuple of analyzer names."""
    if raw is None:
        return ()
    text = raw.strip().lower()
    if not text or text == "none":
        return ()
    if text == "auto":
        return SUPPORTED_ANALYZERS
    selected: list[str] = []
    seen: set[str] = set()
    for token in text.split(","):
        key = token.strip()
        if not key:
            continue
        canonical = ANALYZER_ALIASES.get(key)
        if canonical is None:
            raise AnalyzerError(f"UNKNOWN_ANALYZER:{key[:32]}")
        if canonical not in seen:
            seen.add(canonical)
            selected.append(canonical)
    return tuple(selected)


def _clean_text(value: Any, limit: int = MAX_SUMMARY_CHARS) -> str:
    if not isinstance(value, str):
        return ""
    cleaned = "".join(
        "\ufffd" if 0xD800 <= ord(ch) <= 0xDFFF
        else " " if ord(ch) < 32 or 127 <= ord(ch) <= 159 or ch in ("\u2028", "\u2029")
        else ch
        for ch in value
    ).strip()
    if _sensitive(cleaned):
        return "Sensitive content detected; details withheld"
    return cleaned[:limit]


def _normalize_rel_path(raw_path: Any, root: Path, *, staging_root: Path | None = None) -> str | None:
    if not isinstance(raw_path, str) or not raw_path or "\x00" in raw_path:
        return None
    p = Path(raw_path)
    if staging_root is not None and p.is_absolute():
        try:
            resolved = p.resolve()
            if resolved.is_relative_to(staging_root):
                return resolved.relative_to(staging_root).as_posix()
        except OSError:
            pass
    if p.is_absolute():
        try:
            resolved = p.resolve()
            if resolved.is_relative_to(root):
                return resolved.relative_to(root).as_posix()
            return None
        except OSError:
            return None
    # Guard against path traversal in relative outputs.
    norm = p.as_posix().lstrip("./")
    if not norm or norm.startswith("../") or "/../" in norm:
        return None
    return norm


def _safe_int_line(val: Any) -> int | None:
    if type(val) is int and 1 <= val <= 2147483647:
        return val
    if isinstance(val, str) and val.isdigit():
        num = int(val)
        if 1 <= num <= 2147483647:
            return num
    return None


def _make_finding(
    analyzer: str,
    rule_id: Any,
    severity: str,
    path: str | None,
    line: int | None,
    summary: Any,
    added_positions: frozenset[tuple[str, int]],
    *,
    withhold_summary: bool = False,
) -> dict[str, Any]:
    rule = _clean_text(str(rule_id or analyzer.upper()), 64) or analyzer.upper()
    sev = severity if severity in ("high", "medium", "low") else "medium"
    msg = (
        "Possible secret material detected by analyzer; matched value withheld"
        if withhold_summary
        else (_clean_text(summary, MAX_SUMMARY_CHARS) or f"{analyzer} reported {rule}")
    )
    in_diff = bool(path is not None and line is not None and (path, line) in added_positions)
    return {
        "analyzer": analyzer,
        "rule_id": rule,
        "severity": sev,
        "path": path,
        "line": line,
        "summary": msg,
        "evidence": f"External analyzer '{analyzer}' reported {rule}"
        + (f" at {path}:{line}" if path and line else f" in {path}" if path else ""),
        "in_diff": in_diff,
        "verification_status": "analyzer_evidence",
    }


def _safe_json_loads(raw: str) -> Any:
    try:
        return json.loads(raw)
    except (ValueError, RecursionError):
        return None


def _decode_stream(data: bytes) -> str:
    return data.decode("utf-8", "replace")


def _default_runner(cmd: list[str], cwd: Path, timeout: int, max_bytes: int) -> RunnerResult:
    """Execute argv with shell=False, bounded output files, and strict timeout."""
    with (
        tempfile.TemporaryFile(prefix="aicr-out-") as out_f,
        tempfile.TemporaryFile(prefix="aicr-err-") as err_f,
    ):
        env = os.environ.copy()
        env["NO_COLOR"] = "1"
        env["CLICOLOR"] = "0"
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            stdout=out_f,
            stderr=err_f,
            shell=False,
            env=env,
        )
        timed_out = False
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            proc.kill()
            proc.wait(timeout=5)
        out_f.seek(0)
        err_f.seek(0)
        stdout = out_f.read(max_bytes + 1)
        stderr = err_f.read(max_bytes + 1)
        if len(stdout) > max_bytes:
            stdout = stdout[:max_bytes]
        if len(stderr) > max_bytes:
            stderr = stderr[:max_bytes]
        return proc.returncode or 0, stdout, stderr, timed_out


def _filter_safe_files(repo: Path, rel_paths: tuple[str, ...], exts: tuple[str, ...] | None) -> list[str]:
    selected: list[str] = []
    for rel in rel_paths:
        if len(selected) >= MAX_SCANNED_FILES:
            break
        if "\x00" in rel or rel.startswith("/"):
            continue
        if exts is not None and not rel.lower().endswith(exts):
            continue
        try:
            candidate = (repo / rel).resolve(strict=True)
        except OSError:
            continue
        if not candidate.is_relative_to(repo) or not candidate.is_file():
            continue
        try:
            if candidate.stat().st_size > MAX_STAGED_FILE_BYTES:
                continue
        except OSError:
            continue
        selected.append(rel)
    return selected


def _stage_files(repo: Path, rel_paths: list[str], dest_root: Path) -> list[str]:
    staged: list[str] = []
    for rel in rel_paths:
        src = (repo / rel).resolve(strict=True)
        if not src.is_relative_to(repo) or not src.is_file():
            continue
        target = dest_root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
        staged.append(rel)
    return staged


def _map_severity_word(raw: Any, default: str = "medium") -> str:
    word = str(raw or "").strip().lower()
    if word in ("high", "error", "critical", "fatal"):
        return "high"
    if word in ("medium", "warning", "warn", "moderate"):
        return "medium"
    if word in ("low", "info", "note", "style", "hint"):
        return "low"
    return default


def _parse_ruff(
    stdout: str, _stderr: str, root: Path, changed: set[str], added: frozenset[tuple[str, int]]
) -> list[dict[str, Any]]:
    data = _safe_json_loads(stdout)
    if not isinstance(data, list):
        return []
    out: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        path = _normalize_rel_path(item.get("filename"), root)
        if not path or path not in changed:
            continue
        loc = item.get("location")
        line = _safe_int_line(loc.get("row")) if isinstance(loc, dict) else None
        code = str(item.get("code") or "RUFF")
        sev = "high" if code.startswith(("E9", "F82", "S1", "S3", "S6")) else "medium"
        out.append(_make_finding("ruff", code, sev, path, line, item.get("message"), added))
    return out


def _parse_mypy(
    stdout: str, _stderr: str, root: Path, changed: set[str], added: frozenset[tuple[str, int]]
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw_line in stdout.splitlines():
        m = _MYPY_RE.match(raw_line.strip())
        if not m:
            continue
        path = _normalize_rel_path(m.group("path"), root)
        if not path or path not in changed:
            continue
        line = _safe_int_line(m.group("line"))
        level = m.group("level")
        code = m.group("code") or "mypy"
        sev = "medium" if level == "error" else "low"
        out.append(_make_finding("mypy", code, sev, path, line, m.group("msg"), added))
    return out


def _parse_bandit(
    stdout: str, _stderr: str, root: Path, changed: set[str], added: frozenset[tuple[str, int]]
) -> list[dict[str, Any]]:
    data = _safe_json_loads(stdout)
    results = data.get("results") if isinstance(data, dict) else None
    if not isinstance(results, list):
        return []
    out: list[dict[str, Any]] = []
    for item in results:
        if not isinstance(item, dict):
            continue
        path = _normalize_rel_path(item.get("filename"), root)
        if not path or path not in changed:
            continue
        line = _safe_int_line(item.get("line_number"))
        sev = _map_severity_word(item.get("issue_severity"), default="medium")
        code = item.get("test_id") or "BANDIT"
        out.append(_make_finding("bandit", code, sev, path, line, item.get("issue_text"), added))
    return out


def _parse_semgrep(
    stdout: str, _stderr: str, root: Path, changed: set[str], added: frozenset[tuple[str, int]]
) -> list[dict[str, Any]]:
    data = _safe_json_loads(stdout)
    results = data.get("results") if isinstance(data, dict) else None
    if not isinstance(results, list):
        return []
    out: list[dict[str, Any]] = []
    for item in results:
        if not isinstance(item, dict):
            continue
        path = _normalize_rel_path(item.get("path"), root)
        if not path or path not in changed:
            continue
        start = item.get("start")
        line = _safe_int_line(start.get("line")) if isinstance(start, dict) else None
        extra = item.get("extra") if isinstance(item.get("extra"), dict) else {}
        sev = _map_severity_word(extra.get("severity"), default="medium")
        # Semgrep prefixes local rule IDs with the dotted config path; never expose that path.
        code = str(item.get("check_id") or "SEMGREP").rsplit(".", 1)[-1]
        out.append(_make_finding("semgrep", code, sev, path, line, extra.get("message"), added))
    return out


def _parse_gitleaks(
    stdout: str,
    _stderr: str,
    root: Path,
    changed: set[str],
    added: frozenset[tuple[str, int]],
    *,
    staging_root: Path | None = None,
) -> list[dict[str, Any]]:
    data = _safe_json_loads(stdout)
    if not isinstance(data, list):
        return []
    out: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        path = _normalize_rel_path(item.get("File"), root, staging_root=staging_root)
        if not path or path not in changed:
            continue
        line = _safe_int_line(item.get("StartLine"))
        code = item.get("RuleID") or "GITLEAKS"
        # Never read or echo Secret / Match fields from gitleaks output.
        out.append(
            _make_finding(
                "gitleaks", code, "high", path, line, "", added, withhold_summary=True
            )
        )
    return out


def _parse_eslint(
    stdout: str, _stderr: str, root: Path, changed: set[str], added: frozenset[tuple[str, int]]
) -> list[dict[str, Any]]:
    data = _safe_json_loads(stdout)
    if not isinstance(data, list):
        return []
    out: list[dict[str, Any]] = []
    for file_entry in data:
        if not isinstance(file_entry, dict):
            continue
        path = _normalize_rel_path(file_entry.get("filePath"), root)
        if not path or path not in changed:
            continue
        messages = file_entry.get("messages")
        if not isinstance(messages, list):
            continue
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            line = _safe_int_line(msg.get("line"))
            sev = "high" if msg.get("severity") == 2 else "low"
            code = msg.get("ruleId") or "eslint"
            out.append(_make_finding("eslint", code, sev, path, line, msg.get("message"), added))
    return out


def _parse_tsc(
    stdout: str, stderr: str, root: Path, changed: set[str], added: frozenset[tuple[str, int]]
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw_line in (stdout + "\n" + stderr).splitlines():
        m = _TSC_RE.match(raw_line.strip())
        if not m:
            continue
        path = _normalize_rel_path(m.group("path"), root)
        if not path or path not in changed:
            continue
        line = _safe_int_line(m.group("line"))
        sev = "high" if m.group("level") == "error" else "medium"
        out.append(_make_finding("tsc", m.group("code"), sev, path, line, m.group("msg"), added))
    return out


def _parse_go_vet(
    stdout: str, stderr: str, root: Path, changed: set[str], added: frozenset[tuple[str, int]]
) -> list[dict[str, Any]]:
    """Parse ``go vet -json`` concatenated JSON objects (typically written to stderr)."""
    out: list[dict[str, Any]] = []
    decoder = json.JSONDecoder()
    for stream in (stderr, stdout):
        idx = 0
        length = len(stream)
        while idx < length:
            brace = stream.find("{", idx)
            if brace < 0:
                break
            try:
                obj, end = decoder.raw_decode(stream, brace)
            except (ValueError, RecursionError):
                idx = brace + 1
                continue
            idx = end
            if not isinstance(obj, dict):
                continue
            for pkg_val in obj.values():
                if not isinstance(pkg_val, dict):
                    continue
                for check_name, entries in pkg_val.items():
                    if not isinstance(entries, list):
                        continue
                    for entry in entries:
                        if not isinstance(entry, dict):
                            continue
                        posn = str(entry.get("posn") or "")
                        pm = _GO_POS_RE.match(posn)
                        if not pm:
                            continue
                        path = _normalize_rel_path(pm.group("path"), root)
                        if not path or path not in changed:
                            continue
                        line = _safe_int_line(pm.group("line"))
                        out.append(
                            _make_finding("go_vet", check_name, "medium", path, line, entry.get("message"), added)
                        )
    return out


def _run_one_analyzer(
    spec: AnalyzerSpec,
    root: Path,
    changed_paths: tuple[str, ...],
    added_positions: frozenset[tuple[str, int]],
    *,
    allow_repo_tools: bool,
    semgrep_config: Path | None,
    timeout: int,
    which_fn: Callable[[str], str | None],
    runner_fn: RunnerFn,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if spec.requires_repo_trust and not allow_repo_tools:
        return (
            {
                "analyzer": spec.name,
                "status": "SKIPPED_REQUIRES_TRUST",
                "findings_count": 0,
                "in_diff_count": 0,
                "note": "Pass --allow-repo-tools to run analyzers that read repo config or packages.",
            },
            [],
        )

    files = _filter_safe_files(root, changed_paths, spec.extensions)
    if not files:
        return (
            {
                "analyzer": spec.name,
                "status": "SKIPPED_NO_MATCHING_FILES",
                "findings_count": 0,
                "in_diff_count": 0,
            },
            [],
        )

    if spec.name == "semgrep":
        if semgrep_config is None:
            return (
                {
                    "analyzer": spec.name,
                    "status": "SKIPPED_NO_CONFIG",
                    "findings_count": 0,
                    "in_diff_count": 0,
                    "note": "Provide a local --semgrep-config path; network rule downloads are disabled.",
                },
                [],
            )
        cfg = Path(semgrep_config).expanduser().resolve()
        if not (cfg.is_file() or cfg.is_dir()):
            raise AnalyzerError("SEMGREP_CONFIG_NOT_FOUND")

    binary_path = which_fn(spec.binary)
    if not binary_path:
        return (
            {
                "analyzer": spec.name,
                "status": "NOT_INSTALLED",
                "findings_count": 0,
                "in_diff_count": 0,
            },
            [],
        )

    staging_dir_obj: tempfile.TemporaryDirectory[str] | None = None
    staging_root: Path | None = None
    try:
        if spec.name == "ruff":
            cmd = [binary_path, "check", "--output-format", "json", "--no-cache", "--isolated", "--no-fix", "--", *files]
            rc, out_b, err_b, timed_out = runner_fn(cmd, root, timeout, MAX_ANALYZER_OUTPUT_BYTES)
            findings = _parse_ruff(_decode_stream(out_b), _decode_stream(err_b), root, set(changed_paths), added_positions)
        elif spec.name == "mypy":
            staging_dir_obj = tempfile.TemporaryDirectory(prefix="aicr-mypy-")
            cfg_file = Path(staging_dir_obj.name) / "mypy.ini"
            cfg_file.write_text("[mypy]\n", encoding="utf-8")
            cache_dir = Path(staging_dir_obj.name) / "cache"
            cmd = [
                binary_path,
                "--no-color-output",
                "--no-error-summary",
                "--show-error-codes",
                "--follow-imports=silent",
                "--ignore-missing-imports",
                "--no-incremental",
                "--cache-dir",
                str(cache_dir),
                "--config-file",
                str(cfg_file),
                "--",
                *files,
            ]
            rc, out_b, err_b, timed_out = runner_fn(cmd, root, timeout, MAX_ANALYZER_OUTPUT_BYTES)
            findings = _parse_mypy(_decode_stream(out_b), _decode_stream(err_b), root, set(changed_paths), added_positions)
        elif spec.name == "bandit":
            cmd = [binary_path, "-f", "json", "-q", "--exit-zero", "--", *files]
            rc, out_b, err_b, timed_out = runner_fn(cmd, root, timeout, MAX_ANALYZER_OUTPUT_BYTES)
            findings = _parse_bandit(_decode_stream(out_b), _decode_stream(err_b), root, set(changed_paths), added_positions)
        elif spec.name == "semgrep":
            assert semgrep_config is not None
            cfg = Path(semgrep_config).expanduser().resolve()
            cmd = [
                binary_path,
                "--json",
                "--quiet",
                "--metrics=off",
                "--disable-version-check",
                "--config",
                str(cfg),
                "--",
                *files,
            ]
            rc, out_b, err_b, timed_out = runner_fn(cmd, root, timeout, MAX_ANALYZER_OUTPUT_BYTES)
            findings = _parse_semgrep(_decode_stream(out_b), _decode_stream(err_b), root, set(changed_paths), added_positions)
        elif spec.name == "gitleaks":
            staging_dir_obj = tempfile.TemporaryDirectory(prefix="aicr-gl-")
            staging_root = Path(staging_dir_obj.name).resolve()
            staged = _stage_files(root, files, staging_root)
            if not staged:
                return (
                    {
                        "analyzer": spec.name,
                        "status": "SKIPPED_NO_MATCHING_FILES",
                        "findings_count": 0,
                        "in_diff_count": 0,
                    },
                    [],
                )
            cmd = [
                binary_path,
                "detect",
                "--no-git",
                "--no-banner",
                "--redact",
                "--report-format",
                "json",
                "--report-path",
                "-",
                "--source",
                str(staging_root),
            ]
            rc, out_b, err_b, timed_out = runner_fn(cmd, staging_root, timeout, MAX_ANALYZER_OUTPUT_BYTES)
            findings = _parse_gitleaks(
                _decode_stream(out_b),
                _decode_stream(err_b),
                root,
                set(changed_paths),
                added_positions,
                staging_root=staging_root,
            )
        elif spec.name == "eslint":
            cmd = [binary_path, "--format", "json", "--", *files]
            rc, out_b, err_b, timed_out = runner_fn(cmd, root, timeout, MAX_ANALYZER_OUTPUT_BYTES)
            findings = _parse_eslint(_decode_stream(out_b), _decode_stream(err_b), root, set(changed_paths), added_positions)
        elif spec.name == "tsc":
            cmd = [binary_path, "--noEmit", "--pretty", "false"]
            rc, out_b, err_b, timed_out = runner_fn(cmd, root, timeout, MAX_ANALYZER_OUTPUT_BYTES)
            findings = _parse_tsc(_decode_stream(out_b), _decode_stream(err_b), root, set(changed_paths), added_positions)
        elif spec.name == "go_vet":
            pkg_dirs = sorted({"./" + Path(f).parent.as_posix().lstrip("./") if Path(f).parent.as_posix() != "." else "." for f in files})
            cmd = [binary_path, "vet", "-json", *pkg_dirs]
            rc, out_b, err_b, timed_out = runner_fn(cmd, root, timeout, MAX_ANALYZER_OUTPUT_BYTES)
            findings = _parse_go_vet(_decode_stream(out_b), _decode_stream(err_b), root, set(changed_paths), added_positions)
        else:
            raise AnalyzerError(f"UNKNOWN_ANALYZER:{spec.name}")
    except OSError:
        return (
            {
                "analyzer": spec.name,
                "status": "FAILED",
                "findings_count": 0,
                "in_diff_count": 0,
                "error_code": "EXECUTION_ERROR",
            },
            [],
        )
    finally:
        if staging_dir_obj is not None:
            staging_dir_obj.cleanup()

    if timed_out:
        return (
            {
                "analyzer": spec.name,
                "status": "TIMED_OUT",
                "findings_count": 0,
                "in_diff_count": 0,
                "error_code": "TIMEOUT",
            },
            [],
        )

    # Cap findings per analyzer; prioritize added-line (in_diff) findings.
    findings.sort(key=lambda item: (0 if item["in_diff"] else 1, item["path"] or "", item["line"] or 0))
    findings = findings[:MAX_ANALYZER_FINDINGS]
    in_diff_count = sum(1 for item in findings if item["in_diff"])
    status = "COMPLETED"
    # Tool exit codes >= 2 typically indicate operational error when no findings parsed.
    if rc not in (0, 1) and not findings:
        status = "FAILED"
    summary: dict[str, Any] = {
        "analyzer": spec.name,
        "status": status,
        "exit_code": rc,
        "findings_count": len(findings),
        "in_diff_count": in_diff_count,
    }
    if status == "FAILED":
        summary["error_code"] = f"EXIT_{rc}"
    return summary, findings


def run_analyzers(
    repo: Path,
    changed_paths: tuple[str, ...],
    added_positions: frozenset[tuple[str, int]],
    analyzers: tuple[str, ...],
    *,
    allow_repo_tools: bool = False,
    semgrep_config: Path | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    which_fn: Callable[[str], str | None] | None = None,
    runner_fn: RunnerFn | None = None,
) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, Any], ...]]:
    """Run requested external analyzers on changed files and return (summaries, findings)."""
    if not analyzers:
        return (), ()
    if type(timeout) is not int or not 1 <= timeout <= MAX_TIMEOUT_SECONDS:
        raise AnalyzerError("INVALID_ANALYZER_TIMEOUT")

    root = Path(repo).expanduser().resolve()
    if not root.is_dir():
        raise AnalyzerError("REPO_NOT_FOUND")

    which = which_fn or shutil.which
    runner = runner_fn or _default_runner
    summaries: list[dict[str, Any]] = []
    all_findings: list[dict[str, Any]] = []

    for name in analyzers:
        spec = SPECS.get(name)
        if spec is None:
            raise AnalyzerError(f"UNKNOWN_ANALYZER:{name[:32]}")
        summary, findings = _run_one_analyzer(
            spec,
            root,
            changed_paths,
            added_positions,
            allow_repo_tools=allow_repo_tools,
            semgrep_config=semgrep_config,
            timeout=timeout,
            which_fn=which,
            runner_fn=runner,
        )
        summaries.append(summary)
        remaining = MAX_ANALYZER_FINDINGS - len(all_findings)
        if remaining > 0:
            all_findings.extend(findings[:remaining])

    return tuple(summaries), tuple(all_findings)


def format_analyzer_markdown(report: dict[str, Any]) -> str:
    """Render standalone analyzer report as clean UTF-8-safe Markdown."""
    lines = [
        "# External Analyzer Report",
        "",
        f"- **Scope:** `{report['scope']}` (`{report['base_sha'][:12]}` -> `{report['head_sha'][:12]}`)",
        f"- **Changed files:** {len(report['changed_paths'])}",
        "",
        "## Analyzer status",
        "",
    ]
    if report.get("analyzer_results"):
        for res in report["analyzer_results"]:
            note = f" — {_clean_text(res.get('note', ''), 200)}" if res.get("note") else ""
            err = f" (`{res['error_code']}`)" if res.get("error_code") else ""
            lines.append(
                f"- **`{res['analyzer']}`:** {res['status']}{err} "
                f"({res['findings_count']} findings, {res['in_diff_count']} in diff){note}"
            )
    else:
        lines.append("- No external analyzers requested.")
    lines.append("")

    findings = report.get("findings") or []
    if findings:
        lines.extend(["## Findings (analyzer evidence, untested)", ""])
        for item in findings:
            loc = _clean_text(item.get("path") or "unknown", 200)
            if item.get("line") is not None:
                loc += f":{item['line']}"
            diff_tag = "in diff" if item.get("in_diff") else "changed file"
            lines.append(
                f"- **{item['severity'].upper()} `{item['analyzer']}:{item['rule_id']}`** "
                f"(`{loc}`, {diff_tag}): {_clean_text(item['summary'])}"
            )
    else:
        lines.append("No analyzer findings reported. **Missing warnings are not proof of defect-free code.**")
    return "\n".join(lines)
