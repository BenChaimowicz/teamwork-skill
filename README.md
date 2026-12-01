# teamwork

A [Claude Code](https://claude.com/claude-code) skill: run a brief as a manager. It gates the work, writes a spec, splits it into jobs, delegates each job to a model-bound teammate, watches them, and summarizes.

## Requirements

- Claude Code running inside **T3 Code**. The skill uses T3's orchestration tools (`orchestrator_capabilities`, `delegate_task`, `task_cancel`, `t3_thread_configure`, `t3_thread_read`).
- Python 3, for the token report in `usage.py`.

## Install

```bash
git clone https://github.com/BenChaimowicz/teamwork-skill.git ~/.claude/skills/teamwork
```

It must live at exactly `~/.claude/skills/teamwork`: the skill calls `usage.py` by that path. Restart Claude Code, then run `/teamwork <your brief>`.

## Update

```bash
git -C ~/.claude/skills/teamwork pull
```
