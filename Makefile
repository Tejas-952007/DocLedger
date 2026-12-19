.PHONY: backend-dev backend-test frontend-dev frontend-lint

backend-dev:
	cd backend && uvicorn app.main:app --reload

backend-test:
	cd backend && pytest

frontend-dev:
	cd frontend && npm run dev

frontend-lint:
	cd frontend && npm run lint
