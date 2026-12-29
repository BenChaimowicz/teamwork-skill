# horde

A skill for T3 Code: hand it many tasks at once, and it starts one T3 Code thread per task and tracks them all to pull requests. The thread you run it in becomes a hands-off dispatcher. It launches the threads, keeps a board of where each task stands, and tells you which thread needs you. You approve each plan and answer each question in the task's own thread.

It shares this repository with the teamwork skill but is independent of it. Neither needs the other.

## Requirements

- T3 Code, with the skill running in a Claude Code or Codex thread. The skill uses T3 Code's thread tools (`orchestrator_capabilities`, `t3_thread_launch`, `t3_thread_send`, `t3_thread_list`, `list_thread_pull_requests`); outside T3 Code it stops and says so.
- A project whose agents can push a branch and open a pull request.
- Optional: a connector or CLI for your tracker (Jira, Linear, GitHub Issues, anything else), if you want to pass ticket keys or a query instead of pasting the tasks.

Nothing is configured per machine. Models, effort levels and providers are read from your own T3 Code setup on every run.

## Install

If you already have the teamwork skill, this folder is inside it after a pull. Agents do not load a skill nested in another skill's folder, so link it:

```bash
git -C ~/.claude/skills/teamwork pull
~/.claude/skills/teamwork/horde/install.sh
```

Without the teamwork skill, clone the repository anywhere and run the same script:

```bash
git clone https://github.com/BenChaimowicz/teamwork-skill.git ~/teamwork-skill
~/teamwork-skill/horde/install.sh
```

`install.sh` links this folder to `~/.claude/skills/horde` for Claude Code and to `~/.agents/skills/horde` for Codex, each only when that agent is installed. It leaves an existing `horde` skill alone and says so. Restart the agent afterwards.

The script needs `bash` (Linux, macOS, or Windows through WSL or Git Bash). Without it, copy this folder into the same place by hand.

## Use

In a T3 Code thread, give it the tasks in any form:

```text
/horde PROJ-101 PROJ-102 PROJ-107
/horde every open ticket in the current sprint labelled frontend or backend
/horde  (then paste a list)
```

In Codex the skill is `$horde`. It only runs when you invoke it.

Before launching anything it shows the task list and asks, in one message:

1. **Models and effort**: your default for everything, or a choice per task or per category (for example one model for `frontend`, another for `backend`).
2. **Isolation**: a worktree per task, or the shared checkout.
3. **Concurrency**: all at once, or a cap.
4. **Code review**: for all tasks, none, or specific ones, and which review skill to use.
5. **Dependencies**: only if your tasks declare any.
6. **Standing instructions**: anything every thread should do, such as using a certain skill or updating its own ticket.

Anything you already said in the thread is not asked again.

Then each task gets a thread that proposes a plan and waits for you. After you approve, it implements the task, opens a pull request and reports back. Tasks marked for review get a second thread that reviews that pull request. When everything has ended, the dispatcher posts every pull request, every review verdict, and the reason for each task that ended some other way.

## Update

```bash
git -C ~/.claude/skills/teamwork pull     # or the folder you cloned into
```

The link follows the checkout, so there is nothing to reinstall.

## What has been tried

The skill was written against the tool definitions of T3 Code 0.1.18. It has not yet been run on a real task list. Two parts lean on behavior that only a run can confirm: T3 Code waking the dispatcher when a thread's plan is ready, and each thread remembering to send its one-line report. The final wrap-up re-checks every thread and its pull requests directly, so a missed report does not lose a result.
