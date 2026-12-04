# 11 - The live system: reading and changing the user's own scripts (Cabinet Vision 2026)

Audience: an AI agent that may use `python tools/live.py`. Read this whole guide before the first command. Everything else in the kit works offline without the live tool.

Tags: `[probed]` measured on a real Cabinet Vision 2026 system; `[help]` official help; `[analysis]` worked out, not stated in the help; `[open]` not settled.

Beta: every `[probed]` fact here was measured on ONE system (one machine, one user, version 2026). Another version, a network database or several users at once may behave differently. So: try each change with `--dry-run` first, run `status` after it, and when the program does something this guide does not describe, stop changing things, tell the user what you saw, and put it under Assumptions.

## 1. When to use it, and when not

The live tool is OPTIONAL. It works only where you run on the same Windows machine as the user's Cabinet Vision database. If you run anywhere else (a chat, another computer, a Mac), skip this guide: write scripts with `SKILL.md` and the offline tools, and ask the user to paste what you need.

| Use it when | Do not use it when |
|---|---|
| The user asks what scripts are installed, or for a review of them | You are not on the user's Windows machine |
| You must change a script that is already installed, or the user wants you to install a new one | The user would rather install it by menu: give the click steps of `08-menus.md` |
| You need real values from a job (the object tree) | The user has not agreed to the tool touching the database |

Privacy: scripts, backups and dumps are written to a working folder on the user's own machine (`--work DIR`, or the default `.cv-ucs-kit\live` in the user's profile folder). Never put it under AppData: when the tool runs inside a packaged Windows app, files written there go to that app's private copy and Cabinet Vision does not see them. [probed] Nothing is sent anywhere; the tool has no network code. Do not paste whole scripts or dumps into other services. Tell the user where the folder is.

### 1a. The first connection: introduce yourself

The user is usually a cabinetmaker who was told only "describe what you want". Nobody explained to them why an assistant asks them to open a script and close it, to move a cabinet, or to paste text they never copied. You explain it, once, before the first piece of work and without being asked.

The first `connect` on a computer prints the introduction (`first_connection: True`, then the points); `live.py intro` and `python tools/ucs.py intro` print it at any time. Say the points in the user's own language and in your own plain words, six to eight short sentences, no commands, no file names. Then ask what they want to make. A later `connect` prints only the date of the first one: if this user has not had the introduction from you in this conversation and does not seem to know the routine, give it in two or three sentences.

What the user must have heard before you ask for it:

| You will ask | Say in advance |
|---|---|
| "Open any script in User Created Standards and close it again" | Cabinet Vision keeps scripts in memory; this makes it load your change (section 5) |
| "Move a cabinet a little" | A short-lived script of yours, which only reads, then writes down what that cabinet really holds (section 8) |
| "Paste into the chat" | Only when you cannot read the report file yourself (`--clipboard`, section 7). They will see text they did not copy: your script put it on the clipboard, and what they had copied before is gone |
| Nothing | You never change or delete one of their scripts: you work on a copy and can switch the original back on |

## 2. What it can see and what it cannot

| It can | It cannot |
|---|---|
| List every script: order, name, type, language, on/off, Pre-Build, target, public variables, code [probed] | List the parameters of an object: a script can only ask for a name [probed] |
| Review them: kit linter plus the checks of section 6 | Know a parameter it was not given a name for |
| Read the catalogs: which parameter names are stored on catalog cabinets, parts, operations, materials, schedules and constructions, with their values; the names of cabinets, materials, schedules, constructions, connections (section 10) [probed] | See a job: the catalog says what a new cabinet starts with, not what a placed cabinet holds now |
| Copy a script, edit the copy, switch the original off, switch it back on | Edit the code of an original, delete anything |
| Install a new script as a row of its own, last in the list, and switch it on or off (section 6a) | Put it in the middle of the list, give it public variables, or remove it again: the user does those in the screen |
| Read the job tree with real values through the probe (section 8) | See the job without the user's help: a probe only runs when Cabinet Vision runs scripts |

