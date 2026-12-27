# Contributing to QuickStock AI

Thanks for checking out QuickStock AI! Contributions that improve forecasting rigor, shopkeeper usability, multilingual support, or test coverage are very welcome.

## Development Workflow

1. Fork the repository and create a feature branch:
   ```bash
   git checkout -b feat/your-feature-name
   ```
2. Keep commits small and descriptive using Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
3. Verify checks locally before opening a pull request:
   - **Backend:** `cd backend && pytest --cov=app --cov=ml --cov-fail-under=70`
   - **Frontend:** `cd frontend && npm test && npm run typecheck && npm run build`
4. Rules to always follow:
   - Never commit `.env` files, API keys, raw datasets (`backend/data/raw/`), or files over 50 MB.
   - Never invent metrics — regenerate `docs/METRICS.md` via `python -m ml.train` and `python -m app.services.backtest`.
   - Keep synthetic data clearly labeled as `SYNTHETIC`.

## Reporting Bugs or Ideas

Use the issue templates under `.github/ISSUE_TEMPLATE/`.
