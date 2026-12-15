# Changelog

All notable changes to atiende are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-15

### Added

- Answers only from Markdown help pages, with a citation for every answer. Sections come from `##` and `###` headings, with optional `<!-- url: -->` and `<!-- asked: -->` comments.
- Pure-Python BM25 search with a coverage check, and light English and Spanish stemming, so it hands off instead of guessing.
- Handoff to a person with a message in the customer's language, an email form and a Slack or Discord webhook.
- Gap list (`atiende gaps`): unanswered questions grouped by wording and sorted by how often they were asked, closed on their own once the pages answer them.
- `atiende teach`: turns an approved answer into a new help section and a regression check.
- `atiende check`: re-asks every approved question, for CI.
- Optional OpenAI-compatible model (Ollama, OpenAI and others). Answers must cite a real source and every number must appear in it, or atiende quotes the pages instead.
- `atiende serve`: HTTP API, rate limit, CORS allowlist, a demo page and an embeddable chat widget in vanilla JavaScript.
- Masking of card numbers, emails and phone numbers before a question is saved.
- Examples: an online coffee shop in English and a hardware store in Spanish.
- CI on Python 3.10 to 3.14 on Linux, plus macOS and Windows, widget tests and an end-to-end check of the examples.

[Unreleased]: https://github.com/victorbarrera1/atiende/compare/v0.1.0...develop
[0.1.0]: https://github.com/victorbarrera1/atiende/releases/tag/v0.1.0
