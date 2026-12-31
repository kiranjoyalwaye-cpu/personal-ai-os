# Changelog

Notable project changes are recorded here. The project will maintain release notes as tagged versions are published.

## Unreleased

- Added transparent SPDX licensing notices, source-only archive fingerprints, and an official GitHub Actions provenance workflow.

- Prepared the repository for community contributions with MIT licensing, contribution and conduct guides, security reporting instructions, support and accessibility documentation, roadmap, issue forms, and a pull request template.
- Added dependency-update configuration and contributor ownership guidance.
- Optimized the ambient UI with lazy collection loading and 50-record pages; compact agent history summaries avoid transferring full runs.
- Added query-ranked, read-only agent/model recall, bounded opt-in model context and per-stage time budgets, and cached control-state checks. Existing storage, review and full-history APIs remain compatible.
- Added synthetic performance benchmark and regression coverage for collection paging, context boundaries, and pause controls.

## v1 baseline (2026-12-31)

- Local JSON-backed memory, identity, and goals with audit history, explicit decay, and snapshot rollback.
- Six-role reasoning pipeline with offline mode, optional model integration, pause/resume, persistent override, and owner-reviewed proposals.
- Warm, accessible, voice-first desktop and compact workspace, local session-only media previews, text fallback, and model-context consent.
- Archive and agent control room, CLI and API interfaces, Python 3.10–3.13 CI, and Chromium smoke tests.

This baseline describes the implemented v1 feature set; it is not a claim that a GitHub release tag already exists.
