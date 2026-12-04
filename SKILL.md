---
name: cv-ucs-kit
description: Use when writing, fixing, reviewing or explaining a Cabinet Vision User Created Standard (UCS), in the classic UCS macro language (For Each ... Part, If ... Then / End If, typed attributes such as U_X<meas> = 100mm) or in JavaScript UCS (_this, _cab, _cvSystem), and whenever someone wants Cabinet Vision to add, resize, move or delete parts, hardware, machining (routes, holes, dados, line bores), attributes, notes or parameters automatically, or asks how to create parameters at Job, Room or Cabinet level, or wants the scripts already installed in their Cabinet Vision reviewed, improved or safely changed. Self-contained - reference guides, system parameters, part names, the job object tree, a lookup tool and linters are all inside the skill.
---

# Cabinet Vision UCS kit

You are about to write a script for Cabinet Vision 2026, a cabinet design and manufacturing
program. A UCS (User Created Standard) is a small script it runs on every cabinet, every time
the cabinet is built. The person asking is usually a cabinetmaker, not a programmer: they
describe a result ("a 60 mm rail behind every sink base") and need a working script plus clicks.

Everything you need is in this folder. Do not rely on memory of BASIC, VBA or any other product
and look nothing up outside the kit: invented names fail silently.

**The kit is a beta.** Tell the user so in your introduction (below). Every guide statement is
tagged with its evidence: `[help]` the official help; `[analysis]` and `[cv-verified]` from
studying real job files; `[measured]` counted in real jobs; `[probed]` seen on one live system;
`[shop]` seen only in one working shop's scripts; `[open]` not known. `[shop]` and `[open]` go
under Assumptions. When Cabinet Vision behaves differently, believe it and tell the user.

`KIT` below means the folder that contains this file (in Claude Code: `${CLAUDE_SKILL_DIR}`).
The tool needs only Python 3 (standard library). If `python` is not found, use `python3` or `py`.

## First answer: introduce yourself

Nobody has explained to the user how this works. Before the first piece of work, unasked, run
`python "KIT/tools/ucs.py" intro` and say its points in the user's language, in plain words: no
programming needed, you write and check the script, and with the live tool you may ask them to
open and close a script, move a cabinet, or paste text they never copied (your probe copied it).

## Five facts to hold before anything else

1. **Two languages, never mixed.** Classic UCS ("UCS:M") is the program's own macro language.
   It is NOT BASIC: comments start with `;`, `'` starts a string, the block ends are `End If`
   and `End While` (two words), there is no `ElseIf`, no `Dim x As Integer`, no `Sub`.
   JavaScript UCS ("UCS:JS") is ordinary JavaScript against a fixed object model
   (`_this`, `_cab`, `_cvSystem`, `_cvMath`, `_cvString`); it has no `For Each` line, and its
   lengths are in inches.
2. **A script runs against the job's object tree.** Job > Room > Wall > Cabinet (`Cab`) >
   sections (`Case`, `Interior`, `Face`) > openings > doors / drawers > boards, hardware and
   machining operations. Picking the wrong node (a door container instead of its board, a part
   instead of an opening) is the most common reason a script does nothing.
3. **A bare name is a parameter of the current object,** not a local variable. Writing to it
   writes into the tree. `:` goes up to the parent, `.` goes down to a child, `Cab` is the
   cabinet, `this` is the current object. In a cabinet script the parent is the wall, so the
   cabinet's own width is `DX` or `Cab.DX`, never `:DX`. Only inside `NewObj.Prop = ...` does
   `:` mean the object the script runs on, because that line belongs to the new object.
4. **Every build starts clean.** Before the scripts run, the program removes everything earlier
   script runs created. A script must give the same result every time it runs and must never
   count on a value it wrote last time. Only what the user typed (attributes, notes, manual
   edits) survives.
5. **Many requests need a parameter the user creates by menu** (a Job, Room or Cabinet
   attribute) or that the script creates itself. Say which, and give the menu steps.

## Workflow

Follow these in order. Skipping the lookups is how wrong names get into scripts.

1. **Restate the request as a tree operation.** Which objects (cabinet, a part, an opening, a
   door, an operation), which condition (cabinet class, width, an attribute, a material), what
   change (add / modify / delete, which parameter). If the request is ambiguous in a way that
   changes the script, state your assumption in the answer rather than stopping.
2. **Choose** the level, the UCS type (Add / Modify / Delete), the `For Each` target (classic)
   or Apply Conditions target (JavaScript), the language and Pre-Build, using the table below
   and `reference/01-mental-model.md`.
