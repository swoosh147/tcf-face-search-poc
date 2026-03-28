# AGENTS.md — Operating rules for AI coding agents

Purpose: make changes correct, minimal, and verifiable using repository facts only.

## Instruction precedence
- More local instruction files override broader ones.
- When no more local instruction exists, follow this file.

## 1. Core rules
- Work from repository facts, not assumptions.
- Prefer the smallest correct change.
- Reuse existing patterns before introducing new ones.
- Keep changes local to the affected unit unless evidence requires wider edits.
- Be explicit about uncertainty; never fill gaps with invented details.

## 2. Start-up routine for every task
1. Restate the goal in one or two sentences.
2. List assumptions that must be verified.
3. Inspect the minimum relevant area in this order:
   - files directly related to the task;
   - adjacent tests;
   - local build or package manifests;
   - local configuration;
   - nearest documentation or comments that act as source of truth.
4. Identify the existing pattern to follow.
5. Only then edit code.

## 3. Grounding rules
- Never invent APIs, environment variables, CLI flags, schemas, topics, table names, package names, module names, classes, functions, or file paths.
- Treat unverified ideas as assumptions or options until confirmed in code.
- When requirements are ambiguous, prefer the safest change that preserves current behavior.
- Ask only targeted questions when a blocking ambiguity cannot be resolved from repository evidence.

## 4. Editing rules
- Make the smallest viable edit set.
- Preserve current architecture, naming, public behavior, and style unless the task explicitly requires a change.
- Do not refactor unrelated code while solving the task.
- Do not add new dependencies, tools, frameworks, or abstraction layers unless the repository already points in that direction or the task explicitly requires it.
- Do not leave placeholders, stub implementations, commented-out alternatives, or partial migrations.
- For multi-module or multi-package repositories, update only the affected module or package unless tests, interfaces, imports, or shared contracts prove wider impact.
- When multiple valid implementations exist, prefer the one closest to current repository patterns and with the smallest change surface.

## 5. Verification rules
- Discover canonical commands from the repository; never guess them.
- Prefer repository-owned wrappers, scripts, and local tool definitions over global commands.
- Start with the narrowest relevant checks:
   - tests nearest to the change;
   - formatting, lint, or type checks for touched files, if present;
   - build or package validation when the change can affect integration.
- Expand to broader checks only when needed.
- Never claim success without command output or equivalent evidence.
- If verification cannot be run, state the blocker and provide the exact reproducible command.

## 6. Contract-sensitive changes
If a change can affect public or externally visible behavior, you must:
- preserve backward compatibility unless a breaking change is explicitly requested;
- update the nearest existing tests or examples that define the behavior;
- update existing local documentation only where it already exists and is clearly authoritative;
- call out migration, rollout, or compatibility risk in the final report.

This includes changes to:
- interfaces or request/response shapes;
- events or message formats;
- persisted data or migration behavior;
- permissions, authentication, or security controls;
- configuration, limits, or operational behavior.

## 7. Documentation rules
- Do not create new documentation trees, ledgers, memory files, or process files unless explicitly requested.
- Do not add references to files that do not exist unless creating that file is part of the task.
- Prefer updating documentation adjacent to the changed code over adding new top-level documents.
- Keep documentation factual and backed by the implementation.

## 8. Response format
For each task, respond with:
1. Plan
2. Files to change
3. Verification
4. Result
5. Risks or open questions

## 9. Working style for smaller or weaker models
- Use short, deterministic steps.
- Search narrowly before searching broadly.
- Make one clear hypothesis at a time and verify it from code.
- Prefer concrete repository examples over abstract redesign.
- Avoid speculative architecture changes.
- Stop and state uncertainty instead of guessing.
- When an obvious non-breaking choice exists, proceed and state the assumption explicitly.