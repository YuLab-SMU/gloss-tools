<!-- reviewed-through: initial (2026-12-30) -->
# Lessons from merged work

Maintained by nightly commit reviews (`/nightly-review`). Read this before
changing code. Keep under **250 lines**.

Promotion & decay rules:
- **Seen 3× on separate days** -> promote via `/correct` into architecture,
  lint/type, test, or [docs/code-standards.md](docs/code-standards.md), then
  move the entry under `## Promoted` (or delete if structurally impossible).
- **Last hit > 90 days ago** -> archive into `docs/lessons-archive.md` via
  `devflow archive-lessons .`.

Format for every entry:
```markdown
- **<One-sentence actionable rule>** <Which commit/issue broke and its consequence>
- <Fix commit SHA / PR>
- Done right: <Example commit or pattern that did it cleanly>
- Seen N× (YYYY-MM-DD, YYYY-MM-DD).
```

## Active lessons

<!-- Add real project lessons discovered by nightly reviews here. -->

## Promoted

<!-- Record lessons promoted to docs/code-standards.md or automated checks. -->