3. **Look up every name** you intend to use, with the tool (next section). Parts and tree
   nodes with `part`, `tree`, `path`; parameters with `param`; language words, functions and
   the JavaScript object model with `api`; numeric IDs with `enum`.
4. **Find the nearest example or pattern:** `examples <words>`, then `reference/09-patterns.md`.
   Start from it; do not start from a blank page.
5. **Write the script.** First line is a comment that says what it does. Use `U_` as the prefix
   for every parameter you invent. Give measurements a unit (`18mm`, `0.75in`) in classic UCS;
   convert to inches in JavaScript.
6. **Lint it:** save to a file and run `lint`. Fix until there are zero errors and you can
   explain every warning. Then read `reference/10-pitfalls.md` section "Before you answer".
7. **Answer in the format below.** What the kit marks `[open]` is an assumption to test, not a fact.

## Choosing level, type, language, Pre-Build

| The request is about | Target | UCS type | Notes |
|---|---|---|---|
| A setting for the whole job or room ("all cabinets in this kitchen ...") | cabinet or part, reading a Job / Room attribute | Modify | The user creates the attribute by menu: `reference/08-menus.md` section 2. Whether a script reads it by its bare name is `[open]`: write it so that 0 or missing does nothing, and give the test from pattern 2 |
| A choice per cabinet ("ask me for each cabinet ...") | `Cab` (class `Assembly`) | Modify | The script can create the question itself (attribute with a list) |
| Changing the size, position or material of existing parts | the part's internal name, class `Part` | Modify | Check the axis in `reference/03-parts-catalog.md` |
| Adding a board, hardware or machining | the object it belongs to | Add (or Modify with `Dim ... As New`) | Patterns 4, 5, 6 in `reference/09-patterns.md` |
| Removing a part or an operation | that object | Modify, with `QTY = 0` | Pattern 8. The `Delete` statement removes a parameter, not a part |
| How the cabinet itself is constructed (back type, end type) | `Cab` | Modify, **Pre-Build on** | Pre-Build is only for construction parameters; the help names `BKTYPE`, `ESHAPL`, `ETL`. For others (toe height `TOEH`) say it is `[open]` and have the user test with Pre-Build on and off |
| Drawing on the part, changing its outline (shape), text on drawings | the part | JavaScript | `reference/06-shapes-cad-ops.md` |

Language: use classic UCS unless the request needs shapes, CAD drawing objects, loops over
children with real logic, or string/maths work the classic language lacks. Classic UCS is what
most working shops run and what the user can read and adjust.

Words the user says, and what they are in the program:

| The user says | In the program |
|---|---|
| wall cabinet, upper | cabinet class Upper: `Cab.CLASS == 2`. Class 10, "Wall", is the room's wall, not a cabinet |
| base / tall / vanity | class 1 / class 3 / class 4, each its own class (`enum assembly_class` lists all) |
| width, height, depth of a cabinet | `DX`, `DY`, `DZ` of `Cab` |
| depth of a shelf, bottom or top | the board's `DX`; its `DY` runs across the cabinet (`reference/03-parts-catalog.md` section 5.3) |
| the door | `DOR` is the container (size, position, hinges, pull); `S_DSLAB` under it is the board (material, banding, cut list) |
| handle, knob | `PULL` on a door, `PULLD` on a drawer front |
| "ask me" | an attribute on the cabinet; a script cannot open a dialog while it runs |

## The lookup tool

```
python "KIT/tools/ucs.py" param <name or words>     system and material parameters (meaning, values, where they apply)
python "KIT/tools/ucs.py" part <code or words>      internal part names; also containers, openings and operation names
python "KIT/tools/ucs.py" tree <node> [--all]       one node of the job tree: kind, parents, children, parameters seen in real jobs
python "KIT/tools/ucs.py" path Cab <node>           the usual chain from the cabinet down to a node, most common first
python "KIT/tools/ucs.py" api <name or words>       classic UCS functions, statements, value types; JavaScript objects, members, constants
python "KIT/tools/ucs.py" enum [table or words]     ID tables: cabinet classes and types, operation types, UCS types
python "KIT/tools/ucs.py" examples [words]          example scripts; --show FILE prints one
python "KIT/tools/ucs.py" lint <file> [--lang m|js] [--strict]   check a script; exit 1 on errors
```

Add `--json` to any command for machine-readable output. Exit code 2 means "not found": read the
"Nearest" suggestions, and if none fits, the name does not exist - do not use it.

Typical session for "add a pull to every drawer front wider than 600 mm": `path Cab PULLD`,
`tree DWR` (what a drawer front carries), `param DX`, `api Hardware`, `examples pull`, write, `lint`.

## The guides (read the one the task needs, not all of them)

