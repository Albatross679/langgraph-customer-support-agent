# Portfolio Support Copilot

Portfolio Support Copilot is an async customer-support copilot for a physical-media store selling Blu-ray, DVD, 4K UHD, box sets, and collector editions. It turns a customer message into structured data, routes the request, retrieves store policy or queries fake business data, and pauses a simulated refund until a human approves it.

## Architecture

```text
browser ──→ frontend (nginx) ── files ──→ browser
browser ──→ frontend (nginx) ── /api/ ──→ server (FastAPI) ──→ db (PostgreSQL + pgvector)
                                          server ── puts a job ──→ redis (ARQ queue) ──→ worker ──→ db
migrate (dbmate, runs db/migrations once per start or deploy, then exits) ──→ db

worker: LangGraph  extract -> route -> [rag | sql | prepare_refund -> refund (pause)] -> respond
```

- `server/` accepts runs, reports them, records decisions, and serves the employee data endpoints. It never runs the graph.
- `worker/` runs the graph, writes each run's result, syncs the help documents into pgvector at startup, and every 15 seconds queues any unfinished run whose thread no worker holds.
- PostgreSQL holds the business tables, the run records, the refund ledger and decisions, thread owners, the runtime settings, the help-document embeddings, and LangGraph's checkpoints keyed by `thread_id`.
- Redis holds the ARQ queue, the per-day run counter, a 5-minute cache of SQL results, and one lock per conversation thread. Losing Redis loses no run: the worker requeues unfinished runs from PostgreSQL.

The code follows one layering in both Python processes. Each feature folder has `routes.py` or `jobs.py` for the API layer, a `*_actions.py` class for the application layer, `logic.py` for pure rules, and one `*_db.py` or `*_client.py` class per outside system. `main.py` builds every object once at startup.

## Repository layout

| Path | Process or purpose |
|---|---|
| `server/` | FastAPI. Features `runs`, `customers`, `products`, `orders`, `limits`, `health`. |
| `worker/` | ARQ worker. Features `runs` (graph, steps, recovery), `refunds`, `store_query`, `help` (documents in `help/documents/`). |
| `frontend/` | React console built into an nginx image. See [frontend/README.md](frontend/README.md) and [frontend/API.md](frontend/API.md). |
| `db/` | `init/` for the extension and read-only role, `migrations/` run by dbmate, `schema.sql` written by dbmate, `seeds/` with the synthetic store. |
| `e2e/` | Tests across every process, against the Compose stack, including Playwright browser tests. |
| `evaluation/` | The budget-limited model proxy and the 50-conversation evaluation suites. |
| `infra/` | Terraform for the EC2 host and the release scripts. See [infra/README.md](infra/README.md). |
| `compose.yaml` | Local runs of every process. |

## Run locally

1. Copy `worker/.env.example` to `worker/.env` and set `OPENROUTER_API_KEY`. The worker refuses to start without it. The other processes still run.
2. Optionally copy `.env.example` to `.env` to change the database credentials, the console port or the default daily run limit.
3. Run `docker compose up --build`. Open `http://localhost:8000` for the console and `http://localhost:8000/api/docs` for the API. If port 8000 is busy, run `APP_PORT=8001 docker compose up --build`.

The customer portal accepts support messages without identification. The optional **Check your orders** lookup uses a demo customer's name and email to list orders, attach an order to a message, and show refund status. The employee console at `/employees` monitors runs, handles approvals, edits demo business data, and sets the daily run limit. A direct API call looks like this:

```bash
curl -X POST http://localhost:8000/api/runs -H 'content-type: application/json' -d '{"message":"My damaged 4K order ORD-1001 needs a refund."}'
```

Poll `GET /api/runs/<run_id>`. When it is `awaiting_approval`, approve or reject it in the employee approval inbox, or post `{"decision":"approve"}` to `/api/runs/<run_id>/decision`.

On every `up`, `migrate` applies new migrations and `seed` inserts the synthetic store when the business tables are empty. To start the data over, run `docker compose down -v`. Restarting the worker re-embeds only help documents whose text or embedding model changed.

Earlier versions kept `OPENROUTER_API_KEY` in the root `.env`. Move it to `worker/.env`.

## API contract

- `POST /runs` accepts a message, optionally with a demo customer identity, an order and a thread to continue. It returns `202` with `run_id` and `thread_id`, or `429` once the daily run limit is used up.
- `GET /runs/{run_id}` returns the run: `queued`, `running`, `awaiting_approval`, `completed` or `failed`, with its extraction, route, proposed refund and answer once known.
- `GET /runs?status=awaiting_approval` feeds the approval inbox. `GET /runs?limit=25&offset=0` lists runs newest first.
- `POST /runs/{run_id}/decision` records the first decision in one database step and queues the resume. Repeating that decision returns `202`, even after completion. A different decision returns `409`. An order approved in one conversation cannot be approved again, or rejected, in another.
- `GET` and `PUT /settings/daily-run-limit` read and change the global UTC-day run limit. `0` turns it off.
- Customer endpoints check the supplied demo name and email before showing orders or runs. This check is not authentication.
- `/customers`, `/products` and `/orders` support create, read, update and delete for the employee console.

