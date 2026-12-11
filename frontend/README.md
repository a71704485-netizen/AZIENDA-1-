# frontend (fastapi-vite-shadcn)

React 19 + JavaScript on **Vite**, Tailwind CSS **v4** via `@tailwindcss/vite` (theme tokens live in
`src/index.css` under `@theme`; there is no `tailwind.config.js`/`postcss.config.js`), shadcn/ui (Radix),
react-router-dom, axios, TanStack Query (`QueryClientProvider` mounted in `src/index.js`, client in
`src/lib/queryClient.js`).

Same conventions as the classic `shadcn` (fastapi_react_mongo_shadcn) template: JSX lives in `.js` files (`src/index.js`,
`src/App.js`), the `@/*` alias maps to `src/*`, and the frontend reads
`REACT_APP_BACKEND_URL` from `frontend/.env` as the development proxy target.

For local setup, copy `frontend/.env.example` to `frontend/.env` and set the backend URL.
Copy `backend/.env.example` to `backend/.env` and replace its placeholders with your local
database connection and private credentials. Never commit the populated `.env` files.
During Vite development, API requests use the same-origin `/__api` path and are proxied to
`REACT_APP_BACKEND_URL`; this lets remote workspace previews reach the backend without the
browser trying to connect to its own `localhost`. Production builds use the same-origin `/api`
route, which the deployed host proxies to the backend; they do not embed a machine-local backend
URL in browser assets.

## Local Ollama in the deployed AI Agent

The AI Agent calls Ollama from the user's browser at `http://127.0.0.1:11434`; ERP context and tool execution remain behind the authenticated backend. Install the selected model locally and allow only the exact HTTPS origin of the deployed app with Ollama's `OLLAMA_ORIGINS` setting. On macOS, set that variable for the Ollama desktop app, quit and reopen Ollama, then reload the ERP page. Keep Ollama bound to loopback; do not expose port `11434` to the network or use a wildcard origin.

Common greetings, latest-record lookups, today's financial lists, clearly formatted expense proposals, explicit product-price lookups, and size-specific stock requests use a deterministic fast path without local model inference. Adding a product and changing stock quantities still create ERP proposals and require explicit confirmation. Fast-path requests combine session preparation and tool execution into one backend round trip; refreshing the conversation list does not delay the reply.

The browser asks Ollama to keep the selected model loaded for 30 minutes after its last request. This helps avoid model reload delays after short pauses, at the cost of keeping the model's memory allocated.

## Scripts

- `yarn start` / `yarn dev` — Vite dev server on port 3000 (supervisor runs `yarn start`)
- `yarn build` — production bundle into `build/`
- `yarn preview` — serve the production bundle locally

Hot reload is enabled via Vite HMR and polling, so edits made in the current Emergent workspace
are reflected in its preview. HMR does not fetch commits from GitHub: pushing a commit, changing
branches, or opening the preview in a new browser tab does not synchronize the workspace checkout.
Before testing a GitHub change in Emergent, use its repository/source-control sync to select
`editfoto391-del/AZIENDA-1-` on `feature/multicompany-erp`, then verify the checked-out commit
matches the commit on GitHub. A browser refresh reloads the current workspace only. Restart the
`frontend` supervisor program after syncing if the preview did not pick up the changed files, and
always after changing `.env` or `vite.config.mjs`, or after installing dependencies (`yarn add`,
never npm). The Vite development server sends `Cache-Control: no-store`; if the workspace commit
matches but the page still looks old, reload the browser without cache before investigating the
preview runtime.

Visual edits: the packaged `@emergentbase/visual-edits` plugin tags `.jsx`/`.tsx`; because this
template keeps JSX in `.js`, `vite.config.mjs` stamps the same `x-*` metadata on `src/**/*.js`
before compiling the JSX (dev server only; `DISABLE_VISUAL_EDITS=true` turns it off).
