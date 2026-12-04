# 02 - The object tree

The object tree is the shape of everything a UCS touches. This guide shows the whole tree, every kind of node, what sits under what, how to move around it in UCS:M and UCS:JS, and what is not in it. Read `01-mental-model.md` first.

Tags: `[help]` stated by the help; `[probed]` measured by running; `[analysis]` worked out by studying real job files and how the program rebuilds them, not stated in the help; `[measured]` counted in real job data (118 node types, 34 jobs, normalised); `[open]` not settled.

## 1. The whole tree on one page

```
Job
 +-- Room
      +-- Wall                          (a wall face sits here in the program)
           +-- Cab                      the Assembly (cabinet, counter, splash, floor assembly)
                |-- Face                container: the front of the cabinet
                |    |-- DOR_OPEN       opening: a door opening
                |    |    |-- DOR       door
                |    |    |    |-- S_DSLAB    the door slab (a board)
                |    |    |    |    |-- DBAND, DADOEX
                |    |    |    |-- HNG, PULL, _HGAVBORE, _HGCVBORE
                |    |    |-- S_HNGPLT  hinge plate
                |    |    |-- PANEL, BOARD
                |    |-- DWR_OPEN       opening: a drawer opening
                |    |    |-- DG        drawer guide
                |    |    |-- DBOX      drawer box
                |    |    |    |-- DO, DWR, BBT, BBK, BF
                |    |    |-- DWR       drawer front
                |    |         |-- S_DSLAB, HOLEMASTER, PULLD, S_FPRAIL
                |    |-- FO, TR, BR, LS, RS, MR, MS, S_FRSKRT
                |-- Interior            container: the inside
                |    |-- AS, FS, SH, PT, DS, CO    shelves, partitions, dividers
                |    |-- TRAY_OPEN      opening: a tray opening
                |         |-- ROG       roll-out guide
                |         |-- ROBOX     roll-out box
                |              |-- DO, ROF, ROBT, ROBK
                |-- Case                container: the box
                |    |-- LU, RU, LF, RF, DE   ends and the deck
                |    |-- TO, BO, UB, TS, FB, NA, ST, FILLER   top, bottom, stretchers
                |    |-- LEG, S_LEGL, S_LSE, S_RSE, S_CBS
                |-- WHITE, BLACK, ...   colour-layer nodes (material layers)
                |-- _BORECONN, _LBORECONN, _DADOCONN   connections
```

Every name in this diagram resolves in the part catalog (`python tools/ucs.py part NAME`). The diagram shows the usual shape; individual cabinets have more and fewer nodes. The shop's most common paths are [measured]:

| Path | Share of the cases seen |
|---|---|
| Job.Room.Wall.Cab | 100 % |
| Cab.Face.DOR_OPEN.DOR (and its PULL, HNG, _HGCVBORE) | 86 %; 14 % via Cab.Case.DOR_OPEN |
| Cab.Face.DWR_OPEN.DG | 89 %; 10 % via Cab.DWR_OPEN; 1 % under Interior |
| Cab.Interior.TRAY_OPEN.ROBOX.ROF | 91 % |

So never assume a single path. Search by name, not by position.

## 2. The kinds of node

CV's names for the nine kinds, with counts from the measured sample. [measured]

| Kind | Meaning | Examples | Count of types |
|---|---|---|---|
| structure | the four top levels | Cab, Wall, Room, Job | 4 |
| container | groups other nodes, itself has no geometry | Face, Interior, Case, DBOX, ROBOX, ST | 6 |
| opening | a hole in the cabinet filled with a door, drawer or tray | DOR_OPEN, DWR_OPEN, TRAY_OPEN, MR, MS | 8 |
| door | a door assembly or its panel | DOR, DWR, PANEL | 3 |
| board | a flat part with thickness | LU, RU, TO, BO, AS, S_DSLAB, DBAND | 50 |
| hardware | a bought item | HNG, PULL, PULLD, S_HNGPLT, DG, ROG, S_HDWCON | 11 |
| operation | machining on a board | HOLEMASTER, ROUTE, DADOEX, _HGAVBORE, _HGCVBORE, _CNRFVBORE | 13 |
| connection | a join between two parts | _BORECONN, _LBORECONN, _HRDWCONN, _DADOCONN, _IJCONN | 9 |
| color-layer | a material layer under the cabinet | WHITE, BLACK | 11 |