Names for the probe come from the kit (`data/`), from the user's own scripts and, when `system` was run, from the parameter names stored in the catalogs, baked in when the probe is built. [analysis] On the measured system that raised the list from about 830 names to 1157. [probed] A parameter that none of the three names will not be in a dump: run `system` before `probe on`. `HasParameter(name)` also answers true for parameters that live higher up: a cabinet "has" its wall's and room's parameters, so a dump marks which ones are local to the cabinet. [probed] `GetParameterValue(name, true)` looks at that object only and gives null for an inherited name; on one cabinet it marked 58 of 103 values as its own. [help] [probed] Inherited values are real values of that cabinet, but the owner is the wall or the room.

## 3. Commands

| Command | What it does |
|---|---|
| `live.py connect [--server S] [--database D]` | find or ping the server, save the setting, record what every original looks like. Write the server as `localhost\NAME`. On the first connection it also prints the introduction for the user (section 1a) |
| `live.py intro` | print that introduction again |
| `live.py scripts [--all]` | export every script to the working folder; `--all` adds the disabled ones |
| `live.py review [--limit N] [--refresh]` | the review of section 6, worst first; `--refresh` reads the database again first |
| `live.py show <id>` | print one script with its settings |
| `live.py fork <id> [--name N] [--dry-run]` | make a copy, switch the original off |
| `live.py write <id> --file F [--force] [--dry-run]` | put new code into a copy |
| `live.py add --name N --file F --lang m\|js [--type add\|modify\|delete] [--apply-class cabinet\|part] [--apply-to NAMES] [--prebuild] [--on] [--force] [--dry-run]` | install a NEW script as a row of the tool's own, last in the list, switched off unless `--on` (section 6a) |
| `live.py switch <id> on\|off [--dry-run]` | switch a script that `add` installed on or off |
| `live.py restore <id> [--dry-run]` | switch the copy off, the original back to its old state |
| `live.py status` | state of everything the tool made; proof that originals are unchanged |
| `live.py probe on [--level tree\|deep] [--minutes N] [--clipboard] [--trace]` | install and arm the probe |
| `live.py probe off` | disarm and switch the probe off |
| `live.py probe make --out F [--clipboard]` | write the probe to a file and arm it, for the user to install by hand |
| `live.py grab [--from file\|clipboard\|PATH\|-]` | read the probe's report |
| `live.py dump [--cab N]` | show the latest grabbed dump, or one cabinet |
| `live.py system [--refresh]` | read the catalogs once (read-only), save them in the working folder, print the summary of section 10 |
| `live.py system params [words] [--level L] [--all]` | parameter names the kit does not know; `--all` adds the known ones; level is cabinet, part, operation, material, schedule or construction |
| `live.py system param NAME` | one name: what the kit says, where it is stored, its commonest values, which of the user's scripts use it |
| `live.py system find WORDS` | search the names of catalog cabinets, materials, schedules, constructions, connections and catalogs |

Global options: `--work DIR`, `--json`. `fork`, `write`, `add`, `switch`, `restore` and `probe on/off` take `--dry-run` where listed: use it first, it proves the change against the real tables and changes nothing. Look-ups stay with `python tools/ucs.py param <name>` and `... lint <file>`.

## 4. Safety rules (not negotiable)

1. NEVER change the code of an original script. Only a copy the tool made can be written. `write` on an original is refused.
2. NEVER delete anything: no script, no row. Undo is `restore`, which only switches rows on or off.
3. To change a script: fork it, then edit the COPY. The fork switches the original off so the two do not both run.
4. Every row is backed up (a file in the working folder) before the tool touches it.
5. `live.py status` is the proof: it lists the copies and reports `originals_changed` and `originals_missing`. Both must be empty. Run it after every session and say so.
6. ASK THE USER before the first write in a session, and say exactly what will change: "I will copy script 'NAME' (id 12), switch the original off, and put my edited code into the copy. The original's code is not touched. Shall I go ahead?" One yes covers that one change, not later ones you did not describe.
7. Reading (`connect`, `scripts`, `review`, `show`, `status`, `dump`) needs no extra question, but tell the user you are reading their scripts.
8. If a command says Refused, report it. Do not look for a way round it (no `--force` on lint errors without telling the user what the errors are).
9. A NEW script is a row of the tool's own (`add`). It goes last in the list and is switched off unless you pass `--on`; `switch` turns it on or off and `write` changes its code. The tool never removes it: to get rid of it the user deletes it in the User Created Standards screen.

## 5. Cabinet Vision keeps scripts in memory

[probed] A row added or changed in the database takes effect only when Cabinet Vision loads its scripts again. Until then the old copy keeps running, even if the row is switched off or its code replaced.

