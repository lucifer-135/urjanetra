# CLAUDE.md

Working rules for UrjaNetra, our prototype for the Schneider Electric Yuva Yodha Energy Tech Hackathon 2026 (Challenge 04: Smart Manufacturing).

## Project documents

Read the documents that relate to your task before you change code.

- `PRD.md`: what the Phase 2 prototype must do, for whom, and how we measure success.
- `ARCHITECTURE.md`: system architecture, the approved tech stack (see rule 4), and how the components connect.
- `DECISIONS.md`: important technical decisions and the reasons for them.
- `PLAN.md`: implementation tasks in build order, with the tests for each task.
- `DESIGN.md`: visual design, screens, components and interface text.
- `HANDOFF.md`: context from the idea phase, including the model numbers and their sources. It is kept out of the repository.

## Working rules

1. PLAN FIRST
Read the PRD before coding. Explain the task back to me and outline the approach before changing code.

2. STAY IN YOUR LANE
Change only what I requested. No unrelated refactors, file renames, or cleanup.

3. SMALL STEPS
Build one feature at a time. Run the relevant tests and fix failures before moving on.

4. LOCK THE STACK
Use the approved stack and existing libraries. Ask for approval before adding or replacing a dependency.

5. CODEBASE EXPLORATION

- For codebase architecture, symbol discovery, call paths, and change-impact analysis, use codebase-memory-mcp first.
- Use list_projects and index_status to identify the correct indexed repository and verify freshness.
- Use search_graph, get_file_outline, get_code_snippet, and trace_path when relevant.
- If the repository is not indexed or the index is stale, index or refresh it before relying on graph results.
- Verify important findings against the actual source code.
- If MCP tools are unavailable or insufficient, fall back to normal file search and clearly state the limitation.

# Code Quality Standards

## Core Principles
- Write code for the next human who must maintain it.
- Prefer simple, explicit, conventional solutions over clever or unnecessarily abstract designs.
- Follow the existing project architecture, coding conventions, and naming patterns.
- Do not introduce dependencies unless they provide clear value.

## Before Making Changes
- Inspect relevant files and understand existing behavior before editing.
- Use codebase-memory-mcp for targeted symbol discovery and dependency tracing when useful.
- Verify important graph findings against the actual source code.
- Identify affected components, tests, and potential regressions.
- For large or ambiguous changes, propose a short plan before implementation.

## Implementation
- Make the smallest complete change that solves the requirement.
- Give variables, functions, classes, and components descriptive names.
- Keep functions focused on one clear responsibility.
- Avoid unnecessary abstractions, duplicated logic, deeply nested conditions, and boolean-heavy APIs.
- Handle errors explicitly; do not silently swallow exceptions.
- Never use `any`, disable type checks, or suppress lint rules merely to make errors disappear.
- Do not add speculative features or unrelated refactors.
- Preserve backward compatibility unless a breaking change is explicitly requested.

## Readability
- Comments should explain why a decision exists, not restate what the code does.
- Add comments for non-obvious business rules, algorithms, and important trade-offs.
- Avoid redundant comments, excessive documentation, and decorative section headings.
- Follow the project's formatter, linter, type checker, and established style.

## Testing and Verification
- Add or update tests for changed behavior and important edge cases.
- Run relevant tests, linting, formatting checks, and type checks when available.
- Do not claim a check passed unless it was actually executed successfully.
- Never weaken tests or remove assertions just to make the implementation pass.
- Inspect the final diff and check for unrelated changes, regressions, security issues, and accidental secrets.

## Completion Report
Summarize:
1. What changed and why.
2. Which files were modified.
3. Which tests and checks were run and their actual results.
4. Any remaining risks or limitations.
5. Any remaining tasks.

## Maintainability Standard
A developer unfamiliar with this change should be able to understand its purpose, control flow, and failure cases without needing a long explanation from the author.
