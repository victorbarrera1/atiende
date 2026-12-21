# atiende

**A customer support bot that only answers from your help pages.** It quotes the section it used, hands the question to a person when your pages don't say it, keeps a list of everything it couldn't answer, and learns from the answers you approve. No API key needed. Plug in any OpenAI-compatible model (Ollama included) if you want answers in its own words.

[![ci](https://github.com/victorbarrera1/atiende/actions/workflows/ci.yml/badge.svg)](https://github.com/victorbarrera1/atiende/actions/workflows/ci.yml)
[![license MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20macOS%20%7C%20Windows-lightgrey)

![demo of atiende: a cited answer, a handoff, the list of gaps, teaching an answer and the checks passing](docs/demo.gif)

```bash
pip install git+https://github.com/victorbarrera1/atiende   # not on PyPI yet
atiende init          # settings, a knowledge folder and a checks file
atiende serve         # API + chat widget on http://127.0.0.1:8765
```

## Why

Small shops want a chat bubble that answers "how long does shipping take?" at 2 a.m. The usual options have three problems:

- **They guess.** A bot that invents a refund policy or a price is worse than no bot. Most chatbot kits let the model answer from its own memory when your docs are silent.
- **The useful part is paid.** Knowing *which questions your help pages don't answer* is the report that makes support better, and it usually sits in the paid plans of hosted help desks.
- **Nothing keeps answers from breaking.** You fix the docs for one question, and a week later an edit breaks the answer to another one. Nobody notices until a customer does.

atiende is one small Python package with no required dependencies. Your Markdown help pages are the only thing it trusts.

## What it does

| | |
|---|---|
| **Answers with a citation** | Every answer comes from one or more sections of your pages, with a link to them. |
| **Hands off when unsure** | If the best section doesn't cover the question well enough, it says so, asks for the customer's email and pings your team (Slack or Discord webhook). |
| **A list of gaps** | Every handoff lands in `atiende gaps`, grouped by wording and sorted by how often people asked. |
| **Teach once** | `atiende teach <id> --answer "..."` writes the answer into `knowledge/answers.md` as a new section, with every wording customers used. |
| **Regression checks** | Each taught answer also becomes a check. `atiende check` re-asks them all and fails in CI if an edit breaks one. |
| **Works with no model** | Out of the box it quotes the best sentences of the matching section (BM25 search, pure Python). Nothing leaves your server. |
| **Optional model, kept on a leash** | With a model set, answers must cite a real source and every number in them must appear in those sources. Otherwise atiende falls back to quoting. |
| **English and Spanish** | Detects the customer's language for the handoff message and the widget. |
| **Drop-in widget** | One `<script>` tag. Shadow DOM, no framework, no cookies. |
| **Privacy by default** | Card numbers, emails and phone numbers are masked before a question is saved. |

## Quick start

**1. Create a project**

```bash
mkdir help-bot && cd help-bot
atiende init --name "Northbean Coffee"
```

**2. Add your help pages** to `knowledge/` as Markdown. Each `##` or `###` heading becomes a section the bot can cite:

```markdown
# Shipping
<!-- url: https://northbean.example/help/shipping -->

## How long does delivery take?
<!-- asked: when will my order arrive -->

Orders placed before 14:00 leave our roastery the same day. Delivery takes
1 to 2 business days in Santiago and 2 to 5 business days in the rest of Chile.
```

`<!-- url: -->` adds a link to every citation from that page. `<!-- asked: -->` lists other ways customers word the question.

**3. Ask it something**

```console
$ atiende ask "How long does shipping take to Valparaíso?"
Orders placed before 14:00 leave our roastery the same day. Delivery takes 1 to 2 business days
in Santiago and 2 to 5 business days in the rest of Chile.
[1] Shipping > How long does delivery take? (https://northbean.example/help/shipping#how-long-does-delivery-take)

$ atiende ask --why "Do you sell gift cards?"
I don't want to guess on this one, so I've passed your question to a person on our team. Leave your email and they'll get back to you.
why: best section covers 33% of the question (missing: sell, gift)
```

**4. Close the gaps**

```bash
atiende gaps                                   # most asked first
atiende teach 2bedfb --answer "Yes! Digital gift cards from \$10.000 to \$100.000 CLP."
atiende check                                  # every approved answer still works
```

`atiende gaps` also closes on its own any gap your pages answer now, for example after you edit them by hand.

Try the two ready-made examples: [`examples/coffee-shop`](examples/coffee-shop) (English) and [`examples/ferreteria`](examples/ferreteria) (Spanish).

## Put it on your site

```bash
atiende serve --host 0.0.0.0 --port 8765
```

```html
<script src="https://help.example.com/widget.js" data-title="Help" defer></script>
```

| Attribute | Meaning |
|---|---|
| `data-title` | Text in the header of the chat panel |
| `data-lang` | `en` or `es`. By default the browser's language |
| `data-color` | Accent color, for example `#0f766e` |
| `data-open` | `true` to start with the panel open |

Run it behind your usual HTTPS reverse proxy (Caddy, nginx) and set `allowed_origins` to your site.

### HTTP API

| Method | Path | Body | Returns |
|---|---|---|---|
| `POST` | `/api/ask` | `{"question": "..."}` | `answered`, `text`, `language`, `sources`, `confidence`, and `handoff` (an id when it handed off) |
| `POST` | `/api/handoff` | `{"id": "<handoff id>", "contact": "ana@example.com"}` | `{"ok": true}` and a webhook to your team |
| `GET` | `/widget.js` | | the widget |
| `GET` | `/healthz` | | `{"ok": true, "sections": 13}` |
| `GET` | `/` | | a demo page with the widget |

```json
{
  "answered": true,
  "text": "Orders placed before 14:00 leave our roastery the same day. ...",
  "language": "en",
  "sources": [
    {
      "id": "shipping.md#how-long-does-delivery-take",
      "title": "Shipping > How long does delivery take?",
      "url": "https://northbean.example/help/shipping#how-long-does-delivery-take"
    }
  ],
  "confidence": 0.75,
  "handoff": null
}
```

## Settings

Everything lives in `atiende.toml`. Every key is optional.

```toml
name = "Northbean Coffee"
knowledge = "knowledge"      # folder with .md, .markdown or .txt pages
language = "auto"            # "auto", "en" or "es"
min_coverage = 0.6           # share of the question a section must cover
min_score = 0.5              # minimum search score
top_k = 3                    # sections passed to the model

[handoff]
webhook_url = "https://hooks.slack.com/services/..."   # Slack or Discord
# message_en = "..."
# message_es = "..."

[server]
allowed_origins = ["https://northbean.example"]
rate_limit = 20              # questions per minute per IP

[llm]
model = "llama3.1:8b"
base_url = "http://localhost:11434/v1"   # any OpenAI-compatible endpoint
api_key_env = "OPENAI_API_KEY"           # read from the environment, never from the file
```

With a model set, `--offline` on `ask`, `serve` and `check` goes back to quoting. If the model is down or slow, atiende quotes instead of failing.

## How it decides

1. The question and every section are split into words, folded (accents, case) and reduced to a stem in English or Spanish.
2. BM25 ranks the sections. For the best one, atiende measures **coverage**: how much of the question's weight the section contains. Words that appear nowhere in your pages count against it.
3. Below `min_coverage` or `min_score`, it hands off. The `--why` flag shows the numbers and the missing words.
4. Above them, it either quotes the most relevant sentences or asks the model, which must answer only from the numbered sources and cite them. An answer with no valid citation, or with a number not found in its sources, is thrown away.

The thresholds are cautious on purpose: a handoff costs you one email, a wrong answer costs you a customer.

## Use it in CI

```yaml
- run: pip install git+https://github.com/victorbarrera1/atiende
- run: atiende check --offline
```

Commit `knowledge/` and `checks.json`. Keep `.atiende/` (the gap list and customer emails) out of git: `atiende init` adds it to `.gitignore`.

## Limits

- It is a question answering bot, not a help desk: there are no tickets, agents or chat history. The handoff goes to your webhook and you reply by email.
- Search is lexical. Synonyms your pages never use ("parcel" for "package") need an `<!-- asked: -->` line or a taught answer. That is also what keeps it from answering things it shouldn't.
- Only English and Spanish stems for now.
- The gap list is a JSON file. It's fine for thousands of questions, not for a large call center.

## Security

See [SECURITY.md](SECURITY.md) for what atiende stores, how it treats prompt injection and how to report a problem.

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
