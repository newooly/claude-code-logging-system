---
paths:
  - "migrations/**/*"
  - "cclog/**/*.py"
  - "tests/**/*"
  - "postgres/**/*"
  - "/alembic.ini"
---

# Database
- Use SQLAlchemy models and Alembic migrations, not hand-written SQL. Short SQL expressions inside constraints are fine. Review every drafted migration by hand.
- Models can't express users or rights, so those are SQL: `postgres/` creates the users before the first migration, and migrations grant their rights.
- Migration 001 creates the raw event tables only. Every later change goes in a new migration.
- Name every constraint through the one naming convention.
