---
paths:
  - "{cclog,migrations,tests,config,schemas,postgres}/**/*"
  - "/{Dockerfile,compose.yaml,alembic.ini,pyproject.toml,.env.example}"
---

# Reference comments
Every column, event field, rule and setting says where it comes from, or why we chose it. Columns say it in `comment=`, so it is saved in Postgres too. Ordinary code gets no reference.

- `Source:` then a link to the exact section of the official page, or `undocumented` if no page describes it.
- For our own choice, say why. Add `Source:` only if an official page says it is a good choice.
- `CCA:` then the Claude Certified Architect exam guide's task and lines, such as `CCA: 1.1; cca-f 225-226`. Never quote the guide.
