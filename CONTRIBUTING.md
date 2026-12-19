# Contributing to DocLedger

Thank you for contributing to **DocLedger**! Please follow these guidelines to keep contributions clean and easy to review.

## Local Development Setup

### Backend (FastAPI + Python)
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Run backend tests:
```bash
cd backend
pytest
```

### Frontend (Next.js)
```bash
cd frontend
npm install
npm run dev
```

Run lint / build checks before opening a PR:
```bash
cd frontend
npm run lint
npm run build
```

## Pull Request Process

1. Create a focused branch from `main` (e.g. `feat/ocr-fix`, `docs/setup-guide`).
2. Keep commits small and descriptive.
3. Ensure backend tests (`pytest`) and frontend checks (`npm run lint`) pass.
4. Open a Pull Request against `main` with a clear summary of your changes.