Three odd types do not fit: `S_OBJ`, `LEG`, `S_WINDOW`. [measured]

Notes on the kinds:

- `MR` (mid rail) and `MS` (mid stile) are classed "opening" because they carry the opening parameters ID, PARID, STYPE and TYPE, although in the help they are frame parts. [measured]
- `DOR` is an Assembly (a door), not a board. The board is its child `S_DSLAB`. The slab can be shorter than the door assembly by the finger-pull profile (a Z value). [analysis]
- Openings are never drawn; they only reserve the space. [analysis]
- Hardware bodies live in Materials. The hardware node is placement only (DX, DY, DZ are 0). [analysis]
- Colour-layer nodes sit directly under `Cab`. [measured]

## 3. What sits under what

Parent and child counts come from real jobs. A child listed here is a possibility, not a promise.

**Top levels** [measured]

| Parent | Children | Notes |
|---|---|---|
| Job | Room | 63 rooms in the sample |
| Room | Wall | 313 walls |
| Wall | Cab | 1039 cabinets seen |
| Cab | Face, Interior, Case, boards, connections, colour layers | 121 distinct parameters seen on Cab |

Cab classes seen: `CVCabinet` 1025, `CVCounter` 8, `CVSplash` 4, `CVFloorAsm` 2. Counters and splashes are cabinets in the tree but do not have the Face, Interior and Case structure.

**Containers**

| Container | Typical children |
|---|---|
| Case | S_LEGL, TO, LU, DE, RU, UB, BO, DOR_OPEN, S_RSE, TS, FB, LEG, S_LSE, RF, LF, FILLER, NA, S_CBS, ST |
| Face | DOR_OPEN, FO, DWR_OPEN, MR, S_SHHRDWE, MS, S_SHHRDW, TR, BR, LS, RS, S_FRSKRT |
| Interior | CO, AS, TRAY_OPEN, FS, S_ASG, PT, SH, DS, S_DIV |

(`S_SHHRDWE`, `S_SHHRDW`, `S_ASG` and `S_DIV` are shop-added or system helper node names seen in jobs; they resolve in the catalog.)

**Openings and doors**

| Parent | Typical children |
|---|---|
| DOR_OPEN | S_HNGPLT, DOR, PANEL, BOARD |
| DOR | HNG, S_DSLAB, _HGAVBORE, _HGCVBORE, PULL, DBR, DGP, DLS, DRS, DTR, S_FPRAIL |
| DWR_OPEN | DG, DBOX, DWR |
| DBOX | DO, DWR, BBT, BBK, BF |
| DWR | S_DSLAB, HOLEMASTER, PULLD, S_FPRAIL |
| TRAY_OPEN | ROG, ROBOX |
| ROBOX | DO, ROF, ROBT, ROBK |
| S_DSLAB | DBAND, DADOEX |

**Boards**: a board carries connections (`_BORECONN`, `_HRDWCONN`, `_LBORECONN`, `_DADOCONN`, `_IJCONN`) and operations (`HOLEMASTER`, `ROUTE`, `ARC`, `LINE`, `DADOEX`, `_CNRFVBORE`, and others). Hardware of type `S_HDWCON` hangs under boards. [measured]

Parameters that mark the kind [measured]:

| Parameter | Found on | Meaning |
|---|---|---|
| PID | parts | the part id used to match a part across rebuilds |
| ID, PARID, STYPE, TYPE | openings (and MR, MS) | opening identity |
| BOXD, BOXH, BOXW | DWR_OPEN | drawer-box size |
| HNG | DOR_OPEN and DBOX | hinge selection |

