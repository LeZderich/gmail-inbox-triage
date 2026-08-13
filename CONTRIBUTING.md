# Contributing

Thank you for helping improve this Gmail triage tool. The live path is `email-classificator` → `EmailProcessingPipeline`. Do not reintroduce a second orchestrator or dynamic Gmail labels.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Do not commit `.env`, `credentials.json`, `token.json`, or `.checkpoint.json`. Those files are gitignored for a reason: they hold mailbox credentials or run state.

## Tests

```bash
pytest -q
```

Tests must not call live Gmail or a live LLM. Use fakes and mocks.

After tooling is installed:

```bash
ruff check src tests
mypy src
```

## Dry-run first

Before a real mailbox run:

```bash
email-classificator --dry-run
```

The CLI moves mail to Gmail Trash (never permanent delete) and applies only the fixed category labels. Always preview decisions first.

## Architecture

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) before changing orchestration, ports, or heuristics.

- New keep/trash heuristic: add a `HeuristicRule` and register it in `default_protection_rules()` or `default_candidate_deletion_rules()`. Do not add `if newsletter:` in `pipeline.py`.
- New local LLM backend: add an adapter and a branch in `build_email_classifier()`.

## Commits

Use Conventional Commits (`feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `ci`). The body should explain **why**, not only what changed.
