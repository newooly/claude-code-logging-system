# claude-code-logging-system
Unofficial Claude Code setup, tuned to the Claude Certified Architect exam guides first, then our own tested optimisations

The first part is **cclog**, which stores what Claude Code does in a Postgres database on your own Mac. So far the database and the collector, which receives what Claude Code sends, are built. It stores everything as received, in two raw tables.

Run every command from this folder.

## What you need
- [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/), open and running
- [uv](https://docs.astral.sh/uv/getting-started/installation/), to run the setup script and to check the code

## Connect Claude Code
This records **every** Claude Code session on your account, in every project: prompts, replies, file contents and any secrets in them.

```bash
uv run --locked python -m cclog.connect
```
It fills the blank secrets in `.env`, starts Postgres and the collector, and adds hooks and telemetry settings to `~/.claude/settings.json`. The token stays out of that file: it is in `~/.claude/cclog/`, which git ignores and only your account can read. Restart Claude Code afterwards.

The script prints where it saved your old settings. To disconnect, copy that file back over `~/.claude/settings.json` and restart Claude Code. This also undoes later changes to your settings.

## Set up by hand
The script does this for you.

Make your settings file. Change a port in it if 15432 or 14318 is taken:
```bash
cp -n .env.example .env
```

In `.env`, type a password for each database user, and the token that Claude Code will send to the collector. Use letters and numbers only, so every tool reads them the same. Nothing starts while one is blank. Then stop other accounts reading the file:
```bash
chmod 600 .env
```

Only your account can read `.env`, and git ignores it. The containers get these values as environment variables, so `docker inspect` shows them to anyone who can run Docker on this machine. Keep the three passwords: the database only accepts the ones it was first started with.

Make the folders for Claude Code's request and response files. They hold whole conversations, so only your account can open them, and git ignores them:
```bash
mkdir -p ~/.claude/cclog/api ~/.claude/cclog/copy && echo '*' > ~/.claude/cclog/.gitignore && chmod -R go= ~/.claude/cclog
```
Claude Code will write to `api`. The collector puts a copy of each complete file in `copy`.

## Start it
```bash
docker compose up --build --detach --wait
```
This starts Postgres, which creates the database users on its first start, then the collector, which brings the tables up to date before it receives anything. If a step fails, the command ends with an error, and the collector's log says why. Postgres and the collector keep running, and start again whenever Docker does. It is safe to repeat.

See the collector's own log. It holds errors and file names, never what Claude Code sent:
```bash
docker compose logs collector
```

Look at a table:
```bash
docker compose exec postgres psql -U cclog -c '\d+ hook_event_raw'
```

Stop everything and keep the data:
```bash
docker compose down
```
Adding `--volumes` to that command deletes the data for good.

## Migrations
A migration is one step that changes the tables. They are in `migrations/versions/`, and Postgres remembers the last one applied.

Apply all new ones. This is the same command that starts everything:
```bash
docker compose up --build --detach --wait
```

See which one the database is at:
```bash
docker compose run --rm collector python -m alembic current
```

To change the tables, edit `cclog/models.py`, then draft a migration with the next number and a short name:
```bash
uv run --locked --env-file .env alembic revision --autogenerate --rev-id 002 -m "what it changes"
```
Read the draft and correct it by hand, because Alembic misses some changes, such as rights. Fix its formatting with the last command on this page, then apply it. Never edit a migration that has already been applied: add a new one.

## Check the code
Start the database first. The tests build and use their own database, `test-cclog`, and never open the real one.

Check the formatting:
```bash
uv run --locked ruff format --check .
```

Check for mistakes:
```bash
uv run --locked ruff check .
```

Run the tests:
```bash
uv run --locked --env-file .env pytest -q
```

Fix the formatting and the simple mistakes:
```bash
uv run --locked ruff format . && uv run --locked ruff check --fix .
```