## 4. How often does each node occur

A node occurs once per place it belongs. The rule for each family:

| Family | Count under one cabinet |
|---|---|
| Case, Face, Interior | at most one each; but see numbered variants in section 7 |
| Ends (LU, RU, LF, RF) | one per side |
| TO, BO, UB, TS, FB, NA | zero or one each, depending on the construction |
| AS, FS, SH, PT | zero to many (as many as the shelf count) |
| DOR_OPEN, DWR_OPEN, TRAY_OPEN | zero to many; each one holds its own door, drawer or tray |
| DOR | one or two per door opening (a pair of doors) |
| HNG | per hinge; several per door |
| DWR | the front under the DWR_OPEN, or the box front inside a DBOX |
| Connections | many; a board gets one per join |
| Operations | many; a board gets one per bore or route |
| Colour layers | one per material used |

A UCS written for a single node is applied once per node that matches. A cabinet with three adjustable shelves runs `For Each AS Part` three times.

Counts by sample: `Face` was a child of 684 cabinets, `Interior` of 684, and `Case` of 662 of the 1039. So 377 cabinets had no Case child. [measured] The probable explanation is that those are counters, splashes and floor assemblies, and that the Case may sit elsewhere; not confirmed. [open]

## 5. Navigation syntax

### 5.1 UCS:M

All of these are [help] unless marked.

| Token | Means | Example |
|---|---|---|
| `this` | the current object (implicit, usually omitted) | `this.DX` |
| `Cab` (or `CAB`) | the cabinet | `Cab.DX` |
| `:` | parent of the current object | `:DY` |
| `::` | grandparent | `::DZ` |
| `.` | child or named step down | `Cab.Interior.AS.DX` |
| `@n` | the nth child of that name (numbered siblings) | `AS@2` |
| `{}` | substitute a value into text | `NAME = w{DX}` |

A one-colon `:` before a name means "read this name on the parent". The parent of a part is the container or opening that holds it. For a part directly under `Interior`, `:DY` is Interior's DY. For a door slab `S_DSLAB` the parent is the door `DOR`, so `:DY` is the door's height. [help, measured]

How many `:` reach each level depends on the tree you are in. The help's Pre-Build example `::DZ` (comment: peninsula wall), written on a `Cab` target, implies that `:` is the wall face, `::` is the wall and `:::` is the room. [help, inferred] The internal names of the wall-face nodes are [open].

Case sensitivity: UCS:M is not case-sensitive, so `cab`, `Cab` and `CAB` are the same. [help]

Rules for sibling counting: `Cab.Interior.AS@2` is the second adjustable shelf inside the first Interior. Counting stops at the last one; reading past the end gives 0 for numbers. That makes a loop that counts children possible (section 6).

### 5.2 UCS:JS

All of these are [help] from the JavaScript API reference, with the behaviour [probed] where marked.

