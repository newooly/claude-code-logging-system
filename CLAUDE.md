# cclog
Records every Claude Code session, turn, message, tool call and result in a Postgres database on this machine. Everything runs and is stored locally.

## Commands
`README.md` has every command: set up, start, migrate and check.
- The formatting check, the lint check and the tests must pass before work is called done. The tests need Postgres running, and use their own database, `test-cclog`.
- Run Python with `uv run --locked`, never the system `python3`, so the locked versions are used.
- Change packages with `uv add` or `uv remove`, pinned to an exact version. Never edit `uv.lock` by hand.

## Repo Rules
- Only the product belongs here: the app, migrations, tests, schemas, config templates, build files, user docs and these Claude Code rules.
- No names, emails, tokens, personal paths, exam guide text or real session content, in code, comments or tests.
- Secrets stay in files git ignores. Templates hold no tokens or personal paths.
- Tests use small invented rows written in the test.
