# teamwork config

Machine-specific settings. Step 0 of `SKILL.md` writes `config.md` from this shape on first run, or when the user runs `/teamwork configure`. `config.md` is ignored by Git; this example is not.

```yaml
configured: 2026-12-01            # date step 0 last ran

# Model tiers. SKILL.md names teammates by tier (Fable, Opus, Sonnet, Haiku);
# this maps each tier to the model id passed to delegate_task.
# `none` means the tier is unavailable on this account.
models:
  fable: claude-fable-5-2         # top reasoning; only for one-teammate briefs that ask for it
  opus: claude-opus-5-5           # judgement roles: Architect, Designer, Web designer, 3D, Debugger, Reviewer
  sonnet: claude-sonnet-5-5       # implementation: Builder, Researcher, Integration
  haiku: claude-haiku-5-5         # volume: Light builder, Content creator

# Skills the role briefs call: the full name the session uses (e.g. mattpocock-skills:tdd),
# true when the bare name works, or false = the brief skips that Skill call.
skills:
  pr: true                        # step 7, pull request body shape
  tdd: true                       # Builder, when the brief asks for test-first
  diagnosing-bugs: true           # Debugger
  frontend-design: true           # Designer, Web designer

blender: true                     # Blender MCP reachable; false = no 3D modeler jobs
github_cli: true                  # gh installed and signed in; false = no PR step, no open-PR check

paths:
  skill_dir: ~/.claude/skills/teamwork
  transcripts: ~/.claude/projects # ${CLAUDE_CONFIG_DIR}/projects when that is set
  python: python3                 # `python` on machines without python3

# Preferences
prune_days: 14                    # delete finished .teamwork/<run>/ folders older than this
max_concurrent: 4                 # teammates running at once
```
