# Repository guidance

## Agent skills

### Issue tracker

Use this repository's GitHub Issues for specs and work. See `docs/agents/issue-tracker.md`.

### Triage labels

Use the five Pocock roles described in `docs/agents/triage-labels.md`.

### Domain docs

Use a single domain context. See `docs/agents/domain.md`.

## Workflow

- Read the README and relevant existing docs before changing anything.
- Read the applicable skill in `.agents/skills/` or at the pinned upstream source listed in `docs/agents/pocock-source.md`. Follow its process and record what actually ran.
- Use `grill-with-docs` for unresolved design decisions, `to-spec` for agreed requirements, and `to-tickets` for small testable issues when those skills are available.
- Use `implement`, `tdd`, and `code-review` for behavior changes. Agree on public test boundaries before writing tests. Use `diagnosing-bugs` for reproducible defects.
- Use `pr` for pull request evidence and `handoff` for unfinished work. Use `retro` when reviewing a completed session.
- Keep changes small. Run relevant checks and report exact commands and outcomes. Never claim unrun checks passed.
- Keep secrets and sensitive data out of issues, logs, and commits.

`tests/test_api.py` checks the health endpoint. Add separate inference behavior tests when changing inference, and review the model card and architecture docs. Check the actual CI location before claiming checks ran. The existing basic test alone provides little behavioral coverage.

## Skill source

See `docs/agents/pocock-source.md` for the pinned upstream revision and installation scope.