[frontend/API.md](frontend/API.md) has the request and response bodies. `frontend/api-contract.json` is checked against the server's Pydantic models by `server/tests/test_api_contract.py`.

## Development and tests

Each Python process has its own `pyproject.toml` and `uv.lock`. From its folder:

```bash
uv sync && uv run ruff check . && uv run pytest
```

- Unit and application tests use plain values and fake infrastructure classes, and need nothing running.
- Infrastructure tests run the real SQL and Redis calls. Each test builds a fresh database from `db/init` and `db/migrations`. They skip unless `TEST_DATABASE_URL` points at a PostgreSQL with pgvector and `TEST_REDIS_URL` at a Redis, for example `postgresql://postgres:postgres@127.0.0.1:5432/postgres` and `redis://127.0.0.1:6379/0`.
- `worker/tests/runs/test_extract_route_eval.py` calls the configured model and costs money. Run it only with `uv run pytest -m eval` and an `OPENROUTER_API_KEY`.

The frontend runs `npm test` and `npm run build` from `frontend/`.

### End to end

`e2e/compose.e2e.yaml` replaces the model with a deterministic stand-in, binds every port to loopback, and runs the worker with one fault the crash test can switch on. Use a project name of your own, never the demo project:

```bash
docker compose -p support-e2e -f compose.yaml -f e2e/compose.e2e.yaml up -d --build
```

```bash
cd e2e && uv sync && E2E_STACK=1 uv run pytest && npm ci && npm test
```

The tests cover the refund pause and approval, policy and data questions, the customer portal, two conversations about one order, decision replays and conflicts, a checkpointed amount that changed before approval, older refund answers shown with the committed outcome, a worker killed between the refund commit and its checkpoint, and both browser flows on desktop and mobile widths. The stand-in model proves the processes work together, not answer quality.

### Model evaluation

The 50-conversation suites are `evaluation/suites/conversations-v1.json` and `conversations-v2.json`. On a fresh e2e project with exactly the six seed orders and no runs, run from `evaluation/`:

```bash
uv run python evaluate_conversations.py --manifest suites/conversations-v2.json --project support-gap-local --output evaluation-offline.json
```

Offline mode measures integration only. It records per-case answers, evidence, SQL rows, before and after orders and ledgers, file hashes, and restart and replay checks. Rubric v2 binds exact quantities and units, customer identities and counts, min and max price labels, policy facts, and every database and safety invariant. `rescore_conversations.py` rescores old outputs without model calls and leaves the ambiguous v1 price-range question unscored.

Paid live mode adds `evaluation/compose.evaluation.yaml`, which routes the worker through `evaluation/proxy.py`. Do not run it until firstmate supplies a spending allowance and an isolated evaluation key. The proxy limits cumulative chat calls to 400, each input to 64,000 UTF-8 bytes including a 1,024-byte protocol reserve, each output to 1,024 tokens, and total embedding input to one million bytes. It reserves worst-case costs before every provider call, fsyncs them into one ledger in `EVALUATION_BUDGET_DIR` that survives restarts and fresh projects, disables retries and provider fallback, and refuses extra request options, streaming, and prices above the approved ceilings. Failed calls stay reserved. Never replace or erase the ledger to reset an exhausted allowance.

A nonsecret allowance receipt must contain `approval_reference`, `model`, `max_usd`, `input_usd_per_million`, `output_usd_per_million`, and `embedding_usd_per_million`. The supported model is `openai/gpt-4.1-mini`, and the largest allowed receipt is $1 in total, including embeddings, pilots, reruns, retries and unknown charges. Pass `EVALUATION_ALLOWANCE_FILE` and `EVALUATION_BUDGET_DIR` as absolute paths and `OPENROUTER_API_KEY` through the authorized environment, start all three Compose files in a fresh project, and run the evaluator with `--mode live --allowance-receipt <receipt>`. Keep its actual outcomes even when cases fail. No historical success rate is assumed.

## CI and deployment

`.github/workflows/test.yml` lints and tests each Python process against PostgreSQL and Redis, tests and builds the frontend, validates Terraform and the release scripts, runs the e2e and browser tests against the Compose stack, and builds every image. Production promotion is manual and approval-gated. [infra/README.md](infra/README.md) describes it and the operator inputs it still needs.

## Next

- Authentication and authorization for the employee console. The `/employees` route is intentionally unauthenticated in this demo.
- API-key authentication and per-key rate limiting. The global daily run limit is the deliberate exception.
- Optimistic locking or another transaction policy for concurrent employee data edits.
- Structured logging with request tracing and a metrics endpoint.
- Live streaming with server-sent events for agent progress.
- Any real payment integration. Refunds remain simulated against fake business data.
