# Contributing

Thanks for helping improve AVYRA.

## Before opening a pull request

1. Open an issue for larger feature requests or architectural changes.
2. Keep changes focused and document their user-facing impact.
3. Add or update tests for bug fixes and new logic.
4. Run compile checks, pytest, and Ruff locally.
5. Update documentation when behavior, configuration, or scoring changes.
6. Never include .env, real API keys, private documents, databases, or copyrighted PDFs.

## Pull request checklist

- [ ] The change has a clear purpose and scope.
- [ ] Tests have been added or updated.
- [ ] Compile checks pass.
- [ ] Pytest passes.
- [ ] Ruff passes.
- [ ] Documentation and changelog are updated where applicable.
- [ ] No secrets or user research files are included.

## Commit messages

Use concise conventional-style messages, for example:

- feat: add citation expansion
- fix: sanitize xlsx cell values
- docs: clarify evidence score limitations
- refactor: separate provider adapters
