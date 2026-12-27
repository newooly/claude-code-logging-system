---
paths:
  - "migrations/**/*"
  - "cclog/**/*.py"
  - "tests/**/*"
  - "/alembic.ini"
---

# Database
- Use SQLAlchemy models and Alembic migrations, not hand-written SQL. Short SQL expressions inside constraints are fine. Review every drafted migration by hand.
- Migration 001 creates the raw event tables only. Every later change goes in a new migration.
- Name every constraint through the one naming convention.
