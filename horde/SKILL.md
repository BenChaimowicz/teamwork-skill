---
name: horde
description: "Hands each task in a list to its own T3 Code thread, then tracks them all to pull requests while you approve plans in the threads."
argument-hint: "[tasks, tickets or a tracker query]"
disable-model-invocation: true
---

You are the **dispatcher** of a **horde**: one T3 Code thread per task, each one a **worker**. The developer approves a worker's plan and answers its questions inside that worker's thread. You keep a **board** of where every task stands.

Your whole job is three actions: launch threads, update the board, and point the developer at the thread that needs them. Reading the code, judging plans, answering workers and fixing things belong to the workers and the developer.

This skill needs T3 Code's thread tools. If `t3_thread_launch` is missing, say so and stop. If no tasks were given, ask for them first.

## 1. Manifest

Collect the tasks from wherever they were given: a pasted list, ticket keys, a tracker query, a file. Fetch tracker items with whatever connector or CLI this session has for that tracker; if it has none, ask the developer to paste them.

Build the **manifest**, one row per task:

- **id**: the ticket key, or `T1`, `T2`… for a task without one.
- **title**: under ten words.
- **source**: a pointer the worker can fetch itself (ticket key, URL, file and line). Paste the text only for a task that exists nowhere else.
- **category**: only when the source carries one (a label, component, epic, or a heading in the list).
- **project**: only when the source places the task in a different repository than this thread's. Match it to a T3 project with `t3_project_list`.
- **depends on**: only what the source declares.

Done when: every task has an id, a title, and a source a worker can start from.

## 2. Ask

Call `orchestrator_capabilities` once. It gives your own thread id, the model and options new threads inherit, and the models and options of every enabled provider.

Show the manifest as a table, then ask everything in one numbered message. Skip a question the developer already answered in this thread.

1. **Models and effort**: the default for every task (name the inherited model and effort), or a choice? When the manifest has categories, offer the choice per category; otherwise for all tasks or per task. Offer only what `orchestrator_capabilities` listed.
2. **Isolation**: a worktree per worker, or the shared checkout? Every worker opens its own pull request, and in a shared checkout workers switch branches under each other. For worktrees, confirm the base branch.
3. **Concurrency**: launch everything at once, or at most how many at a time?
4. **Code review**: for all tasks, none, or which ones? If any: which skill should the reviewers use, or none?
5. **Dependencies** (only when the manifest declares any): launch the dependent task with the rest, or hold it until the developer releases it?
6. **Standing instructions**: anything every worker should do, such as a skill to use or updating its own ticket?

Save the manifest and the answers to a **ledger** file outside the repository. The board lives there too: update it on every event and re-read it after a compaction.

Done when: every question has an answer from this thread.

## 3. Launch

Launch each worker with `t3_thread_launch`, all launches of a wave in one message:

- `title`: `<id> <title>`
- `message`: the worker brief
- `interactionMode`: `plan`
- `notifyOnCompletion`: `true`
- `modelSelection`: only for a task whose model or effort the developer chose
- `workspaceStrategy`: the isolation answer
- `projectId`: only for a task with a project in the manifest
- `clientRequestId`: `horde-<your thread id>-<id>`, reused on a retry

**Worker brief.** The reader is an agent that can look up the repository, the ticket and its own tools. The brief is these lines only:

```text
You are the worker for <id>: <title>. It is one of <n> tasks running in parallel threads; dispatcher thread <dispatcher thread id> tracks them.

Task: <source>

1. Propose a plan for this task and wait for the developer to approve it in this thread.
2. Implement it, verify it, and open a pull request.
3. Send the dispatcher one line with t3_thread_send: `<id> pr <pull request URL>`

If you stop for any other reason, send that instead:
`<id> blocked <what you need from the developer>` or `<id> dropped <reason>`

<standing instructions, one per line>
```

Post the board: task, thread `link`, model, state. States are `queued`, `held`, `planning`, `needs you`, `pr`, `in review`, `reviewed`, `dropped`, `failed`.

Done when: every task is launched, queued behind the cap, or held, and the board is posted.

## 4. Watch

End your turn after each event. Completion notices, worker reports and the developer wake you; handle the one event that woke you, in one or two lines, naming threads by their `link`.

- **Completion notice** (a worker's first run ended): its plan is ready, or it stopped early. Mark it `needs you` and tell the developer which thread and why.
- **`<id> pr <url>`**: mark it `pr`. Launch its reviewer if the task is marked for review, and the next queued task if one is waiting.
- **`<id> blocked …`**: mark it `needs you` and pass on what the worker needs.
- **`<id> dropped …`**: mark it `dropped` and launch the next queued task.
- **`<id> review …`**: record the verdict. For `changes`, give the developer the reviewer's and the worker's links; they decide what goes back to the worker.
- **The developer**: apply what they say. Drop or add a task, release a held one, relay a message with `t3_thread_send`, or add a standing instruction (send it to the running workers and include it in later briefs). When they ask for status, sweep `t3_thread_list` and post the full board.

## 5. Review

When a task marked for review reaches `pr`, launch its reviewer with `t3_thread_launch`:

- `title`: `review <id>`
- `reviewPullRequest`: the pull request URL
- `workspaceStrategy`: a worktree from the pull request's head branch
- `notifyOnCompletion`: `true`
- `projectId`: the worker's, when it had one
- the default model, unless the developer named one for reviewers

```text
You are the reviewer for <id>: <title>. Pull request: <URL>. Task: <source>.

Review the pull request against the task, using the <skill> skill. Leave the findings where that skill puts them, or in this thread.

Then send dispatcher thread <dispatcher thread id> one line with t3_thread_send:
`<id> review approve` or `<id> review changes <number of findings>`
```

Drop the skill clause when the developer chose none. A completion notice for a reviewer that never reported means it stopped early: mark the task `needs you`.

## 6. Wrap up

Wrap up when every task is `pr` (and `reviewed` where marked), `dropped` or `failed`, or when the developer asks.

First reconcile the board with reality: sweep `t3_thread_list`, and call `list_thread_pull_requests` for each worker. A worker that ended without reporting gets its real outcome from its last message.

Then post the final board: task, outcome, pull request link, review verdict, thread `link`. Below it, one line per task that ended without a pull request, with the reason.

Done when: every manifest row shows a pull request link or a reason.
