# 01 - Mental model of a UCS

Read this first. It explains what a User Created Standard (UCS) is, where it runs, what survives a rebuild, and how to choose the right kind of script for a request. The syntax lives in `04-ucs-m-language.md` (UCS:M) and `05-ucs-js-api.md` (UCS:JS). The node names live in `02-object-tree.md`. Equations live in `07-equations.md`.

Source tags used in this kit: `[help]` = stated by the Cabinet Vision 2026 help; `[probed]` = measured by running something; `[analysis]` = worked out by studying real job files and how the program rebuilds them, not stated in the help; `[measured]` = counted in real job data; `[open]` = not settled, do not rely on it.

## 1. Ten facts to keep in your head

1. A UCS is a small script that Cabinet Vision (CV) runs on every matching object each time it builds a cabinet. [help]
2. A UCS can only target a cabinet (Assembly) or something below it: opening, part, operation, hardware, connection. Job, Room, Wall and wall face have a do-nothing script hook. [analysis]
3. The cabinet is rebuilt from scratch on every build. Your script runs again on the fresh result. So a script must give the same answer when run once or ten times. [analysis]
4. A cabinet is regenerated twice every time a job is opened. [analysis]
5. Anything the script sets that CV regenerates is thrown away and set again. Anything stored with a "preserve" flag (an Attribute or Note parameter) stays. [analysis]
6. Use `:=` with an absolute value. Avoid `+=` on a value that is not yours (section 8). [analysis, inference]
7. UCS:M picks targets with `For Each` inside the code. UCS:JS picks targets in a dialog ("Add Apply Conditions"), not in code. [help]
8. In UCS:M a variable is a parameter on the current object. In UCS:JS a `var` is a private JS variable and is not a parameter. [help]
9. Pre-Build is for construction parameters only (back type, end shapes, end types). Never for scripts that add, change or delete parts. [help]
10. When an equation reads a name the current object does not hold, CV looks upward: part, then cabinet, then wall face, wall, room. If nothing is found the value is 0. [help] Whether a bare name inside UCS code climbs past the cabinet to Room and Job is [open] (section 6).

## 2. What a UCS is

CV builds a cabinet from a Construction Method (a catalog recipe). The recipe produces an Assembly: a tree of parts, openings, hardware and connections, each with parameters (X, Y, Z, DX, DY, DZ, AX, AY, AZ, plus many more). A UCS is your own rule that edits that result: change a value, add a parameter, add a part, delete a part. [help]

A UCS is stored in the shop's standards, not in a job. It applies to every job built afterwards. [help]

The UCS list (Utilities, User Created Standards) has these columns. [help]

| Column | Meaning |
|---|---|
| Type | icon: UCS:M (classic macro) or UCS:JS (JavaScript) |
| Order | processing priority; Up and Down buttons change it |
| Name | rename with a second click |
| Description | taken from the first remark (`;`) line of the code |
| Part | the primary part chosen when the UCS was created |
| Pre-Build | apply before the Assembly is built (section 9) |
| Enabled | switch the UCS off without deleting it |

Practical consequence: **write a good first comment line**. It becomes the description everyone sees.

