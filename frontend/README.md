# Support Copilot console

A React and TypeScript console for the portfolio-support-copilot backend. The customer portal accepts anonymous support requests. Its optional customer lookup lists orders, attaches an order to a request, and shows refund status. The employee area at `/employees` monitors recent runs, handles refund approvals, edits demo business data, and sets the daily run limit.

## Run locally

`docker compose up --build` from the repository root builds this console into an nginx image and serves the complete product at `http://localhost:8000`. nginx forwards `/api/` to the FastAPI server, so the API documentation is at `http://localhost:8000/api/docs`. If port 8000 is busy, use `APP_PORT=8001 docker compose up --build`.

For Vite development, start the Compose stack, then run:

```sh
cd frontend
npm install
npm run dev
```

The Vite server forwards `/api` to the stack's nginx at `http://localhost:8000`. Set `API_PROXY_TARGET=http://localhost:8001 npm run dev` when the stack uses another port. Copy `.env.example` to `.env` for the `VITE_` settings. Vite puts them in the JavaScript every visitor downloads, so they never hold secrets.

## Mock mode

Run `VITE_MOCK_API=1 npm run dev` to use canned browser-side data without a backend. Submit a message containing `refund` to create a paused run, then review it in the employee approval inbox. The mock also supplies recent runs, editable business data, and the daily run limit setting. It uses the same current contract as the backend.

## Build and test

```sh
npm run build
npm test
```

The endpoint shapes consumed by the console are documented in [API.md](API.md). [`api-contract.json`](api-contract.json) is shared with backend contract tests so backend response fields and console types cannot silently drift.
