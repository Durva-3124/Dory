# AGENTS.md

1. SPEC.md is the authority on what to build. Never add, drop or change a requirement without my written approval.
2. Before any task, read AGENTS.md, SPEC.md and STATE.md.
3. Do only the current prompt. Do not start the next one.
4. Never invent a library, API, CLI flag, model name or file path. Check the installed package source, --help or official docs first. If you cannot verify it, say so and stop.
5. No unvalidated shell strings. No shell=True, eval or exec. Every tool argument goes through a Pydantic model.
6. The voice pipeline fails closed: any error means nothing executes.
7. Never store raw audio at runtime. Never commit secrets, voice samples, embeddings or models.
8. Never mark work DONE without pasting the command you ran and its real output.
9. Never delete, skip or weaken a test to get a pass.
10. Close-out after every prompt: run tests, update STATE.md, commit as "P<number>: <summary>", and report files changed, test output, and anything not done.
11. If a prompt conflicts with SPEC.md or reality, stop and ask.
