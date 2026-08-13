# Gmail Inbox Triage

One-shot Gmail inbox triage: classify mail with a **local LLM** (LM Studio by default, Ollama optional), apply a small set of Gmail labels, and move everything else to **Trash** (never permanently deleted).

The CLI processes the inbox in batches until there are no more matching messages.

## How it works

```
Inbox batch
    → Heuristic filter (protect invoices/attachments; trash newsletters/ads)
    → Local LLM classification (LM Studio or Ollama) when still unsure
    → Deletion guardian (blocks unsafe trash)
    → Label + archive out of Inbox if the category is allowed, otherwise move to Gmail Trash
```

An email is **kept** only when it maps to a name in `FIXED_CATEGORIES` (including `Parent/child` when the parent is listed). Those messages get the category label and are **archived** (Gmail removes `INBOX`).

Newsletters and commercial ads are detected from Gmail bulk headers (`List-Unsubscribe`, `List-Id`, `Precedence`) and marketing copy, then sent to Trash **without** calling the LLM. `Applications` is only for a real hiring thread, not job alerts or recruiting ads.

The defaults below are **examples** for a public repo. Set `FIXED_CATEGORIES` in `.env` (comma-separated) for your own mailbox and do not commit that file.

### Example Gmail labels

| Label | Notes |
| --- | --- |
| `Invoices` | Always kept; sub-labels such as `Invoices/Acme` |
| `Applications` | Critical — real hiring threads only |
| `Government` | Critical |
| `Hosting` | Only if the sender matches `DOMAIN_STRICT_CATEGORIES` |
| `Work` | Only if the sender matches `DOMAIN_STRICT_CATEGORIES` |
| `Finance` | Critical |

There is no dynamic category creation. Unknown categories are treated as trash.

### Domain-strict categories

`DOMAIN_STRICT_CATEGORIES` in `src/gmail_inbox_triage/config/settings.py` maps a keep-list label to a **substring** that must appear in the sender address (case-insensitive). After the LLM returns that category, postprocess keeps it only when the substring matches; otherwise the label becomes `Uncategorized` (and is then trashed by the unallowed-label gate unless you also keep that name).

Public defaults are placeholders only:

| Category | Required sender substring |
| --- | --- |
| `Hosting` | `example-host` |
| `Work` | `example-work` |

Edit the dict locally for your organizations (for example `"Hosting": "your-host.com"`). This is **not** an env var — do not commit personal domains.

### Safety

- Moves messages to **Gmail Trash**, not permanent delete. You can restore from Gmail for ~30 days.
- **`--dry-run`** logs decisions without labeling or trashing.
- Heuristic rules mark mail as protected when it has attachments, invoice/receipt keywords, a government/military sender domain, or a multi-message thread.
- The deletion guardian refuses trash unless action is `delete`, confidence ≥ 0.9, status is not protected, there are no attachments, the thread has a single message, and the category is not critical.
- After the guardian, an **unallowed label is an independent trash gate**. If the suggested label is not in `FIXED_CATEGORIES` (and is not `Parent/child` of a fixed parent), the message is trashed even when the guardian said archive. Logs use `reason=guardian` or `reason=unallowed_label` (or the heuristic rule name for bulk mail).
- Invalid or empty model JSON defaults to **keep**.

Always run `--dry-run` first on a real mailbox.

## Requirements

