## What and why
<!-- One topic per PR. Link the issue: "Closes #123". -->

## Serves the core / replaces
<!-- Which part of the job in AGENTS.md this serves (feed it, act on it, get it used), and what it replaces or
removes. "Nothing" needs a reason. Check "What Nexus does not build" in AGENTS.md first. -->

## Size
<!-- git diff --shortstat origin/main
Over ~400 added lines: split it into smaller PRs. -->

## Coaching quality
<!-- Only for changes to the timeline, findings, prompts, scoring or the model: run `nexus eval`
(and `nexus eval --no-llm`) before and after, on the same labelled matches. Delete this section otherwise. -->

| | found by findings | found by coaching | made up | findings per match |
|---|---|---|---|---|
| before | | | | |
| after | | | | |

## Checklist
- [ ] `ruff check nexus tests desktop` and `pytest -q -n auto` are green
- [ ] Text people read is in `nexus/i18n/de.json`
- [ ] No version bump (that happens in the weekly release PR)
- [ ] Someone other than the author has read the diff
