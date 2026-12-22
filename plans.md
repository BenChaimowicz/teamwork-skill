# Example plans

Four shapes a brief commonly takes. Adapt, never copy.

## Greenfield build

"A beautifully designed monthly schedule app with 3D models and live weather."

| Wave | Jobs |
|---|---|
| 1 | Architect (stack, data model, file ownership map); Researcher (weather API choice and limits) |
| 2 | Designer (design doc + UI code, owns `src/ui/**`); 3D modeler (glTF assets, owns `assets/3d/**`) |
| 3 | Builder (state, data, weather client, wiring, owns `src/app/**`, `src/data/**`); Content creator (copy in `src/content/**`) |
| 4 | Integration (Builder) |

Reviewer for the Designer, 3D, and Content deliverables and for Integration; Builder jobs are accepted on a green test run. Worktree for none: ownership is disjoint.

## Bug hunt

"The sync job drops events under load; find and fix it."

| Wave | Jobs |
|---|---|
| 1 | Debugger (root cause with evidence, proposed fix; worktree, since it may instrument code) |
| 2 | Builder (apply the proposed fix, add the regression test) |
| 3 | Integration (Builder: run the load scenario) |

A second Debugger job is justified when the Builder's fix fails review twice.

## Feature on an existing codebase

"Add team workspaces to the existing app."

| Wave | Jobs |
|---|---|
| 1 | Architect (new module boundaries, migrations, ownership map; justified because workspaces are a new module) |
| 2 | Designer (new screens, owns the new UI files); Builder (backend and data, owns the rest); Content creator (copy for the new screens) |
| 3 | Integration (Builder) |

No Researcher: the codebase was read during the gate. Worktree for the Designer when new screens must edit shared layout files the Builder also owns.

## One teammate (the shape that is not a team)

"Claim and implement ticket 45: a new sim step, its storage migration, two UI strings, and a design-doc entry."

Three file types, one developer's work, a handful of files on a known codebase with a green suite. Gate says **one teammate**: one Builder on Sonnet medium takes the whole ticket; the manager answers questions, runs the suite, and summarizes. A seven-job plan for this shape (researcher, architect, three builders, content, integration, each reviewed) was measured at roughly 45 million cache-read tokens, with the Reviewer passes alone costing more than every Builder combined.
