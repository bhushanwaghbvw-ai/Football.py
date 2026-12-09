# AQM Tournament Scoreboard project instructions

## Product and implementation sources

- Read `PRD.md` for product goals, roles, requirements, and sprint acceptance criteria.
- Read `requirements.text` for detailed requirements and acceptance scenarios.
- Use `task.md` as the implementation checklist. Respect task dependencies and update task status only when the corresponding work is actually complete.
- If these sources conflict or leave a product decision unresolved, call it out before making a consequential assumption.
- The target product is an AQM tournament system: one tournament can contain multiple sport competitions across three initially configured, extensible branches; internal teams belong to branches.
- Chess, tennis, football, and cricket require distinct fixture result formats. Do not reuse football goal scoring as a universal result model.
- The code completed through Sprint 4 is a football-only baseline. Complete tasks T-025 through T-028 before implementing the multi-sport dashboard or claiming branch/tournament support.

## Build workflow

- For implementation work, follow the `add-feature` skill: identify acceptance criteria and expected files before editing, make the smallest complete change, and verify it.
- Follow `independent-verification` when asked to verify work; inspect the actual changes, run targeted checks, and report evidence.
- Implement in dependency order from `task.md` and align increments with the sprints in Section 9 of `PRD.md`.
- Preserve the existing project structure and conventions. Keep changes focused and do not claim a behavior works unless it has been run or otherwise verified.
- Do not create commits unless the user explicitly requests them. If requested, commit only the intended changes and report the resulting commit.
