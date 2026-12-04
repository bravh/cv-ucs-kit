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

> **Beta.** The kit works, but it is still being proven on real systems. Its guides say which
> facts come from the official help, which were measured, and which are not known yet. Try every
> script on a copy of a job first, and tell the agent when Cabinet Vision does something else
> than the kit said: that is how the kit gets better. The agent is told that the kit is a beta
> and will say so.

**You do not have to explain anything to the person who will use it.** Before the first piece of
work the agent introduces itself in the user's own language: no programming is needed, they
describe what they want, the agent writes and checks the script, and it says in advance what it
may ask for (open a script and close it, move a cabinet, paste a text they did not copy) and why.
`python tools/ucs.py intro` prints those points.

## Why it exists

General AI models do not know this language. They write BASIC (`EndIf`, `' comment`,
`Dim x As Integer`), invent part names, aim at the wrong object in the job tree, and forget that
the program rebuilds every cabinet from a clean state. The kit gives the agent the facts and a
way to check itself.

## What is inside

| Folder | Contents |
|---|---|
| `SKILL.md` | The workflow an agent follows, and the answer format |
| `reference/` | Eleven guides: mental model, the job object tree, parts catalog, the classic language, the JavaScript object model, shapes / CAD / machining, equations, menus (creating parameters, installing, Pre-Build, debugging), patterns, pitfalls, the live system |
| `data/` | System parameters, material parameters, internal part names, the object tree measured from real jobs (names and counts only), the classic language index, the JavaScript object model, ID tables |
| `examples/` | Small, complete, lint-clean scripts in both languages |
| `tools/ucs.py` | Lookup tool and linters for both languages. Python 3, standard library only |
| `tools/live.py` | Optional live tool: reads the scripts and the job tree of the Cabinet Vision on this machine and changes scripts safely (see below). Needs Windows and `sqlcmd`; nothing else in the kit depends on it |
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

## The live tool (optional)

When the agent runs on the same Windows machine as your Cabinet Vision, it can look at your real
system instead of asking you to describe it. You have to agree first; the agent is told to ask.

```
python tools/live.py connect        find the Cabinet Vision database on this machine; the first
                                    time it also prints the introduction the agent gives you
python tools/live.py scripts --all  copy your installed scripts to a working folder
python tools/live.py review         what could be improved, worst first
python tools/live.py system         catalogs, materials, and your own parameter names
python tools/live.py fork 123       copy script 123, switch the original off
python tools/live.py write 456 --file new.ucs    put new code into the copy
python tools/live.py add --name "My rule" --file new.ucs --lang m   install a new script, last in the list
python tools/live.py switch 789 on  switch a script that add installed on (or off)
python tools/live.py restore 123    copy off, original back as it was
python tools/live.py status         proof that no original script changed
python tools/live.py probe on       install a short-lived script that reports the real job tree
python tools/live.py grab           read its report (then: dump, and probe off)
```

What it does to your database, and what it never does:

- `system` only reads: catalogs, materials, and the parameter names stored on your catalog
  cabinets and parts, so the agent can reuse the names you already have.
- It adds rows of its own: copies of your scripts, new scripts you agreed to (`add`, last in
  the list, switched off until `switch ... on`), and one probe script. It changes the code of
  those rows only.
- On your own scripts it changes two things: the on/off switch, and the position in the list
  (to put a copy right after its original). It never changes their code and never deletes
  anything. Every row is saved to a file before it is touched, and `status` compares every
  original with what it looked like at first contact.
- `fork`, `write`, `add`, `switch`, `restore` and `probe` take `--dry-run`: the change is made and undone inside
  one database transaction, so you can see that it would work without changing anything.
- Cabinet Vision keeps scripts in memory. After a change, open any script in the User Created
  Standards screen and close it again: that saves the list and loads the scripts again.
  `status` shows whether it has happened.
- Cabinet Vision keeps a working copy of each JavaScript script you opened in its editor, and
  offers to "restore the old script" when the database row no longer matches it. After the tool
  changes a row it moves that out-of-date working copy into its backup folder, so you are not
  asked. If you are asked anyway, answer No.
- The probe only reads. It writes its report to a file, works only while a switch file exists,
  and switches itself off after 30 minutes. Run `probe off` when you are done anyway.
- Nothing leaves your machine: the tool has no network code. Scripts, backups and reports go to
  the folder `.cv-ucs-kit\live` in your user profile (`--work DIR` picks another one; do not
  pick one under AppData, Cabinet Vision may not see files written there).

## Limits you should know

- This is a beta (version 1.2.0-beta.2). Expect gaps and the odd wrong detail.
- No script produced with this kit has been run by the kit. Cabinet Vision is the only real
  test. Always try a new UCS on a copy of a job first.
- The live tool was measured on one Cabinet Vision 2026 system with one user. Back up your
  database before you let any tool write to it.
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
