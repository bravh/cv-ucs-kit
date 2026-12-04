# cv-ucs-kit

A self-contained kit that lets an AI agent write correct **Cabinet Vision User Created Standards
(UCS)** from one request, in both languages the program accepts:

- the classic UCS macro language (`For Each DOR Part` ... `End If`), and
- JavaScript UCS (`_this`, `_cab`, `_cvSystem`).

You describe what you want in a cabinetmaker's words. The agent answers with the script, the
clicks to install it, the parameters to create by menu (Job, Room or Cabinet level), what to
test, and what it had to assume.

Built against Cabinet Vision 2026. Nothing is fetched at run time: no help files, no database,
no network.

## Why it exists

General AI models do not know this language. They write BASIC (`EndIf`, `' comment`,
`Dim x As Integer`), invent part names, aim at the wrong object in the job tree, and forget that
the program rebuilds every cabinet from a clean state. The kit gives the agent the facts and a
way to check itself.

## What is inside

| Folder | Contents |
|---|---|
| `SKILL.md` | The workflow an agent follows, and the answer format |
| `reference/` | Ten guides: mental model, the job object tree, parts catalog, the classic language, the JavaScript object model, shapes / CAD / machining, equations, menus (creating parameters, installing, Pre-Build, debugging), patterns, pitfalls |
| `data/` | System parameters, material parameters, internal part names, the object tree measured from real jobs (names and counts only), the classic language index, the JavaScript object model, ID tables |
| `examples/` | Small, complete, lint-clean scripts in both languages |
| `tools/ucs.py` | Lookup tool and linters for both languages. Python 3, standard library only |
| `tests/` | Unit tests, and deliberately wrong scripts the linters must catch |
| `authoring/` | The one-off scripts that generated `data/` (not needed to use the kit) |

Every statement in the guides carries its evidence: `[help]` the official help, `[analysis]` /
`[cv-verified]` from studying real job files, `[measured]` counted in real jobs, `[probed]`,
`[shop]` seen only in one working shop's scripts, `[open]` not known. What is not known is
listed at the end of each guide instead of being guessed.

## Install

Requirements: Python 3.8 or newer on the PATH. Nothing to `pip install`.

**Claude Code, as a skill**

```
git clone https://github.com/bravh/cv-ucs-kit ~/.claude/skills/cv-ucs-kit
```

**Claude Code, as a plugin**

```
claude plugin marketplace add bravh/cv-ucs-kit
claude plugin install cv-ucs-kit@cv-ucs-kit-marketplace
```

**Other agents (Cursor, Copilot, Gemini CLI, Codex, any agent that reads a repository)**

Clone the repository into, or next to, the project you work in. `AGENTS.md`, `GEMINI.md`,
`.github/copilot-instructions.md` and `.cursor/rules/cv-ucs.mdc` all point the agent at
`SKILL.md`.

## Use

Ask in plain words. For example:

> Every base cabinet wider than 900 mm should get a 60 mm stretcher across the back, 100 mm
> below the top. I want to switch it off per room.

The agent looks up the parts and parameters, starts from the nearest pattern, lints the script
and answers with: **Script**, **Install steps**, **Parameters to create by menu**, **What to
test in Cabinet Vision**, **Assumptions**.

You can use the tool yourself:

```
python tools/ucs.py param base cabinet depth
python tools/ucs.py part left end
python tools/ucs.py tree DOR
python tools/ucs.py path Cab PULL
python tools/ucs.py api GetParameterValue
python tools/ucs.py enum assembly_class
python tools/ucs.py examples pull
python tools/ucs.py lint my_script.ucs
```

Exit codes: `0` found / lint clean, `1` lint errors, `2` not found or usage error. Add `--json`
for machine-readable output.

## Limits you should know

- No script produced with this kit has been run by the kit. Cabinet Vision is the only real
  test. Always try a new UCS on a copy of a job first.
- The object tree was measured from the jobs of one metric shop. Counts show what is usual
  there; a shop that builds differently will see other parts more often, and parts that shop
  never used appear in the part list but carry no tree data.
- Some menu details (exact button names in a few dialogs, what forces a rebuild) are not stated
  in the help. The guides say so where it matters, and the agent will ask you to confirm them.
- The reference was taken from the 2026 help. Older versions may lack features, JavaScript UCS
  in particular. The JavaScript shape functions need an xShaping licence.

## Tests

```
python -m unittest discover -s tests
```

## Licence

MIT for the kit's code, guides and examples: see `LICENSE`. This project is independent and is
not made, endorsed or supported by Hexagon. CABINET VISION is a trademark of its owner.
