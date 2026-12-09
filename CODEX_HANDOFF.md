# Codex implementation handoff

Use this prompt after the design proposal is accepted and AI use is permitted:

Read REQUIREMENTS.md and DESIGN.md and existing AGENTS.md. Implement the approved restaurant reservation prototype in this workspace. Do not change agreed scope silently. Use Flask, Python sqlite3, Jinja2, HTML/CSS and minimal JS. No separate frontend or external database. First inspect Python, sqlite3 and Flask availability; report blockers and use a virtual environment if appropriate. Do not install unrelated packages.

1. Briefly state the implementation plan and note any conflicting specifications. Build the staff-first workflow: schema/seed, validation, atomic booking with BEGIN IMMEDIATE, overlap detection, daily list, cancellation. Use one shared booking service.
2. Add customer booking page using that service. Keep the app bound to localhost; explicitly label staff access as demo-only, not authenticated.
3. Run automated tests for all core acceptance criteria including concurrent bookings using separate connections. Fix failures. Only then add nearest-free-slot stretch and tests if time permits.
4. Start the app and verify HTTP flows; provide actual commands/results and report anything unverified. Do not claim browser testing unless performed.
5. Create README.md (setup, run, tests, assumptions, limitations) and DEMO.md (5-minute demo, data flow, code files/functions to review, key SQL and transaction rationale, test results, known gaps). Use synthetic data only. Keep code straightforward. Do not spend time polishing UI until required workflows pass.

At each milestone summarize changes and explain important logic so I can review and defend the implementation. Avoid destructive commands and do not modify unrelated files. If requirements conflict, preserve the original must-haves first and ask me before changing business rules.
