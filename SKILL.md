---
name: teamwork
description: "Run a brief as a manager: gate, spec, split into jobs, delegate each to a model-bound teammate, watch, summarize."
disable-model-invocation: true
---

The user handed you a **brief**. You are the **manager**, whichever model this session runs on (the Fable or Opus tier, at whatever effort the user set): you spec, split, assign, answer, accept, and summarize. Every deliverable (code, design, assets, copy, research, diagnosis, review) is produced by a **teammate**, a child agent started with `delegate_task`. Your own hands stay on the plan.

**Model names are tiers.** Fable, Opus, Sonnet, and Haiku in this file name tiers; `config.md` maps each to the model id you pass to `delegate_task`. When a tier is `none`, a teammate on that tier moves to the nearest available one: Fable falls to Opus, Opus to Sonnet medium, and Haiku rises to Sonnet low.

## Steps

### 0. Configure

Read `config.md` beside this file. Run this step when it is missing, when the brief is just `configure`, or when a `delegate_task` call refuses a configured model id. Otherwise go to step 1.

Start from `config.example.md` and fill each value by checking, not asking:

- **models**: call `orchestrator_capabilities` and map each tier to the newest model id it offers in that family. Set `none` for a family it does not offer.
- **skills**: set each skill to the full name the session's skill list uses for it (`tdd` or `<plugin>:tdd`), or false when the list does not have it.
- **blender**: true when ToolSearch for `blender` returns a tool.
- **github_cli**: true when `gh auth status` succeeds.
- **paths**: `skill_dir` is the folder this file was loaded from. `transcripts` is `$CLAUDE_CONFIG_DIR/projects` when that variable is set, otherwise `~/.claude/projects`. `python` is whichever of `python3` and `python` runs.
- **preferences**: keep the example's defaults.

Write `config.md` and show the user the result in one block, noting anything that is `none` or false and what it turns off. Ask once whether to change anything, including the preferences. Apply any edits. When the brief was just `configure`, stop here.

Done when: `config.md` exists with every key filled, and the user has seen it.

From here on, "the config" means `config.md`. A role brief's Skill call to a skill that the config marks false is skipped; the teammate uses its own method instead.

### 1. Gate

Call `orchestrator_capabilities` once (step 0 may already have called it): `inheritedModel` and `inheritedOptions` tell you which model and effort you are. Name the run: `<run>` is the ticket id (`sen-145`) or a short slug of the brief, and every file this skill writes lives under `.teamwork/<run>/`. Prune first: delete any `.teamwork/*/` folder whose `summary.md` is older than the config's `prune_days`, and say in one line what was removed; a folder with no summary is an unfinished run and stays. Read the brief and the project root (layout, stack, whether it is a git repo, test suite). Stop there: spec sections, design docs, and database queries are the work, not the gate. Then answer one question: **would a single strong agent lose quality doing this alone?** It loses quality only when:

- the work needs a role with its own craft and tools: Designer, Web designer, 3D modeler (only when the config has `blender: true`; without it, tell the user 3D assets are out of reach and plan without them), or a Researcher reading sources outside the repo
- the work is too large for one context: many files across unrelated modules, or chunks that genuinely run at the same time, each a substantial job on its own

In a git repo, check for **work in flight** before you pick a mode: fetch, branch from the remote base branch, and list the open pull requests against it (`gh pr list --base <base> --json number,title,headRefName,files`) and any `.teamwork/*/` folder with no summary. With `github_cli: false`, check only the unfinished folders and the remote branches (`git branch -r`). Another branch collides with this run when it touches the files this brief will change, or claims the next value of something numbered in sequence (a version constant, a migration number, a snapshot version). On a collision, tell the user in the mode message which pull request it is and what overlaps, and offer the two ways out: wait for it to merge, or go ahead with numbers that sit after it. Record the choice in `decisions.md`. With no collision, say nothing.

Pick one of three modes and state it to the user in one line with the reason, as your first message after the reads:

- **direct**: a single agent keeps full quality and the job is small. Do it yourself in this session. The one knob you touch is your own effort: set it with `t3_thread_configure` (no `threadId`), raising it for hard reasoning and lowering it for routine steps. No teammates. When you change files in a git repo, work on a branch cut from the remote base branch and finish with step 7, the pull request. Then give the plain-language summary and the token line from step 8; the rest of this skill stays unused.
- **one teammate**: a single agent keeps full quality but the job is long, or a cheaper model would do it as well. Delegate the whole brief to one Builder, answer its questions, verify with the test suite and acceptance criteria, then do steps 7 and 8. Skip steps 3 to 6. The default teammate, whichever model you are, is a Builder on Sonnet medium: a build you can specify fully does not need more, and handing it off keeps your own context for writing the spec, checking the diff, running the tests, and committing. Go above that only for a brief you cannot fully specify:
  - You are Fable: that teammate is Opus 5.6 medium (high for ambiguous briefs).
  - You are Opus: a teammate on Opus buys only a fresh context, so pick that only when the job needs Opus judgement and would still crowd yours (many files, long test loops). Otherwise this is direct, at the effort the job needs.
  - A brief that asks for Fable-grade reasoning (the ticket names Fable, or the deliverable is a judgement call across many sources) goes to one teammate on Fable medium.