Rule of thumb for "do I need a UCS?" [help]: if only one part or one Assembly changes, edit it by hand in the Object Tree. If two or more Assemblies change, write a UCS. A UCS applies to many Assemblies; Part Intelligence (equations typed in one Assembly's Object Tree) affects only that Assembly.

## 3. UCS types: Add, Modify, Delete, Divider

The wizard offers three kinds of UCS, and the list also supports a visual separator. [help]

| Type | What it does | Typical code |
|---|---|---|
| Add (the wizard calls it linking) | creates something new under a target and gives it values | create a part, an operation or a parameter |
| Modify | changes a value that already exists | `DX = 100mm`, `Y += 10mm` |
| Delete | removes a part or a parameter | `Delete U_FLAG`, or a delete-mark parameter such as `DELALL` |
| Divider | a section header in the list; its code is just `;` | `;` |

The wizard "Link To" targets are Assembly, Opening, Part and Operation. [help] The type is a convenience of the wizard; the code that results is ordinary UCS:M. Re-opening a script in the Wizard discards any manual edits you made in the Code view. [help] So hand-edit only after you are done with the wizard, and never go back.

What the three types change in the generated code is not documented. [open]

## 4. The two languages and when each fits

| | UCS:M (macro) | UCS:JS (JavaScript) |
|---|---|---|
| Targets | `For Each Class` in the code | the Apply Conditions dialog; wildcards `*` `?`; filter with the OBJECT parameter |
| Current object | implicit, also `this` | `_this` |
| Cabinet | `Cab` | `_cab` |
| Variables | parameters on the current object | JS `var`, not parameters |
| Case | not case-sensitive | case-sensitive |
| Functions, collections | none | yes: functions, `Map`, loops, libraries |
| Public variables | defined in the code (`Public Name = value`) | defined in the UCS dialog (Public Variables panel), not in code |
| Units | inches stored; you may type `10mm`, `1in` | numbers are inches; `Imperial(mm)` converts |
| Debug | none | VS Code |

All of the above is [help] except the unit note for JS, which is [probed]: in JS a plain number is inches, and `Imperial(25.4)` is 1.

Wrong in JS: `_this.DY = 'DX + MY_VALUE'` where `MY_VALUE` is a `var`. The string is an equation and `MY_VALUE` is not a parameter. [help]

A script can be converted from M to JS with "Convert to JS". A copy of the M original stays, and "Restore UCS" brings it back and discards the JS. [help]

Libraries exist only for JS. A library named `Math` is used in code as class `_math`, for example `_math.area(w, l)`. [help]

**Choose UCS:M when** the job is a plain rule: set a value, add a parameter, mark something, apply a condition across many parts. Most scripts are this. **Choose UCS:JS when** you need to walk the tree and decide (loops over children, a counter, a lookup table, shared functions, string handling).

Minimal examples, both lint clean.

```
;Raises every adjustable shelf by 10 mm; safe on every build because AS is regenerated
For Each AS Part
Y += 10mm
```

```
//UCS:JS - counts the adjustable shelves under the cabinet
var shelves = _cab.GetDescendants('AS');
_cab.SetParameter('U_SHELFCOUNT', shelves.Count, VAL_INTEGER);
```

The first one relies on a regenerated part (rule 5). The second sets an Attribute-type result on the cabinet and recomputes it each time.

## 5. The levels

Think of five levels, from the top. [help, measured]

```
Job
 +-- Room                     (many)
      +-- Wall                (many)
           +-- Cab            (many; the Assembly your UCS usually targets)
                +-- part / opening / hardware
                     +-- operation / connection
```

A wall face sits between Wall and Cab in the program (`CVWall` holds `CVWallFace`) [analysis], but the stored tree view shows Wall to Cab directly [measured]. `02-object-tree.md` has the full tree.

What each level is for:

| Level | Holds | A UCS can target it? |
|---|---|---|
| Job | job-wide parameters, scenes, materials | no |
| Room | room parameters, walls | no |
| Wall / face | wall parameters, cabinets | no |
| Cabinet (Assembly) | cabinet parameters and the whole part tree | yes (`Cab`, `CAB`) |
| Part / Opening | one board or one opening (door, drawer, tray) | yes |
| Operation / connection / hardware | machining or joining on a part | yes |

A UCS cannot run on Job, Room or Wall. [analysis] But a UCS can **read** upward from a cabinet (section 6).

## 6. Where parameters live and how a name is resolved

Parameters sit on every node. Each part carries a small set (position, size, angle, an id) and many extras. [measured] (The help says only 9 basic parameters are stored per part; measured data shows a door slab carries 23 distinct ones, so treat that sentence as out of date.)

CV says to store each parameter "as high up in the tree as possible". There are four places a value can be overridden: Job, Room, Assembly and Part. [help]

**Reading a bare name.** When an equation reads a name the current object does not hold, CV climbs: Part, Assembly, wall face, wall, room, (job) and stops at the first hit. If nothing is found the result is 0. [help] The help states this for equations in the Object Tree; for UCS code see the open point below.

Consequences:

- A missing name never raises an error. A misspelled name silently reads as 0. The Object Tree equation tester shows `ERROR / Syntax Error` only for syntax mistakes. [help]
- To test existence, compare with `null`: `If U_X == null Then`. [help]
- The first level of an Object Tree equation is always `CAB`, whatever the cabinet is called. [help]

**Paths** use `:` for "parent" and `.` for "child": `:DY` is the parent's DY, `::DZ` is two levels up, `Cab.Interior.AS@2.DX` is a path down. See `02-object-tree.md` and `04-ucs-m-language.md`.

**Writing a name.** A bare assignment writes on the current object. It does not write upward. To write on the cabinet from a part script, use a path such as `Cab.U_FLAG<bool> = True`, or in JS `_cab.SetParameter(...)`. [help, probed]

Whether UCS:M bare-name reads reach Room and Job parameters is not settled. [open] The help's `{job.name}` text example hints that `job.` works as a path root. In UCS:JS, `GetParameterValue('X')` searches up the tree by default and returns null when the name is missing [probed]; whether Room and Job count as ancestors there is also [open], "likely yes".

Parameter flags decide what survives (section 7). The facts you need:

| Flag | Name | Effect |
|---|---|---|
| 0x01 | Evaluated | has been computed |
| 0x04 | Static | never recomputed |
| 0x40 | UserModified | a person changed it |
| 0x80 | MacroModified | a UCS changed it |
| 0x400 | Attribute | custom parameter, preserved |
| 0x1000 | Note | custom note, preserved |
| 0x2000 | System | system parameter, preserved |
| 0x4000 | Catalog | catalog parameter, preserved |
| 0x8000 | MacroGenerated | created by a UCS |

All flags are [analysis]. A parameter is recomputed if it has an equation and is not Static. A parameter is "must preserve" if (0x40 set and 0x80 clear) or any of Attribute, Note, System, Catalog is set.

## 7. The build cycle and what it means for repeatability

**On open** a job runs this sequence [analysis]:

1. UCS switched off, then Build, then Relocate, then the dirty mark.
2. UCS switched on, then Build, then Relocate.
3. Job update.

Every generated cabinet is therefore built twice per open, whatever you did. Generated means a normal catalog cabinet (not a nested non-generated item).

**Inside one cabinet build** [analysis]:

1. `RemoveParts` empties the `Case` section and disposes `Interior` and `Face`. Other children of the cabinet are kept.
2. The Construction Method builds the tree again.
3. Your UCSs run (see section 8 for the two moments).
4. Parts are relocated; connections and operations are created.

**What survives a rebuild** (matched by part id, PID) [analysis]:

- parameters that "must preserve" (section 6);
- description and own id;
- a hand-modified shape;
- the part's material override;
- children you added by hand.

**What does not survive:**

- values the Construction Method regenerates;
- a parameter that a UCS created (flag 0x8000) and is not preserved: it is deleted and made again;
- a macro-modified value (flag 0x80) that is not preserved: the UCS edits are popped, restoring the static value, then your UCS runs again;
- macro-generated children, unless marked to keep (`!SAVEOP`);
- hide-in-cutlist set on a generated part;
- slave operations: they are rewritten when joints are recreated.

A UCS reset removes the previous UCS effects before the UCS list runs again. This is an inference from the code; the exact timing of the flag changes is [open].

**Rules that follow (repeatability).**

| Rule | Why |
|---|---|
| Set absolute values: `U_X := 100mm`, not `U_X += 5` | a non-preserved parameter is reset before each run, so a running total never builds up |
| Guard preserved values: `If U_X == null Then` | an Attribute or Note you created persists; you would add it again |
| Do not count on a value from the previous run | the previous run is erased |
| Do not rely on part order within the same level | regenerated |
| Prefer deriving a value from the tree over storing it | the tree is rebuilt anyway |
| Test by building twice | a script that gives a different result the second time is wrong |

`+=` on a parameter flagged System or Attribute is [open]. Do not use it.

Marking a part for deletion is done with presence or value parameters: on the Case `DELTP, DELBO, DELLE, DELRE, DELBK, DELBN, DELNA, DELMN, DELDD` (presence matters); on the root `DELALL, DELCA` (value matters). [analysis] The help prefers the Section editor "Hide Parts" over `QTY = 0`, because CV recreates the part every rebuild and then applies QTY = 0. [help]

Hand-added parts are normally ignored by UCSs. The parameter `UCSMOD = 1` ("Allow UCS Modification") lets a UCS see hand-added parts; it does not work for parts a UCS added. [help]

## 8. Evaluation order

The help describes it like this. [help]

1. CV generates the Assembly from the Construction Method and creates the Connections.
2. UCSs are processed for the Assembly, its Parts and its Connections.
3. Parts are generated.
4. Parts are relocated.
5. The connector creates Operations.
6. UCSs are processed again for the objects the connections made.
7. Those objects are built.
8. They are relocated.

It is a two-loop process. UCSs run in list order (the Order column). Within one UCS the tree is walked in Object Tree order: a higher branch's children first, then the next branch.

The program shows two call sites for the cabinet itself: one before parts exist (the analysis step, flagged "pre") and one after parts exist. [analysis] The help's order (build, then UCS) and the program's two call sites do not match exactly. For you: a UCS that touches parts and operations runs when they exist; only the Pre-Build setting makes it run before parts exist. Which trailing argument means Pre-Build is [open].

Operations created by a connection (hinge bores, shelf-pin holes) do not exist in the first loop. A UCS that edits them runs in loop 2. If you do not see the effect, check that the target class exists at that moment.

## 9. Pre-Build

Pre-Build makes a UCS run before the Assembly is built from its construction parameters. [help]

Use it only to change inputs of the Construction Method, such as `BKTYPE` (back type), `ESHAPL`, `ESHAPR` (end shapes), `ETL`, `ETR` (end types). Do not use it for scripts that add, modify or delete parts, or that change `X`, `Y`, `Z`, `DX`, `DY`, `DZ`, `AX`, `AY`, `AZ`: those take effect on their own. [help]

Test procedure [help]:

1. Try the UCS without Pre-Build.
2. If the result shows only after a Room rebuild, turn Pre-Build on.
3. If the result does not show even after a rebuild, Pre-Build will not help.

Help example (needs Pre-Build ON; the second help example is the single line `ESHAPL = 2` under `For Each CAB Assembly`):

```
;Deletes Finished Back on Cabinets @ Peninsula Walls
For Each Cab Assembly
If ::DZ < Imp(.5) Then
BKTYPE = 0
End If
```

In this example `::DZ` reads the wall two levels above the cabinet (the code comment says "peninsula wall"). The meaning of one `:` versus two is inferred as face versus wall; [open] for the face names.

Pre-Build is also a column in the UCS list, so it is a per-UCS switch, not a line in the code.

## 10. Decision table: "the user asks for X"

Find the closest row. "Pre-Build" is yes only when the change is a construction input.

| User asks for | Level | UCS type | For Each target | Language | Pre-Build |
|---|---|---|---|---|---|
| Change a cabinet-wide setting (back type, toe, end type) | Cabinet | Modify | `Cab Assembly` | M | yes if it is a construction parameter, else no |
| Link left or right finished end | Cabinet | Modify | `CAB Assembly` | M | yes (`ESHAPL`, `ETL`) |
| Add a custom flag or note visible in the Object Tree | Cabinet | Add | `Cab Assembly` | M | no |
| Raise, lower or shift every adjustable shelf | Part | Modify | `AS Part` | M | no |
| Make every door slab 3 mm thinner or add a property to it | Part | Modify | `S_DSLAB Part` | M | no |
| Mark tall doors | Part | Add (parameter) | `S_DSLAB Part` | M | no |
| Remove a toe board or the back | Cabinet | Delete | `Cab Assembly` using a delete-mark parameter | M | no |
| Change hole positions (hinge bore, shelf pin) | Operation | Modify | operation class names, see `03-parts-catalog.md` | M or JS | no |
| Rule that depends on the number of children | Cabinet | Modify | none in code (Apply Conditions) | JS | no |
| A shared helper used by several scripts | any | any | Apply Conditions | JS library | no |
| A value that the user types on the cabinet | Cabinet | Modify | `Cab Assembly`; the script creates an attribute (`U_X<meas> = 0mm` inside `If U_X == null Then`), or the user creates it by menu (`08-menus.md` section 2) | M | no |
| Apply the rule on one cabinet only | none | none | no UCS; edit the Object Tree | none | no |
| Change room or job settings | none | none | no UCS possible; edit by hand or by catalog | none | no |

Reading rules for the table:

- The For Each class strings for the part-level rows are the internal part names. They are listed in `03-parts-catalog.md`. The mapping from tree class to For Each class is only partly documented. [open]
- When the same value must change on two parts, write one UCS with a joined target: `For Each DOR|DWR Part` (the `|` joins names). [help]
- If the user asks for a rule that depends on a user choice (a yes/no flag), create a `U_` attribute (by script or by menu), then read it in the condition. A `Public` variable is a constant shared between scripts, not something the user sets per cabinet.

## 11. Getting started on a request

1. Decide the level: which node must change?
2. Decide Modify, Add or Delete.
3. Choose the target string and check it exists (see "Look it up" below).
4. Choose M or JS (section 4).
5. Write the script with an absolute assignment and a guard for any preserved parameter.
6. Run the lint: `python tools/ucs.py lint file.ucs`.
7. Decide Pre-Build (section 9). Default no.

## 12. Common wrong ideas

| Wrong idea | Truth |
|---|---|
| "My UCS runs once when I save it." | It runs on every build, including the two builds at open. |
| "`+=` accumulates." | It does not, for most parameters (section 7). |
| "A UCS can edit the room." | No. Room, wall and job hooks do nothing. |
| "A JS `var` is a parameter." | No. Use `SetParameter`. |
| "Pre-Build is faster." | It is only correct for construction inputs. |
| "Reading a misspelled name fails." | It reads 0. |
| "The tree I see is the full tree." | CV also projects bands, hardware layers and machining that are not stored (see `02-object-tree.md`). |

> **Look it up**
>
> - `python tools/ucs.py part NAME` - does a part name exist, and what is it?
> - `python tools/ucs.py param NAME` - does a parameter exist, and which parts carry it?
> - `python tools/ucs.py tree NAME --all` - parents, children and parameters of a node in real jobs.
> - `python tools/ucs.py lint file.ucs` - check a script.

## 13. Not known

- Whether bare names in UCS:M reach Room and Job parameters, and whether JS `GetParameterValue` does. [open]
- What the trailing `1` in the program's cabinet call means (assumed Pre-Build). [open]
- The exact flag timing during a UCS reset. [open]
- `+=` on a parameter flagged System or Attribute. [open]
- What the Add, Modify and Delete wizard types add to the generated code. [open]
- The internal names of the wall-face nodes. [open]
- Whether numbered section names (`Interior3`, `Face4`) replace or sit beside the plain names. [open]
- Which For Each class matches each tree class in the program. [open]
- Some parameter families appear in real jobs but not in the help (for example `_MS1`, `_CS1`, `!SLAVEOP`, `!SAVEOP`): treat them as read-only hints and do not write them. [measured]
