# Architecture

This document describes the **live** runtime path. The CLI never used `CleanInboxUseCase` or dynamic Gmail labels; those ideas are not part of the product.

For setup, dry-run, and secrets, see [README.md](../README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md).

## Runtime path

```
gmail-inbox-triage  (gmail_inbox_triage.main:main)
  → EmailProcessingPipeline.run_until_inbox_empty()
      → EmailRepository.list_batch(..., query=inbox_query)
      → HeuristicFilterAgent
      → EmailClassifier          (PROTECTED / NEEDS_AI only)
      → DeletionGuardianAgent
      → LabelManager.ensure_label + apply + archive
        or EmailRepository.move_to_trash
```

Hexagonal layout: the application layer depends on ports in `domain/interfaces.py`. Gmail, LM Studio, and Ollama are adapters. Domain code must not import those libraries.

| Port | File | Role |
| --- | --- | --- |
| `EmailRepository` | `domain/interfaces.py` | List a batch (optional Gmail `query`), fetch a full message, move to trash, add a label |
| `EmailClassifier` | `domain/interfaces.py` | Decide KEEP/TRASH and an optional category |
| `LabelManager` | `domain/interfaces.py` | Ensure a fixed label exists, apply it, then archive (remove `INBOX`) |

Composition root: `main.py` parses the CLI, loads settings, builds adapters and agents, and runs the pipeline. Heuristic lists are wired by `application/factory.py` (`build_heuristic_filter()`). The LLM backend is wired by `adapters/llm/factory.py` (`build_email_classifier()`).

## Processing one message

1. **Fetch** — `list_batch(max_results, page_token, query=inbox_query)`. Default query: `in:inbox -in:trash`. Loop until the inbox page is empty.
2. **Heuristic filter** — `HeuristicRule.matches()` only answers “does this mail match?”. Outcome comes from which list the rule is on:
   - `default_protection_rules()` → `PROTECTED` (still classified; never a trash candidate from heuristics)
   - `default_candidate_deletion_rules()` → `CANDIDATE_FOR_DELETION` (newsletters/ads; skip the LLM)
   - otherwise → `NEEDS_AI`
3. **LLM** — only for `PROTECTED` and `NEEDS_AI`. Factory: `build_email_classifier()` (`CLASSIFIER_PROVIDER=lmstudio` by default, or `ollama`). Invalid JSON defaults to keep.
4. **Deletion guardian** — trash is allowed only when action is `delete`, confidence ≥ 0.9, status is not protected, there are no attachments, the thread is a single message, and the category is not critical.
5. **Label or trash** — two independent gates (OR):
   - guardian decided `TRASH`, or
   - the suggested label is not in `FIXED_CATEGORIES` and is not `Parent/child` of a fixed parent
   - otherwise: `ensure_label` → apply labels → `archive_message` (never remove `INBOX` before the category label exists)

There is **no** `create_dynamic_label`. Unknown categories are trash.

Log stages use stable keys: `PIPELINE_START`, `FETCH`, `HEURISTIC`, `AI_CLASSIFICATION`, `CANDIDATE_FOR_DELETION`, `TRASH` / `TRASH_DRY_RUN`, `LABEL` / `LABEL_DRY_RUN`, `PIPELINE_END`. Trash lines include `reason=` (`guardian`, `unallowed_label`, or heuristic rule names).

## Fixed categories

Example keep-list in `config/settings.py` as `FIXED_CATEGORIES` (override with the `FIXED_CATEGORIES` env var). `CRITICAL_CATEGORIES` is derived from that list. Do not commit a personal mailbox keep-list.

| Label | Notes |
| --- | --- |
| `Invoices` | Always kept; sub-labels such as `Invoices/Acme` |
| `Applications` | Critical — real hiring threads only |
| `Government` | Critical |
| `Hosting` | Sender must match `DOMAIN_STRICT_CATEGORIES` |
| `Work` | Sender must match `DOMAIN_STRICT_CATEGORIES` |
| `Finance` | Critical |

### Domain-strict categories

`DOMAIN_STRICT_CATEGORIES` in `config/settings.py` is a `dict[str, str]`: category name → required sender substring. It is applied in `adapters/llm/postprocess.py` (`apply_domain_strictness`) after the model JSON is parsed:

1. If the suggested category is not in the dict → leave the result unchanged.
2. If the substring appears in the From address (case-insensitive) → keep the category.
3. Otherwise → rewrite the category to `Uncategorized` (action/confidence preserved). The pipeline then usually trashes that message via the unallowed-label gate.

Public placeholders: `Hosting` → `example-host`, `Work` → `example-work`. Not loaded from `.env`; edit the dict locally and do not commit personal domains.

## How to extend (without editing the pipeline)

- **New keep/trash heuristic** — implement `HeuristicRule` in `domain/heuristic_rules.py` and register it in `default_protection_rules()` or `default_candidate_deletion_rules()`. Do not add `if newsletter:` in `pipeline.py`.
- **New local LLM backend** — implement `EmailClassifier` and add a branch in `adapters/llm/factory.py` (`build_email_classifier()`). Reuse `adapters/llm/` prompt and parse helpers.
- **New mail source** — implement `EmailRepository` (and usually `LabelManager`).
- **New fixed category** — add the name to `FIXED_CATEGORIES` (env or settings). Critical-trash protection follows that list.
- **Domain-strict sender gate** — add or change an entry in `DOMAIN_STRICT_CATEGORIES` in `config/settings.py`.

## What this is not

- Not a second pipeline (`CleanInboxUseCase` / `DefaultBatchProcessor` are gone).
- Not a plugin system or message bus.
- Not permanent delete. Trash only. `--dry-run` must stay safe.
