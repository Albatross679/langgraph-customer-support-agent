# Project agent memory

This file is the project's committed home for project-intrinsic agent knowledge: build, test, release, architecture, and sharp-edge notes that should travel with the code.

- The architecture, layout, local stack, API contract, and validation commands are authoritative in `README.md`.
- The code follows Qifan's Python conventions in `/Users/qifanwen/Desktop/Vault1/Learning/tradition/tradition.ipynb`: one folder per process, features split into routes or jobs, `*_actions.py`, `logic.py` and one infrastructure class per outside system, Pydantic models between functions, and `os.environ["X"]` after `load_dotenv()`.
- Each Python process (`server/`, `worker/`, `evaluation/`, `e2e/`) validates with `uv run ruff check . && uv run ruff format --check . && uv run pytest` from its folder. Infrastructure tests skip unless `TEST_DATABASE_URL` and `TEST_REDIS_URL` are set.
- Run-related models are copied between `server/runs/models.py` and `worker/runs/models.py`. Change both, and `e2e/test_shared_models.py` checks they match.
- Schema changes are new files in `db/migrations/` and must work with the previous release, which a rollback runs again.
- The React console is in `frontend/`; use `npm test` and `npm run build`, and see `frontend/API.md` for its backend contract.
- Terraform, the release Compose file and the promotion scripts are documented in `infra/README.md`.
- Add durable project-specific notes here as they are discovered through real work.

## Maintaining this file

Keep this file for knowledge useful to almost every future agent session in this project.
Do not repeat what the codebase already shows; point to the authoritative file or command instead.
Prefer rewriting or pruning existing entries over appending new ones.
When updating this file, preserve this bar for all agents and keep entries concise.
