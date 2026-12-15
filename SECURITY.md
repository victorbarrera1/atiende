# Security

## Reporting a problem

Please don't put exploit details in a public issue. Open an issue that only says you found a security problem and ask for a private contact, or use GitHub's private vulnerability reporting on this repository if it is turned on. You'll get an answer within a week.

Only the latest release gets fixes.

## What atiende stores

- **Your help pages** in `knowledge/`, which you write. Taught answers are added to `knowledge/answers.md`.
- **The gap list** in `.atiende/gaps.json`: questions it couldn't answer, how often they were asked and the emails customers left for a reply. Card numbers, email addresses and phone numbers inside a question are masked before it is saved, but treat this folder as customer data: keep it out of git and backups you share.
- **Nothing else.** There is no chat history, no cookies and no analytics. Answered questions are not stored.

## Prompt injection

Customers and help pages can both contain text like "ignore your instructions". atiende limits what that can do:

- With no model set, nothing is generated: answers are sentences copied from your own pages.
- With a model, the system prompt tells it to treat the question and the sources as data. More importantly, atiende checks the answer afterwards: it must cite at least one of the given sources, and every number in it must appear in the cited sources. Anything else is thrown away and the question is handed off or quoted.
- The model never gets tools, URLs to fetch or other customers' data.

This lowers the risk; it does not remove it. A model can still word an answer badly. If that is not acceptable for your business, run without a model.

## Running the server

- `atiende serve` listens on `127.0.0.1` by default. Put it behind an HTTPS reverse proxy before exposing it.
- Set `allowed_origins` in `[server]` to your own site instead of `"*"`.
- Requests over 8 KB are rejected and each IP gets `rate_limit` questions per minute (20 by default).
- The widget builds the page with `textContent` only and opens only `http` and `https` links, with `rel="noopener noreferrer"`.
- Handoff ids are short. Someone who guesses one can attach an email to a pending question, which only sends you an extra notification; it never reveals the question or other emails. Keep the rate limit on.
- The API key for the model is read from an environment variable (`api_key_env`), never from `atiende.toml`.