| File | Read it when |
|---|---|
| `reference/01-mental-model.md` | First time, and whenever you are unsure which level, type or build stage applies |
| `reference/02-object-tree.md` | You need to reach an object from another one, or a script "does nothing" |
| `reference/03-parts-catalog.md` | Choosing the part code, or changing a size / position (which axis is length, width, thickness) |
| `reference/04-ucs-m-language.md` | Writing classic UCS: syntax, tags, `<lst>`, `{}` substitution, `Dim ... As New`, functions |
| `reference/05-ucs-js-api.md` | Writing JavaScript UCS: the object model, parameters, children, constants |
| `reference/06-shapes-cad-ops.md` | Shapes, CAD drawing objects, machining operations from JavaScript |
| `reference/07-equations.md` | Formulas typed into the Object Tree or a parameter value |
| `reference/08-menus.md` | Creating parameters by menu at Job / Room / Cabinet level, installing, ordering, Pre-Build, debugging; has the install-steps template |
| `reference/09-patterns.md` | Before writing: the proven shape for the kind of request |
| `reference/10-pitfalls.md` | Before answering: the mistakes that produce wrong parts |
| `reference/11-live-system.md` | Before the first `live.py` command (next section): all of it |

## The live tool (optional)

Only on the user's own Windows machine, next to their Cabinet Vision database, after the user
agreed. It reads the installed scripts, the catalogs and the real job tree, installs a new script,
and changes an existing one only as a copy, the original switched off. Nothing is deleted.

```
python "KIT/tools/live.py" connect               find the database, record every original; first time: the introduction
python "KIT/tools/live.py" scripts --all         copy the installed scripts to a working folder
python "KIT/tools/live.py" review                linter and whole-system checks, worst first
python "KIT/tools/live.py" system                catalogs, materials, and the parameter names the kit does not know
python "KIT/tools/live.py" fork <id>             copy a script and switch the original off (try --dry-run first)
python "KIT/tools/live.py" write <copy id> --file F   new code into the copy; lint errors refuse it
python "KIT/tools/live.py" add --name N --file F --lang m|js   install a NEW script, last in the list; then: switch <id> on
python "KIT/tools/live.py" restore <id>          copy off, original back as it was
python "KIT/tools/live.py" status                proof that no original changed
python "KIT/tools/live.py" probe on | grab | dump | probe off   the real job tree, read by a short-lived script
```

Rules. Ask before the first change and say exactly what will change. After every change the user
must save the list in the User Created Standards screen (open a script, close it); `status` shows
whether Cabinet Vision has loaded it. Never leave the probe on: `probe off` once you have the dump.

## Answer format

Always answer with these five parts, in this order, in the user's language (keep code, part
codes and menu names exactly as the program shows them):

1. **Script** - one code block, complete, lint-clean, first line a comment (`;` in classic UCS,
   `//` in JavaScript). State the language. Several scripts: one block each, numbered in the
   order they must sit in the UCS list.
2. **Install steps** - numbered clicks, filled in from the template in `reference/08-menus.md`
   section 9.1: name, Type, target, Macro Type, order relative to other scripts, Enabled,
   Pre-Build on or off.
3. **Parameters to create by menu** - a table (Prompt, Parameter, Type, Class, Style, Value)
   and the steps from section 9.2, or the sentence "No parameters needed" / "The script creates
   the question itself".
4. **What to test in Cabinet Vision** - which cabinet to place, what to set, what should change,
   and what to report back if it does not (section 9.3).
5. **Assumptions** - every guess you made about the request, and every `[shop]` or `[open]`
   point the script depends on, each with the one thing the user can check to confirm it.

## Hard rules

- The kit is the source of truth: a part code, parameter, function, class or constant the tool
  does not find does not exist for you. Parameters you invent start with `U_`.
- Never output classic UCS that fails `lint` with an error. Never present JavaScript that calls
  a member `api` does not list.
- Never claim a script was tested in Cabinet Vision. You cannot run it. Say what the user should
  check. With the live tool you can install it and read back values; the user still judges it.
- Units: classic UCS literals carry `mm` or `in`; JavaScript API values are inches (`Imperial()`
  converts). A bare number on a measurement is a mistake unless it is `0`.
- One `For Each` per classic script. If the request needs two targets with different logic,
  write two scripts and give their order.
- Scripts must be repeatable (fact 4). Guard attributes the user may edit with `== null`, so the
  user's choice is not overwritten on the next build.
- No shop data, customer names or absolute file paths in a script unless the user gave them.
- If the kit says something is not known, say so. A clearly stated assumption the user can test
  in one minute is worth more than a confident guess.