What makes it load: the script list being SAVED in the User Created Standards screen. Opening a script there and closing it again did it every time; a new job also did it. [probed] The user saying "I opened and closed the screen" is not enough: twice that produced no load. [probed] You can see the load yourself: at that moment Cabinet Vision saves every row, so all rows get the same time stamp. `live.py status` reads this: `list_saved_at` is that moment, and `waiting_for_reload` lists the tool's rows written after it. Do not ask the user to test while a row is in that list.

After EVERY change (`fork`, `write`, `restore`, `probe on`, `probe off`) tell the user, in these words:

> Cabinet Vision keeps your scripts in memory. Please open the User Created Standards screen, open any script and close it again, so the list is saved and the scripts are loaded again. Then rebuild the cabinet you want to test.

Then run `status` and check that `waiting_for_reload` is empty. When it saves, Cabinet Vision did not write an old copy back over a changed row. [probed]

"Do you want to restore the old script?" [probed] Cabinet Vision keeps a working copy of a UCS:JS script that was opened in its script editor, in a file (`Temp\UCSJS\fn<name>.js` in its program-data folder), and leaves it there. Exactly which editor action writes the file is [open]: it appeared on one open and not on a later one. When that script is opened and the file differs from the row, it asks whether to restore the old script. With the file moved aside, the same script opened with no question. [probed] A yes puts the FILE's text back into the row, which undoes a change made in the database: seen once, an already switched-off probe came back that way. The tool prevents the question: after `write`, `probe on` and `probe off` it moves the out-of-date working copy into its backup folder (the result lists it under `working_copies`; nothing is deleted). `connect` finds the folders. If a result carries a `note` that the copy could not be moved, tell the user to answer No to that question. How the file is named for a script with non-ASCII letters in its name is [open]; the tool tries two spellings.

The script editor breaks every line longer than 2047 characters in two when a script is opened and saved. [probed] A long string or a long array on one line then becomes a syntax error box on every rebuild. Keep every line short; `write` refuses a line over 2000 characters.

## 6. Safe-edit workflow

1. `connect` (on the first connection, give the user the introduction it prints, section 1a), then `scripts --all`, then `system`, then `review`. Read the findings; they are suggestions, not orders. Before you use a parameter name the user mentions, or one a script of theirs reads, run `system param NAME`.
2. Choose the script. `show <id>` to read it with its settings (target, Pre-Build, variables).
3. Write the new code to a file in the working folder. Lint it offline: `python tools/ucs.py lint <file>`.
4. Ask the user (rule 6). Then `fork <id> --dry-run`, then `fork <id>`.
5. `write <copy id> --file F --dry-run`, then `write <copy id> --file F`. Lint errors refuse the write.
6. Tell the user the sentence of section 5. Wait.
7. The user rebuilds and tests. Ask what they see.
8. Wrong: `restore <id>` (the copy goes off, the original goes back to its old state). Right: leave it, and say that the original is still there, switched off, and how `restore` brings it back.
9. `status`, and report that no original changed.

### 6a. Installing a new script

1. Write the script and lint it offline, as `SKILL.md` says. Run `connect`, `scripts --all` and `review` first, and search the exported scripts for the parameters and the target your script writes: two scripts that set the same parameter on the same target fight, and the later one in the list wins.
2. Ask the user (rule 6): "I will add a new script named 'NAME' at the end of your list, switched on. None of your own scripts is touched. Shall I go ahead?"
3. `add --name NAME --file F --lang m --dry-run`, then the same without `--dry-run`, with `--on` when the user agreed to have it running. A classic script names its target in its `For Each` line. A JavaScript script needs `--apply-class cabinet` (any cabinet) or `--apply-class part --apply-to NAMES` (`S_DSLAB`, `DOR|DWR`). Lint errors refuse the add.
4. Tell the user the sentence of section 5, then `status` until the new row is no longer under `waiting_for_reload`.
5. The script is LAST in the list, so it runs after every other script. If it must run before one of them, tell the user to move it with Up in the screen and to save.
6. Wrong result: `switch <id> off`, correct the file, `write <id> --file F`, `switch <id> on`, and the sentence of section 5 each time.
7. `add` cannot create public variables or Job / Room attributes: the user creates those by menu (`08-menus.md`).
8. In your answer, the Install steps part says what you installed (name, id, on or off, last in the list) and what the user still has to do (save the list, move it if the order matters). Give the click steps only when the user will install by hand.