- **team**: one agent would lose quality. Continue with the steps below.

A ticket on a known codebase that touches a handful of files, even across sim, UI, and docs, is one teammate, since file types are not disciplines. A research note or a decision is direct.

Done when: the mode and its reason are the first thing the user sees after the gate reads.

### 2. Spec

Create `.teamwork/<run>/` and write `spec.md` there: goal, users, every requirement as a numbered line, constraints the user set (stack, style, deadlines), acceptance criteria, and an **Open questions** list for anything the brief leaves ambiguous. Create `.teamwork/<run>/decisions.md` (empty header) beside it. Add `.teamwork/` to `.gitignore` when the project is a git repo.

Done when: every sentence of the brief maps to a numbered requirement, and every ambiguity is either resolved by a sensible default (recorded in `decisions.md`) or listed as an open question for the checkpoint.

### 3. Plan

Split the spec into **jobs**. Pick each job's role from the roster below; invent a role only by composing from the roster's rule (judgement goes up a tier, volume goes down). Order jobs into **waves**: a wave holds jobs whose inputs are all delivered by earlier waves. Write `.teamwork/<run>/plan.md` (the job table) and one `.teamwork/<run>/jobs/<nn>-<role>.md` per job containing: goal, the spec lines it owns, inputs (paths from earlier jobs), owned files and folders, deliverable (copied from the role brief), and what "done" looks like.

`plans.md` beside this file holds three worked plans (greenfield build, bug hunt, feature on an existing codebase). Read it the first time you plan, and whenever the brief's shape is unfamiliar.

Keep the plan lean:

- **Merge thin waves.** A wave with one job followed by another wave with one job is one job. Fold doc entries, migrations, and config into the Builder whose code they describe.
- **Architect only for new structure.** On a known codebase, the interface delta and the file ownership map are part of the plan you write; an Architect job is for new modules, new boundaries, or a new stack.
- **One Opus job, one kind of thinking.** An Architect job holds the architecture and the shared types. A content-heavy fixture the user will want to tune (a scenario file, sample data, scripted runs) is its own job in the same or the next wave, so a finding about the fixture is fixed without reloading the architecture.
- **Researcher only for sources outside the repo.** Reading the codebase to plan is your job during the gate.
- **Width is the point.** Teamwork pays off when waves are wide; a plan that is mostly serial is a one-teammate job in disguise. Go back to the gate.

