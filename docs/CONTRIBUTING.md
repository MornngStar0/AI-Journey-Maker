# Contributing Guide — AI Journey Maker

## Branching & Commit Convention

- `main`: Production-ready releases.
- `develop`: Integration branch.
- `feature/<scope>-<desc>`, `fix/<scope>-<desc>`, `chore/<scope>-<desc>`.
- Follow Conventional Commits: `feat(auth): ...`, `fix(capture): ...`, `docs: ...`, `test(security): ...`.

## Pull Request Checklist

1. Run backend tests (`pytest`), type checks, and frontend lint/build (`npm run lint && npm run build`).
2. Never commit `.env`, API keys, customer media, or raw credentials.
3. Add Alembic migrations for any SQLAlchemy model changes.
4. Update `docs/IMPLEMENTATION_STATUS.md` and `docs/CHANGELOG.md` for significant changes.
