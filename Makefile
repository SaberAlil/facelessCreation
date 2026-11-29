.PHONY: run test

# Backend (http://127.0.0.1:8000) + dashboard (http://localhost:4200); Ctrl+C stops both
run:
	@bash scripts/run.sh

# Backend and frontend tests
test:
	cd backend && $(HOME)/.venvs/app/bin/pytest -q
	cd frontend && npx ng test --watch=false
