## What and why

<!-- What changed, and the problem it solves. Link the issue. -->

## How it was verified

- [ ] Tests added or updated first (TDD), and they fail without the change
- [ ] `cd backend && uv run pytest`
- [ ] `cd webapp && bun test && bun run build` (if webapp changed)
- [ ] `cd site && bun test && bun run build` (if site changed)
- [ ] Manual check: <!-- describe what you did, viewports for UI changes -->

## Checklist

- [ ] No brand strings, domains or colors hardcoded; they come from `config/botconfig.json`
- [ ] New user-facing strings exist in all seven languages (`uz ru en kaa tg kk ky`)
- [ ] No credentials, tokens, personal data or mail contents in code, tests, logs or docs
- [ ] Docs updated if behavior or configuration changed
- [ ] `docs/contract.md` changes are agreed with maintainers