- Python 3.10+
- [LM Studio](https://lmstudio.ai/) with the local server running (default), **or** [Ollama](https://ollama.com/)
- A Google Cloud project with the **Gmail API** enabled and an OAuth **Desktop** client JSON

### Default model (LM Studio)

Default model id is **`qwen/qwen3-14b`**. Override with `LMSTUDIO_MODEL` if you prefer another id from `lms ls`.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

### LM Studio (default)

```bash
lms server start
lms load qwen/qwen3-14b
```

Or enable the local server in the LM Studio app (Developer → Start server). The OpenAI-compatible API is `http://localhost:1234/v1`.

### Ollama (optional)

Set `CLASSIFIER_PROVIDER=ollama` in `.env`, then:

```bash
ollama serve          # or launch the Ollama app
ollama pull mistral
ollama list
```

### Gmail OAuth

1. In [Google Cloud Console](https://console.cloud.google.com/), create a project (or pick one).
2. Enable **Gmail API**.
3. Configure the OAuth consent screen (External is fine for personal use). Add yourself as a test user if the app is in testing.
4. Create credentials → **OAuth client ID** → application type **Desktop app**.
5. Download the JSON and save it as `credentials.json` in the project root (or set `GOOGLE_CREDENTIALS_PATH`).

Scopes used: `gmail.modify` and `gmail.labels`.

The first run opens a browser for consent and writes `token.json`. Both files are gitignored.

## Usage

```bash
# Preview only — no labels, no trash
gmail-inbox-triage --dry-run

# Same via module
python -m gmail_inbox_triage.main --dry-run

# Real run (inbox → labels / trash)
gmail-inbox-triage

# Extra options
gmail-inbox-triage --dry-run --no-checkpoint
gmail-inbox-triage --checkpoint-path .checkpoint.json --log-level DEBUG
```

Progress is written to `.checkpoint.json` after each batch (`fetched`, `protected`, `needs_ai`, `trashed`, `labeled`). That file is for audit; a new run starts from the current inbox rather than replaying the checkpoint.

Default Gmail query: `in:inbox -in:trash`.

## Configuration

Copy `.env.example` to `.env`. Variables that the code actually reads:

| Variable | Default | Role |
| --- | --- | --- |
| `GOOGLE_CREDENTIALS_PATH` | `credentials.json` | OAuth client JSON |
| `GOOGLE_TOKEN_PATH` | `token.json` | Saved user token |
| `CLASSIFIER_PROVIDER` | `lmstudio` | `lmstudio` or `ollama` |
| `LMSTUDIO_BASE_URL` | `http://localhost:1234` | LM Studio server (with or without `/v1`) |
| `LMSTUDIO_MODEL` | `qwen/qwen3-14b` | Model id from `lms ls` / `/v1/models` |
| `LMSTUDIO_TIMEOUT` | `120` | Request timeout (seconds) |
| `LMSTUDIO_API_KEY` | `lm-studio` | Dummy key; LM Studio accepts any value |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API (`CLASSIFIER_PROVIDER=ollama`) |
| `OLLAMA_MODEL` | `mistral` | Model name (`ollama pull …`) |
| `OLLAMA_TIMEOUT` | `120` | Request timeout (seconds) |
| `CLASSIFIER_RETRY_COUNT` | `3` | Retries after the first attempt (both providers) |
| `CLASSIFIER_RETRY_DELAY_SECONDS` | `2` | Delay between retries (both providers) |
| `CLASSIFIER_PROMPT_LANGUAGE` | `fr` | `fr` or `en` classifier prompt |
| `PIPELINE_DRY_RUN` | `false` | Same as `--dry-run` |
| `PIPELINE_CHECKPOINT_PATH` | `.checkpoint.json` | Checkpoint file |
| `PIPELINE_BATCH_SIZE` | `50` | Messages per Gmail page |
| `PIPELINE_LOG_LEVEL` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR` |
| `PIPELINE_INBOX_QUERY` | `in:inbox -in:trash` | Gmail search query |
| `FIXED_CATEGORIES` | `Invoices,Applications,Government,Hosting,Work,Finance` | Comma-separated keep-list. Put personal labels here in `.env`, not in git. |

`DOMAIN_STRICT_CATEGORIES` is **not** read from the environment. Configure it in `config/settings.py` (see [Domain-strict categories](#domain-strict-categories)).

## Project layout

```
src/gmail_inbox_triage/
  main.py                 CLI entry point (parse, compose, run)
  config/settings.py      Env + fixed categories
  domain/                 Models, ports, heuristic rules, guardian models
  application/            Pipeline, agents, build_heuristic_filter()
  adapters/
    gmail/                OAuth, repository, label manager
    llm/                  Shared prompts, JSON parse, provider factory
    lmstudio/             LM Studio (OpenAI-compatible) classifier
    ollama/               Ollama classifier
tests/                    Heuristic filter, guardian, pipeline, LLM helpers
```

Hexagonal layout: domain ports (`EmailRepository`, `EmailClassifier`, `LabelManager`) with Gmail, LM Studio, and Ollama adapters. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the live pipeline, ports, and how to add a heuristic or LLM backend.

How to contribute: [CONTRIBUTING.md](CONTRIBUTING.md). Security reports: [SECURITY.md](SECURITY.md).

## Tests

```bash
pytest
```

Coverage is focused on the heuristic filter, protection rules, deletion guardian, and LLM parsing (no live Gmail/LLM required).

## License

MIT. See [LICENSE](LICENSE).
