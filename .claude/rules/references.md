---
paths:
  - "{cclog,migrations,tests,config,schemas}/**/*"
  - "/{Makefile,Dockerfile,compose.yaml,alembic.ini,pyproject.toml,.env.example}"
---

# Reference comments
Every column, event field, rule and setting says where it comes from. Columns say it in `comment=`, so it is saved in Postgres too. Ordinary code gets no reference.

- `Source:` then a link to the exact section of the official page, `undocumented` if no page describes it, or `ours` for a value this app makes.
- `CCA:` then the Claude Certified Architect exam guide's task and lines, such as `CCA: 1.1; cca-f 225-226`. Never quote the guide.