| Call | Returns |
|---|---|
| `_this` | the current object |
| `_cab` | the cabinet |
| `GetParent()` | the parent object (a cabinet's parent chain is Wall, Room, Job) |
| `GetChildren([filter])` | the direct children, as a .NET List with `.Count` and `[i]` [probed] |
| `GetDescendants([filter])` | all descendants |
| `GetFirstChild()`, `GetNextSibling()` | iterate siblings |
| `FindAssembly(path)` | an object by a CV relative path such as `':AS@3'`; the path rules are [open]; the call returned null for `'Case'` [probed] |
| `GetParameterValue(name[, local])` | the value; searches up the tree by default; null if missing [probed] |
| `HasParameter`, `RemoveParameter`, `ModifyParameter` | parameter management |
| `SetParameter(name, value[, type])` | create or set a parameter |
| `SetParameter(name, equation[, condition][, type])` | set an equation |
| `Evaluate(eq)`, `EvaluateCondition`, `FormatText('WIDTH{DX}')` | evaluate text |
| `CreateChild(OBJ_*, name[, desc])` | add a child object |

The filter in `GetChildren` and `GetDescendants` uses `?` and `*`, with several filters joined by `|`, for example `'face|?c*'`. [help, probed]

Constants for `SetParameter` types: `VAL_BOOL` is 5 and `VAL_INTEGER` is 4. [probed]

`GetChildren()` on a cabinet returns its direct children: `Case`, `Interior` and `Face`, plus whatever else sits directly under it. [help] The linter prefers `.Item(i)` over `[i]` on these lists, because only `.Count` / `.Item(i)` is documented (`05-ucs-js-api.md` section 5).

`CreateChild` types: `OBJ_ASSEMBLY, OBJ_OPENING, OBJ_PART, OBJ_DOOR, OBJ_DRWFRONT, OBJ_MOLDING, OBJ_NGACSRY, OBJ_HARDWARE, OBJ_PULL, OBJ_GUIDE, OBJ_HINGE, OBJ_HINGEPLATE, OBJ_OPERATION, OBJ_HOLE, OBJ_HOLEMASTER, OBJ_DEPDADO, OBJ_DEPDADOMASTER, OBJ_DADO, OBJ_DADOMASTER, OBJ_LINEBORE, OBJ_LBOREMASTER, OBJ_BLINDDADO, OBJ_DOVETAIL, OBJ_IJOINT, OBJ_CONNECTION, OBJ_ROUTE, OBJ_ACAMDWG, OBJ_LINE, OBJ_ARC`. [help]

Lengths in JS are inches. `Imperial(mm)` divides by 25.4. [probed]

## 6. Worked examples: M and JS side by side

Every script below lints with 0 errors. Names such as `U_SHELFCOUNT` are examples, not system names.

### 6.1 Walk to the parent

Goal: mark door slabs of tall doors. In M the slab reads its parent's DY with `:DY`.

```
;Marks door slabs of tall doors (U_ names are examples)
For Each S_DSLAB Part
If :DY > 900mm Then
U_TALLDOOR<bool> = True
End If
```

In JS, apply the script to `S_DSLAB` through Apply Conditions, then use `GetParent()`.

```
//UCS:JS - marks door slabs of tall doors
var doorHeight = _this.GetParent().GetParameterValue('DY');
if (doorHeight > Imperial(900)) { _this.SetParameter('U_TALLDOOR', 1, VAL_BOOL); }
```

Note that JS needs `Imperial(900)` (900 mm in inches); a bare 900 would mean 900 inches.

### 6.2 Count children

M has no children counter. Loop on `@n` until the next one is missing.

```
;Counts the adjustable shelves of the first Interior section into a cabinet parameter
For Each Cab Assembly
_N<int> = 1
While Cab.Interior.AS@{_N}.DX > 0 Do
_N<int> += 1
End While
U_SHELFCOUNT<int> := _N - 1
```

The loop variable `_N` is a parameter on the cabinet. Because `_N` is recreated each run, `+=` inside the loop works within one run. `U_SHELFCOUNT` is set with `:=` and an absolute value, so it is repeatable. The `@{_N}` form puts the value of `_N` into the path. [help, tool lint]

JS has a direct call:

```
//UCS:JS - counts the adjustable shelves under the cabinet
var shelves = _cab.GetDescendants('AS');
_cab.SetParameter('U_SHELFCOUNT', shelves.Count, VAL_INTEGER);
```

This counts every `AS` under the cabinet, not only the first Interior; the M version above counts only the first Interior. The two are not equivalent when a cabinet has several sections.

### 6.3 Change all siblings of a kind

M:

```
;Raises every adjustable shelf by 10 mm; safe on every build because AS is regenerated
For Each AS Part
Y += 10mm
```

`Y += 10mm` is safe here because `AS` is regenerated on every build, so Y starts from the construction value. If the part were not regenerated, the offset would stack. See `01-mental-model.md`, section 7.

JS equivalent with the same effect: attach it to `AS`, then add the shift.

```
//UCS:JS - raises each adjustable shelf by 10 mm
_this.SetParameter('Y', _this.GetParameterValue('Y', true) + Imperial(10));
```

The `true` argument asks for the local value only, so a Y inherited from above is not used. [help]

### 6.4 From a part up to its cabinet

M writes through a path:

```
;Marks the cabinet when a tall door slab is found
For Each S_DSLAB Part
If :DY > 900mm Then
Cab.U_HASTALLDOOR<bool> = True
End If
```

JS:

```
//UCS:JS - marks the cabinet when a tall door slab is found
var dh = _this.GetParent().GetParameterValue('DY');
if (dh > Imperial(900)) { _cab.SetParameter('U_HASTALLDOOR', 1, VAL_BOOL); }
```

Because `U_HASTALLDOOR` is a UCS-created Attribute, it carries the preserve flag and persists between builds. If the door later gets shorter, the old flag stays true. For a flag that must follow the current state, set it for both outcomes. [analysis, inference]

### 6.5 Iterate children in JS

```
//UCS:JS - lists the direct children of the cabinet
var kids = _cab.GetChildren();
var names = '';
for (var i = 0; i < kids.Count; i++) {
  names = names + kids.Item(i).GetParameterValue('NAME') + ' ';
}
_cab.SetParameter('U_SECTIONS', names);
```

This writes a text parameter. With `GetChildren('Case|Face')` it would restrict to those two. `NAME` resolves as a system parameter. If a node has no `NAME`, the value is null and the string shows "null". [probed, inference]

## 7. Numbered section variants

Real cabinets show `Face1`, `Face3` to `Face7`, `Interior1`, `Interior3` to `Interior7`, and no numbered `Case`. Plain names `Face`, `Interior` and `Case` also occur. [measured]

What the numbers mean [analysis, one example]: for a shaped cabinet profile (for example a corner unit), each side of the profile gets its own section, so `Interior4` and `Face4` belong to side 4. A corner cabinet shows `Interior3` and `Interior4`.

How to cope:

- Use a wildcard filter: in UCS:M a `For Each` class name with `*` (`Interior*`) and in JS `GetChildren('Interior*')`. Wildcards are stated for the JS filter [help]; the M wildcard on container names is [open].
- Do not hard-code `Interior1`. Match by the part name below it (`AS`, `FS`, `SH`) and let the walk find it.
- Treat `Cab.Interior.AS@2` as "the second AS under the first Interior". When a cabinet has several interiors, count each separately.

Whether the plain `Interior` is the same node as `Interior1`, and how the plain and numbered names relate, is [open].

## 8. Scope rules

| Question | Answer |
|---|---|
| Which nodes does `For Each Part` visit? | every descendant of the cabinet whose name matches, in Object Tree order |
| Does `For Each AS Part` also visit parts inside a nested cabinet? | nested cabinet roots are possible in an item; whether the loop enters them is [open] |
| What does a bare name read? | the current object first, then up (section 6 of guide 01) |
| What does a bare assignment write? | the current object only |
| What are `:`, `::` and `:::` counted from? | the current object |
| Does an unknown node name in a path raise an error? | no; a number reads 0 (a null in JS) |

Scope in a loop: the target object of the loop is the "current object". Inside the loop, `Cab` always names the owning cabinet. In JS, `_this` is the target, `_cab` is the cabinet.

`UCSMOD = 1` on a cabinet lets a script see parts added by hand. Parts a UCS itself added do not appear. [help]

## 9. For Each classes versus tree names

`For Each` takes a class word and a name filter: `For Each AS|FS Part`. The shop's scripts use these class words (130 scripts counted). [measured]

| Class word | Used for | Name filters seen |
|---|---|---|
| Part | boards | DOR, DOR\|DWR, ROF, DWR, S_DSLAB, S_LSE, BBT, TO\|BO |
| Assembly | the cabinet | CAB (30 scripts) |
| Operation | machining | `_HGAVBORE`, `_DGFRVBORE\|LBOREMASTER\|HOLEMASTER`, `*` |
| Opening | door, drawer and tray openings | TRAY_OPEN, DOR_OPEN, DWR_OPEN, and joined forms |
| Hinge | hinges and hinge plates | HNG, S_HNGPLT, S_HNGPLT\|HNG |
| Door | doors | DOR |
| Pull | pulls | PULL |
| Linebore | line-bore operations | LFVBORE\|LRVBORE, `_DGVBORE1` to `_DGVBORE5` |

The help samples also use `For Each DWR_OPEN|DOR_OPEN Part`, `For Each *HBORE Linebore`, `For Each LFVBORE Operation`, `For Each HPBORE Linebore` and `For Each AS|FS Part`.

Notes:

- `LFVBORE`, `LEFHBORE`, `HPBORE`, `HCBORE` and `CABHOLE` are documented operation or linebore names; they do not resolve under `part`. Use them as help operation names, not as parts.
- A tree name can match more than one class word. `DOR` appears as `Part DOR` and `Door DOR` in different scripts. Which one is correct for which purpose is [open].
- The mapping from the object classes named in job files (`CVHoleOp`, `CVConnector`, `CVLegLeveler`, and so on) to For Each class words is mostly [open].

When unsure, do `python tools/ucs.py tree NAME --all`, which prints the node kind, the program classes, the parents and the children.

## 10. What is NOT in a stored tree

A job file does not hold everything you see in CV's own Object Tree. [analysis]

1. **Operations come by three routes.** About 658 are stored op records; about 2,879 come from stored connection records; about 38,872 are produced from the Materials (machining baked into a material) when the file is loaded. 1355 of 1415 sampled items had no stored operation at all.
2. **Projected operations** are marked `!SLAVEOP` (values 0, 2, 3, 4) and are rewritten on every joint build. A part's own operation is marked `_FACEWP`. The two marks never occur together.
3. **Projected lines in CV's tree**: one band per banded edge, hardware material layers, projected machining. They are listed in CV's tree but are rebuilt, not stored.
4. **Hardware bodies** live in Materials. The stored node is placement only.
5. **Openings** are never drawn.
6. **Counters** are regenerated on every build unless `_NOGEN` is non-zero.
7. **Band packets** are rebuilt from the BAND parameter and the material.
8. A **CVShapePacket** sits in the band slot in 2026.1 files. [measured]
9. **Nested cabinet roots** are possible: an Assembly inside an item.
10. The stored tree is flat, depth-first, with a child count in the container trailer.

Consequences for a script:

- A UCS that adds an operation may find that CV regenerates operations when joints rebuild, deleting yours unless it is marked to keep. Add with care, test by building twice.
- Do not rely on a count of operations in a file as a count of holes drilled.
- The tree you read in CV's sidebar is richer than the tree a stored job holds.

## 11. Parameters worth knowing on the tree nodes

All resolve with `python tools/ucs.py param NAME`. The cabinet carries 121 distinct parameters in the sample. Here are the ones a script author meets most. [measured]

| Parameter | Where | Role |
|---|---|---|
| X, Y, Z | every node | position relative to the parent |
| DX, DY, DZ | every node | size |
| AX, AY, AZ | every node | rotation |
| PID | parts | part id |
| QTY | parts | quantity (0 hides, but is rebuilt) |
| BAND | boards | band selection |
| CABNO | cabinet | cabinet number, renumbered unless the user set it |
| CVER | cabinet | version stamp |
| LEND, REND | cabinet | left and right end condition |
| ETL, ETR, ESHAPL, ESHAPR | cabinet | end type and end shape (Pre-Build inputs) |
| BKTYPE | cabinet | back type (Pre-Build input) |
| TOEH | cabinet | toe height |
| DELALL, DELCA | cabinet | delete marks |
| DELTP, DELBO, DELLE, DELRE, DELBK, DELBN, DELNA, DELMN, DELDD | Case | delete-by-presence marks |
| UCSMOD | cabinet | let UCS see hand-added parts |
| _NOCNC | cabinet or part | keep the part out of CNC |
| _MATCH | cabinet | match flag set by scripts or catalog |

Deletion marks are listed in the program: the Case ones work by presence, the root ones by value; the Face ones (`DELFA`, `DELDD`, `DELTR`, `DELMR`) and Interior ones (`DELGT`, `DELPAR`, `DELSH`) work by value. [analysis]

Measured prevalence on `Cab`: `DELALL` on 366 cabinets (237 created by a UCS), `TOEH` on 333 (40 by a UCS). [measured]

Parameters that appear in jobs but not in the help (for example the `_MS1011` and `_CS1` families) are read-only hints; do not write them. They do not resolve in the CLI.

## 12. Orientation and placement (what X Y Z mean on a node)

Position and size are relative to the parent. [help]

- X, Y, Z: offset of the node's reference point from the parent's reference point.
- DX is width. DY is height for a cabinet and length for a part. DZ is depth for a cabinet and thickness for a part.
- Rotation order is X, then Y, then Z. The axes do not move with the part. Positive is counter-clockwise looking toward the origin. Sizes do not change under rotation.
- A cabinet's reference point is left-bottom-back. [help]
- A board's reference point in the normal orientation is left-bottom-back, always on the back of the material. [help]

Orientation types: front; left (LF, LU: reference point right-bottom-back); right (RF, RU: left-bottom-front); top (shelves, stretchers: same as normal); bottom (deck, bottom: left-top-front). [help]

The local transform is T(X,Y,Z) then rotate Z, then Y, then X. Y is up and Z points out of the wall into the room. [analysis, verified]

`07-equations.md` shows how to write formulas for these.

## 13. Checklist before you write a tree script

1. Run `python tools/ucs.py tree NAME --all` for the node. Read Parents and Children.
2. Decide the target: the node itself, or the cabinet.
3. If the node can sit under more than one parent (door slabs, drawers), do not assume `:` leads to the same kind of node.
4. Use `Imperial()` or a unit suffix for lengths.
5. Make the script repeatable (guide 01, section 7).
6. Lint it.

> **Look it up**
>
> - `python tools/ucs.py part NAME` - what a node is and its help name.
> - `python tools/ucs.py tree NAME --all` - kind, program classes, parents, children, parameters.
> - `python tools/ucs.py param NAME` - a parameter's meaning.
> - `python tools/ucs.py lint FILE` - check a script.
> - Help: `Room_Level\Side_Bar\RL_Object_Tree`, `Tips_Tricks_FAQs\UCS\JavaScript_UCS`, `Parametric_Editing\Internal_Part_Names`.

## 14. Not known

- Internal names of the wall-face nodes, and what `FindAssembly` paths can express. [open]
- Whether plain `Face` and `Interior` equal the numbered `Face1` and `Interior1`. [open]
- Whether a M `For Each` accepts a wildcard on container names. [open]
- Whether `For Each` enters a nested cabinet root. [open]
- Which For Each class word matches each program class. [open]
- Why 377 of the 1039 sampled cabinets have no `Case` child (counters, splashes and floor assemblies are the likely group). [open]
- Which operation nodes are safe to add by script, given that connection rebuilds rewrite slave operations. [open]
- The help says "only 9 basic parameters are stored for each Part"; measured data shows more (a door slab carries 23). Treat the help as out of date. [measured]
- `Internal_Part_Names` lists the part `BNBIN`; real jobs and the shop use `BNDIN`, and the part catalog resolves `BNDEX`. Avoid both and use `BNDEX`. [measured]
