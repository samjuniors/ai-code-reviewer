# Reviewer results

This directory contains **no completed runs**. Record redacted, non-sensitive benchmark result summaries only after a real review. Raw PR code, tokens, provider keys, private logs, and customer code must not be committed.

- Start each test case at status `NOT_RUN` in reports.
- One result file per reviewer + pinned PR + configuration; use schema `../evaluation/result.schema.json`.
- Note any `BLOCKED`, `ERROR` or unsupported model/plan without inventing metrics.
- Store full raw outputs separately with controlled access, permissions and retention policy.
- `.gitignore` excludes new JSON/JSONL/Markdown result artifacts by default to prevent inadvertent leakage; commit only after redaction and an explicit decision to track them.