What the review checks, per script and across the system:

| Code | Meaning |
|---|---|
| linter findings | the kit's linter for the script's language (`macro_type` decides, never a guess) |
| `clipboard-unguarded` | a clipboard write with no `if` or flag around it (section 7) |
| `alert-unguarded` | `alert` / `Alert` with no `if` around it: a message box on every run [help] |
| `js-no-apply-condition` | a UCS:JS script with an empty apply condition |
| `prebuild-on-part-change` | Pre-Build on, but the script adds or deletes parts or changes X Y Z DX DY DZ. Pre-Build is for construction parameters only [help] |
| `empty-script`, `long-script` | no code; over 400 lines (consider splitting) |
| `same-name` | two enabled scripts with one name |
| `leftover-copy` | an enabled script directly followed by a disabled one of the same name stem. Needs `scripts --all` |
| `same-parameter-same-target` | two enabled scripts assign the same parameter on the same target. The later one wins; name both when you report it |
| `empty-divider` | a divider with nothing enabled below it |

The guard test is a simple scan of the indentation. A "check by eye" note can be wrong; a missing note is the worse error, so read the line before you report it.

## 7. The clipboard rule

Field rule, from long use and not measured here: a script that writes the clipboard on every rebuild can crash Cabinet Vision in some screens (cabinet-level sectioning is one). [analysis] So: no clipboard call without a flag, in anything you write or fix, and switch the flag off when the debugging is done. The call itself works: `_cvSystem.CopyToClipboard(text)` returned true for 1,310,720 characters. [probed]

```ucsjs
// Writes a debug line to the clipboard only when the flag is switched on
var DEBUG = false;
var lines = [];
lines.push('rebuilt ' + _this.GetParameterValue('NAME'));
if (DEBUG) {
    _cvSystem.CopyToClipboard(lines.join('\n'));
}
```

The probe follows the same rule: its report goes to a file. The clipboard is OPT-IN (`--clipboard` on `probe on` or `probe make`), for the case where you cannot read the user's files and they must paste the report to you.

## 8. The probe: seeing the real job tree

The probe is a UCS:JS script the tool installs for a short time. It reads, it never changes the job (no `SetParameter`, no `CreateChild`, no `Alert`).

1. `probe on` (add `--level deep` for what is special about each object; `--minutes N` sets how long it stays armed, default 30). Ask the user first (rule 6): it adds one script row to their list.
2. Tell the user the sentence of section 5, then: "Move one cabinet, or reopen the job to get every cabinet."
3. `grab`, then `dump` (or `dump --cab N`). Read it; the dump is also saved in the working folder.
4. `probe off`. Always. Then the sentence of section 5 again, so the memory copy stops too.

No report after the user moved a cabinet? Find out which step failed before you ask them to do anything again:

| Check | Meaning |
|---|---|
| `status` lists the probe under `waiting_for_reload` | Cabinet Vision has not loaded it. The user must save the list (section 5) |
| The user pastes text that starts like an older report | It is old clipboard content. The probe writes a file; nothing needs pasting |
| Loaded, still no report | `probe on --trace`, reload, move a cabinet, then read `cvk_probe_trace.txt` in the user's temp folder. It has one line per step: started, switch file found or not, report written, or the error |
| Cabinet Vision asks the user to restore the old script | An out-of-date working copy (section 5). The answer is No; run `connect` once so the tool knows the folder and moves such copies aside itself |
| Trace says the switch file does not exist | The working folder is somewhere Cabinet Vision cannot see (AppData, section 1). Use the default folder |

THE PROBE MUST NEVER BE LEFT ARMED. The probe works only while a switch file exists in the working folder and has not expired, and it carries its end time inside its own code as well, so it stops even if the file cannot be read. `probe off` deletes that file first (that silences a probe still in memory), then replaces the row's code with a do-nothing line and switches it off. Do it as soon as you have the dump, also when the grab failed, also at the end of a session. A probe that stays on runs on every rebuild; combined with the clipboard it can crash Cabinet Vision. If the tool fails half way, say so to the user and tell them to switch the "cv-ucs-kit probe" row off by hand in User Created Standards.

Measured facts that shape what a dump shows:

| Fact | Tag |
|---|---|
| A script runs once per matching object. Moving or resizing a cabinet re-runs it on that cabinet and its neighbours only. Opening a job builds every cabinet | [probed] |
| The body runs inside a function, so a top-level `return` is legal. `globalThis` survives between runs until the scripts load again; top-level `var` does not | [probed] |
| `GetParent()` climbs cabinet, `Front Face`, `WALL`, room, job (5 levels, then null). `OBJECT` tells the level: 1 job, 2 room, 4 wall, 5 wall face, 10 cabinet. `OBJID` is unique per object. `CABNO` is null while a cabinet is being placed | [probed] |
| `GetChildren()` is a .NET list: `.Count`, `.Item(i)`. Walking it recursively gives the same objects as `GetDescendants()`. `GetDescendants("CAB")` filters by NAME and found nothing | [probed] |
| `FormatText("{NAME}\|{CLASS}\|{DX}")` reads many values in one call; a missing parameter gives an empty string. One call per object was 2.5 times faster than 14 property reads | [probed] |
| The property `QTY` reads null on most objects: never compare it with 1. `FormatText("{QTY}")` gave `1` on the same objects | [probed] |
| `FormatText("{OBJID}")` and `FormatText("{OBJECT}")` work on every object, from the job down to a part | [probed] |
| `System.IO.File` (`Exists`, `ReadAllText`, `WriteAllText`, `AppendAllText`) and `Path.GetTempPath` work through `ExtendedHostFunctions.type(...)`. COM objects can be created but integer arguments fail: do not use COM | [probed] |
| The probe took 50 to 130 ms per cabinet (35 to 61 objects, 830 names asked) | [probed] |

## 9. The database (for your understanding; the tool does the work)

| Fact | Tag |
|---|---|
| Scripts live in `CVData`, table `dbo.UCS` (SQL Server, Windows authentication). Order is `Ordinal`; type 1 Add, 2 Modify, 3 Delete, 4 Divider | [probed] |
| `MacroType` 0 is UCS:M, 1 is UCS:JS | [probed] |
| UCS:JS target: `ApplyCondition` holds the names (`CAB`, `DOR\|DWR`), `ApplyType` the class (1 assembly, 3 part). Here `CAB` means any cabinet, not an object NAME. UCS:M has `ApplyType` NULL | [probed] |
| Public variables are in `dbo.UCSVariable`; other child tables are keyed by the script id | [probed] |
| A script added by SQL (Modify, apply to `CAB`, JS) was listed and run by Cabinet Vision after a reload | [probed] |
| Text moves in and out of SQL encoded, so quotes and Hebrew letters in names and code are safe | [probed] |
| `fork`, `write` and `restore` were run for real on a switched-off classic script: the copy got the next list position, every later script moved down by one, the copy took the new code, and the original's code was identical before and after (same hash) | [probed] |
| A classic script installed by `add` (Modify, switched off) got the last list position with no doubled positions, and its row held the same values as 23 of 40 of the user's own classic Modify rows it was compared with; the other 17 differ only in carrying an object GUID. `ApplyType` and `ApplyCondition` are NULL on it, as on every classic row | [probed] |
| Cabinet Vision listing and running a classic script installed this way has not been seen yet (for a UCS:JS one it has). Not tried for real either: `--prebuild`, the types Add and Delete, and a JavaScript script for parts (its dry run passed) | [open] |
| That trial did not cover a script that is switched ON (the original was off already, so nothing was switched), and Cabinet Vision had not yet saved its list afterwards | [open] |

## 10. The system inventory: what the catalogs hold

`system` reads the database only; it writes nothing to it. It keeps what it read in `system\system.json` in the working folder, and the other `system` commands answer from that file. Run `scripts --all` first: then each name also shows which of the user's scripts use it. Run it again with `--refresh` after the user changed a catalog.

What a name "not in the kit" is: a parameter the user invented, or a program parameter the kit's lists miss. The tool cannot tell the two apart. A name that the user's own scripts use (`scripts:` in the output) is most likely theirs. Never tell the user a name "does not exist" because the kit does not list it, when `system param` finds it.

