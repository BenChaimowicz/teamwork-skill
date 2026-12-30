# teamwork

A [Claude Code](https://claude.com/claude-code) skill: run a brief as a manager. It gates the work, writes a spec, splits it into jobs, delegates each job to a model-bound teammate, watches them, and summarizes.

## Requirements

- Claude Code running inside **T3 Code**. The skill uses T3's orchestration tools (`orchestrator_capabilities`, `delegate_task`, `task_cancel`, `t3_thread_configure`, `t3_thread_read`).
- Python 3, for the token report in `usage.py`.
- Optional: the `pr`, `tdd`, `diagnosing-bugs` and `frontend-design` skills, the Blender MCP server (for 3D assets), and the `gh` CLI (for opening pull requests). The skill still works without them and skips what they would do.

## Install

```bash
git clone https://github.com/BenChaimowicz/teamwork-skill.git ~/.claude/skills/teamwork
```

Restart Claude Code, then run `/teamwork configure`. It detects this machine's setup (which models your account offers, which helper skills are installed, whether Blender and the `gh` CLI are available, your Python command) and writes `config.md` beside the skill. That file stays out of Git, so every machine keeps its own. Look over what it found, then run `/teamwork <your brief>`.

If you skip the configure step, the first `/teamwork` run does it for you. Run `/teamwork configure` again whenever you install a skill or your available models change. `config.example.md` shows every setting.

## Update

```bash
git -C ~/.claude/skills/teamwork pull
```

## Also in this repository

[`blender-modeling/`](blender-modeling/README.md) is a separate skill for modeling in Blender. It does not need the teamwork skill, and the teamwork skill does not need it. To install it, run `blender-modeling/install.sh` from your clone; its README has the details.

[`horde/`](horde/README.md) is a separate skill for running many tasks at once: it starts one T3 Code thread per task, tracks them all to pull requests, and tells you which thread needs you. It works in Claude Code and Codex threads, and is just as independent of the teamwork skill. It installs as its own folder, without a clone of this repository; its README has the steps.
