# UrjaNetra frontend

React, TypeScript and Vite dashboard for the UrjaNetra prototype. See the repository `README.md` for setup, and `DESIGN.md` for the visual design.

| Command                | What it does                                                            |
| ---------------------- | ----------------------------------------------------------------------- |
| `npm run dev`          | Starts Vite on port 5173 and proxies `/api` to the backend on port 8000 |
| `npm run lint`         | Runs ESLint                                                             |
| `npm run typecheck`    | Runs the TypeScript compiler without emitting files                     |
| `npm test`             | Runs the Vitest suite once                                              |
| `npm run build`        | Type-checks and builds the production bundle into `dist/`               |
| `npm run format:check` | Checks formatting with Prettier                                         |
| `npm run api:types`    | Generates `src/api/schema.d.ts` from `openapi.json`                     |