| Fact | Tag |
|---|---|
| Catalog cabinets are rows of `dbo.Assembly` (in a catalog, `dbo.AssemblyCatalog`); their stored parameters are in `dbo.AssemblyParameter`, those of their parts in `dbo.AssemblyPartParameter`, of the parts' operations in `dbo.AssemblyPartOperationParameter`. Materials, schedules and constructions have `MaterialParameter`, `ScheduleParameter`, `ConstructionParameter` | [probed] |
| On the measured system: 346 parameter names on cabinets (148 in the kit), 316 on parts (130), 46 on operations (27); 6, 1 and 2 on materials, schedules and constructions (none in the kit) | [probed] |
| These are the values a catalog cabinet STARTS with. A cabinet placed in a job can hold other values, and parameters that scripts added; only the probe shows those | [analysis] |
| Every stored parameter has a type: 1 Measurement, 2 Degrees, 3 Radians, 4 Integer, 5 Boolean, 6 Decimal, 7 PartID, 8 Text, 9 Currency, 10 Unsigned, 11 GUID, 12 ShapeID, 13 Percent. The inventory shows the lowest type id seen for a name; one name was seen with two types (`PID`: Decimal on parts, Measurement on operations) | [probed] |
| A stored value is text. Three forms were seen: a plain value (`15`, `76.2`, `DX950,DY2100,DZ150`); `1\|` followed by an expression (`1\|:DX`, `1\|48mm`, `1\|::NAME`), about 7 in 100 cabinet values; a list, `<lst:N>` followed by `label = value` pairs separated by `\|`. That `1\|` marks an expression is a reading of the values, not a stated fact | [probed] [open] |
| Plain measurement values on this metric system read as millimetres (`76.2`, `25.4`, `20.6375`) and carry rounding noise (`2.999999999999988`). What an imperial system stores is not known | [probed] [open] |
| The database compares names without regard to upper and lower case, and so does the inventory | [probed] |
| Names can start with `_` or `!` (`!CUPDIA` was seen). The probe can only ask for names that are plain identifiers, so a name with `!` is in the inventory but never in a dump | [probed] [analysis] |
| Names of cabinets, catalogs and materials can be in any script (Hebrew was seen); `--json` output is UTF-8 | [probed] |
| Reading everything took under 5 seconds for 1,880 catalog cabinets and 81,000 stored parameters | [probed] |

How to use it in an answer: when the request touches a parameter the user already has (`system param NAME` finds it), reuse that name and its type instead of inventing a `U_` name, and say which cabinets hold it. When you need a material, schedule or construction by name, take the exact name from `system find`.

## 11. Still open

1. Whether anything besides saving the script list and starting a new job makes Cabinet Vision load its scripts again. [open]
2. Behaviour with several users on one database (the tool assumes one). [open]
3. `ApplyType` values other than 1 and 3 (5 was seen once, with `DOR|DWR`). [open]
4. Whether Cabinet Vision on a server install uses a different instance name than `localhost\NAME`. [open]
5. What Cabinet Vision does with the list order when it saves a list it loaded BEFORE a copy was put in the middle of it. A script added at the end survived such a save. After the first real `fork`, have the user save the list, then run `status` and look at the order in the screen before you go on. [open]
6. What the number before `|` in a stored parameter value means, and what an imperial system stores for a measurement (section 10). [open]
7. Whether Cabinet Vision lists and runs a classic script that `add` installed exactly like one made in its own screen. After the first real `add`, have the user save the list and look at the new script in the screen before you rely on it. [open]

## Look it up

> **Look it up** (run from any directory)
> - `python tools/live.py --help` for the live tool (only on the user's Windows machine).
> - `python tools/ucs.py lint <file> [--lang m|js]` before any `write`.
> - `... param <name>`, `... api <name>`, `... tree <node>` for every name you write.
> - Pitfalls: `10-pitfalls.md`. Install steps by menu: `08-menus.md`.

## Not known

1. Every event that makes Cabinet Vision load its scripts again; two are known (section 5).
2. How the tool behaves with several users on one database.
3. What `ApplyType` values other than 1 and 3 mean.
4. Any way for a script to list the parameters of an object: none was found, so the probe asks by name.
5. Which of the names missing from the kit are the user's own and which are the program's.
6. The meaning of the number before `|` in a stored parameter value.
7. Whether a copy placed in the middle of the list keeps its place when Cabinet Vision next saves the list.
8. Whether a classic script installed by `add` behaves in every respect like one created in the User Created Standards screen.