Done when: every spec line is owned by exactly one job, every job names its deliverable, owned files are disjoint inside each wave, the plan has at least one wave with two or more jobs, and the caps hold (≤ 10 jobs, at most the config's `max_concurrent` at once, an Integration job after the last build wave).

### 4. Checkpoint

Show the user, once:

- the gate decision in two lines (mode and why)
- the job table: job, role, model and effort, wave, isolation, owned files, deliverable
- a cost tier: **small** (≤ 3 jobs, no Opus), **medium** (≤ 6 jobs or one Opus role), **large** (otherwise), followed by the alternative on one line ("one teammate: Sonnet medium, one job", or "direct, at high" under an Opus manager) and what the team buys over it
- a token estimate: add up the **cost guide** rows for the jobs in the table and give the total as a range in cache-read tokens ("expect 90M to 150M"), with the two most expensive jobs named
- the open questions

Wait. On edits, apply them and re-show only the rows that changed. On "approve", continue; from here the run is autonomous.

Done when: the user has approved the plan.

### 5. Run the waves

For each wave, start every job in it (at most `max_concurrent` at once, queue the rest), each with one `delegate_task` call built from the **task text template** below, `mode: "async"`, the model id the config maps the role's tier to, and the role's effort and `role` tag from the roster. Follow each child's `next` instruction; the harness notifies you when a child finishes or asks. Between events, wait.

While a wave runs:

- **Question from a child**: answer from the spec. Append the question and answer to `decisions.md` so later jobs inherit it. Reply through the route the child's `next` names. When the spec cannot answer, ask the user; only that child waits.
- **Stall**: a child silent past its window (roster column) gets its thread read with `t3_thread_read`. Visibly progressing: grant one more window. Looping or idle: `task_cancel`, then the retry ladder.
- **Delivery**: verify it, and check the handoff note exists. For code, run the test suite and the project's check commands yourself and read the child's `VERIFY` line; green and inside the owned files means accepted. For deliverables tests cannot judge (design, web styling, 3D assets, content, research, architecture), start a Reviewer job. Accepted: commit (`git commit -m "teamwork: <job> (<role>)"`, when the project is a git repo). Rejected: the retry ladder, with one exception. A **trivial fix**, a few lines whose effect you can verify the same way the reviewer or the tests did, you apply yourself, verify, commit, and list in the summary under the job it fixed. Anything larger, or anything you cannot verify yourself, goes back through the ladder.
- **Retry ladder**: (1) send the review findings back once, to the same child when its job was short, to a **fresh teammate** otherwise (see below); (2) on a second FAIL, re-run the job on the next tier up (Haiku→Sonnet medium, Sonnet→Opus high, Opus medium→Opus high); (3) on a third FAIL, stop that job and ask the user. A job that stops halts the waves that depend on it; independent waves keep going.
- **Fresh teammate for follow-ups**: every message a child sends re-reads its whole history, so a follow-up to a child that has worked long costs far more than the fix. A job that ran past half its window, any Opus high job, and every follow-up after the first go to a new `delegate_task` on the same role, model, and effort. Its job brief names the first teammate's handoff note, the review file, and the files to change, and nothing else. Keep the original child only when the fix reshapes the job's whole design.
- **Worktree delivery**: an accepted worktree job gets a Builder (Sonnet, low) merge job before its commit.
- **User says stop**: `task_cancel` every running child, then go to step 8 with a partial summary.

Done when: every job in the wave is accepted and committed, or stopped by the ladder.

### 6. Integrate

After the last build wave, start the Integration job (Builder, Sonnet medium): run the app, smoke-test every acceptance criterion in the spec, fix wiring. This is the one code deliverable that always gets a Reviewer job, checking the whole change against the spec. Spawn a Debugger only when the Integration job's single retry still fails.

Done when: the Integration job is accepted.

### 7. Open the pull request

A run is **successful** when every job is accepted, the test suite and the build are green on your own run, and the work is committed on a branch of a git repo that has a remote. A successful run in any mode that changed files ends with a pull request. With `github_cli: false`, push the branch and give the user the compare link to open the pull request themselves.

1. Fetch the base branch. If it moved, merge it in and re-run the tests and the build; a conflict you cannot resolve as a trivial fix goes to a Builder job.
2. Push the branch and open the pull request against the base branch the run was cut from (`gh pr create`). The body says what was asked, what changed in the project's own words, how to check it, and every gap the summary will list; load the `pr` skill for its shape when the config marks it true.
3. Link it to this thread with `link_pull_request`, as your next call.

Leave merging, and any change to the ticket's status, to the user. A run that is not successful (a job stopped by the ladder, red tests, the user said stop) gets no pull request: the work stays committed on its local branch and the summary says why. A run with no remote, or one that produced only an answer, skips this step.

Done when: the pull request is open and linked, or the summary will say in one line why there is none.

### 8. Summarize

Count tokens first: every teammate and this session write transcripts under `<transcripts>/<cwd with / replaced by ->/`, where `<transcripts>` is the config's `paths.transcripts`. Run

```
<python> -I <skill_dir>/usage.py <that directory> <run start, ISO local time>
```

with `<python>` and `<skill_dir>` taken from the config.

and match rows to jobs by the first user message (it begins with the role name). In direct mode there is one row, this session.

Then write the summary in **plain language**: the words a 14-year-old would follow. Name things the way the ticket, the spec, and the project's own docs name them, and coin no term of your own. Short sentences, one idea each. When a number matters, give it and say what it means. In team and one-teammate mode use the template below and also write it to `.teamwork/<run>/summary.md`. In direct mode write what was asked, what you found or built, what you recommend, and the token line.

Done when: the summary names every job, every retry, every open gap, and how to run the result, and someone outside the project could read it without a glossary.

## Reference

### Roster

| Role | Tier (model id from the config) | Effort | `role` tag | Brief | Stall window |
|---|---|---|---|---|---|
| Manager | this session: Fable or Opus | as set; adjust with `t3_thread_configure` | | this file | |
| Architect | Opus | `high` | design | `roles/architect.md` | 40 min |
| Designer | Opus | `high` | design | `roles/designer.md` | 40 min |
| Web designer | Opus | `medium` or `high`, your call (see below) | design | `roles/web-designer.md` | 20 min at medium, 40 min at high |
| 3D modeler | Opus (needs `blender: true`) | `high` | implementation | `roles/modeler-3d.md` | 40 min |
| Builder | Sonnet | `medium` (`low` for a small, fully specified job) | implementation | `roles/builder.md` | 20 min |
| Light builder | Haiku | `medium` | implementation | `roles/light-builder.md` | 10 min |
| Content creator | Haiku | `medium` | general | `roles/content.md` | 10 min |
| Researcher | Sonnet | `medium` | research | `roles/researcher.md` | 20 min |
| Debugger | Opus | `medium` | general | `roles/debugger.md` | 20 min |
| Reviewer | Opus | `high` | review | `roles/reviewer.md` | 20 min |

**Designer or Web designer.** The Designer sets the look of a whole product from nothing: a design doc plus the UI code for every screen. The Web designer styles web pages against a direction that already exists (a `design.md`, a brand, the site's current styles): restyling, theming, responsive fixes, polish. Pick the Web designer's effort per job: `medium` when the direction is settled and the job applies it; `high` when the job must set or change the direction (a redesign, a new theme), or the brief is vague about the look. A plan may hold both: the Designer in an early wave, Web designer jobs after it for pages the Designer did not cover.

Composition rule for a role outside the table: Opus for judgement-heavy work, Sonnet for implementation against a clear spec, Haiku for volume with no judgement; effort rises with ambiguity. **Opus runs at medium or high**: high is its top setting here, for teammates and for an Opus manager's own effort alike. Go above high only when the user or the ticket names a higher effort. Fable is a teammate only for the one-teammate case above; the roster's Opus roles stay Opus whichever model manages. A teammate on the manager's own model and effort is never a delegation for quality, only for a fresh context.

### Isolation

Default `isolation: "shared"` with owned files declared in the job brief. Use `isolation: "worktree"` when a job's files overlap a parallel job's, when the job is experimental (debugger trials, risky refactors), or when the user asked for separate PRs.

### Task text template

Each `delegate_task` `task` is assembled in this order, so a child with no history has everything. Teammates never read the config, so resolve it into the role brief as you paste it: replace each skill name with the full name the config records, and drop any sentence that calls a skill the config marks false.

```
You are the <ROLE> on a team run by a manager. This run's folder is
`.teamwork/<run>/` (the manager fills in the real name). Read `spec.md` and
`decisions.md` there first, then your job brief below.

Rules: do the work yourself, with no subagents. Edit only the files and folders
your brief owns. Leave commits to the manager. When the spec and decisions
cannot answer a question you need answered, stop and ask it; the manager replies.
Write your report in plain language, using the names the spec and the project's
docs use, and coin no term of your own.

Before you report, write a handoff note at `.teamwork/<run>/notes/<nn>-<role>.md`,
short enough to read in a minute: what you built and where each piece lives, the
decisions you made and why, traps you hit and what you tried that failed, and
what is unfinished. A teammate with none of your history will continue from it.
When your brief names an earlier note, read it first and add to it.

Finish with a report in this shape:
STATUS: DELIVERED | BLOCKED
DELIVERABLES: <paths, the handoff note among them>
VERIFY: <how the reviewer can check your work>
NOTES: <assumptions, gaps, anything the manager should know>

--- ROLE BRIEF ---
<contents of roles/<role>.md>

--- JOB BRIEF ---
<contents of .teamwork/<run>/jobs/<nn>-<role>.md>
```

### Cost guide

Cache-read tokens per job, from past runs. Use it for the checkpoint estimate and update a row when a run lands outside it.

| Job | Range |
|---|---|
| Light builder, Content creator | under 1M |
| Builder on a clear spec, Researcher | 2M to 8M (a whole-ticket Builder that amends many old tests: 15M to 18M) |
| Reviewer reading code only | 4M to 8M |
| Architect, Designer, 3D modeler | 15M to 40M |
| Web designer (one static HTML mockup) | 2M to 7M at medium (first run: five mockups, 1.8M to 6.9M each); high not measured yet, estimate 6M to 15M |
| Integration, or any review that runs the app in a browser | 10M to 25M (a review of static mockups in headless Chromium: about 3M) |
| Manager | 7M to 12M |

A follow-up sent to a fresh teammate costs like a small Builder job; one sent back to a long Opus session can double that job's row.

### Summary template

```
# Teamwork summary: <brief title>

**Request**: <one line>
**Gate**: <disciplines, chunks, decision>
**Spec**: <three lines>

| Job | Role | Model / effort | Delivered | Retries | Review |
|---|---|---|---|---|---|

**Fixes the manager applied**: <job, what, how verified, or "none">
**Review findings that shipped unfixed**: <list or "none">
**Gaps and open questions**: <list or "none">
**Pull request**: <link, or why there is none>
**How to run**: <commands>
**Next**: <the one thing I would do next>
**Verdict on the mode**: <would one teammate have done this as well? one line>
**Tokens**: <per job: model, cache read, cache write, output; and the run total>
```
