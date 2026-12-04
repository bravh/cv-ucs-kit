# UCS:M - the classic Cabinet Vision macro language

UCS:M ("Standard UCS Macro") is Cabinet Vision's own scripting language for User Created Standards. [help]
It is **not BASIC, not VBA, not JavaScript, not Python.** The help itself says it is only "similar to Microsoft Visual Basic" in feel. [help]
Every guess based on BASIC knowledge is a bug until proven otherwise below. The other UCS language (UCS:JS) is documented in `05-ucs-js-api.md`; the two never mix in one script. [help]

**Source tags** (every claim carries one):
`[help]` stated in the official CV 2026 help; `[shop]` seen in working scripts of one shop but not documented in the help (count given as files/occurrences among the **130 non-empty classic scripts**; 23 more classic files are `;`-only dividers); `[open]` not established.

**Evidence base.** Help pages: `Functions_and_Operators`, `Public_Variables`, `UCS_Evaluation_Order`, `A_Breakdown_on_UCSs`, the two `Samples`, `System_Parameters`, the User Created Standards ribbon pages, `SL_Parameters`, two FAQ pages. Working scripts: 179 `.ucs` files of one shop (153 classic, 26 UCS:JS), surveyed with counts. [help][shop]

---

## 0. Ten facts that prevent most errors

1. A script is one loop: `For Each <names> <Class>`; the body runs once for every matching object. [help]
2. Comments start with `;`. A `'` starts a **string**, never a comment. [help][shop]
3. A bare name (`DX`, `Price`, `U_Opt`) is a **parameter of the current object**, not a local variable; assigning to it writes it into the Object Tree. [help]
4. `If ... Then` / `End If` are the only conditional forms; `Then` ends the line (804 of 804 `If` lines). [help][shop]
5. Loops exist only as `While <cond> Do` ... `End While`. No For-Next, no arrays, no functions you can write. [help][shop]
6. `=` stores an **equation** (re-evaluated later); `:=` computes **now** and stores the value. [help]
7. `:` means "parent", `.` means "child", `@n` means "n-th sibling of that name". [help]
8. Typed parameters are declared with a tag after the name: `Width<meas> = 50mm`. [help]
9. New objects are made with `Dim X As New <Class>` and filled with `X.Prop = value`. [help]
10. Keywords and names are case-insensitive; the first line of the script should be a `;` comment. [help][shop]

---

## 1. What UCS:M is and is not

### 1.1 Wrong vs right

| Wrong (assumed from BASIC / VBA / JS / Python) | Right (UCS:M) | Source |
|---|---|---|
| `' remark` or `REM remark` or `# remark` or `// remark` | `; remark` (anything after `;` is ignored; also valid after code on the same line) | [help] |
| `ENDIF`, `End If` spelled `EndIf`, `ElseIf`, `Else If`, `Elif` | `If c Then` ... `Else` ... `End If`; chain with nested `If` inside `Else`. `EndIf`, `ElseIf`, `Else If` occur 0 times in 130 scripts | [help] [shop] |
| `Wend`, `Loop`, `EndWhile`, `For i = 1 To n ... Next` | `While c Do` ... `End While` (two words; 24 of 24 closers) | [help] [shop] |
| `IIf(c, a, b)`, `x = c ? a : b`, one-line `If c Then x = 1` | No inline-if. Use a multi-line `If`. 0 single-line `If ... Then stmt` in 804 `If` lines | [shop] |
| `name$`, `count%`, `Dim x As Integer`, `Dim x = 0` | No sigils, no typed `Dim`. `Dim` creates **objects only**: `Dim X As New Part`. Numbers/text are made by assignment with a tag: `count<int> = 0` | [help] |
| `Price = 5` meaning "a local variable called Price" | It writes a **parameter** `Price` on the current object (created if missing, replaced if present) | [help] |
| `"text"` | `'text'`. Double quotes occur 0 times in 130 scripts | [help] [shop] |
| `"a" & b` or `"a" + b` string concatenation | Substitution inside braces: `'a{b}'`, or `Name = w{DX}h{DY}d{DZ}`. 0 string `+` in 130 scripts | [help] [shop] |
| `x <> y` | `x != y` (`<>` occurs 0 times) | [help] [shop] |
| `Not x` | `!x` is the documented unary NOT; the word `Not` is not documented; neither occurs in the shop scripts | [help] [shop] |
| `x And y`, `x Or y`, `&&`, `\|\|` | `&` and `\|` are the documented operators; `and` / `or` words are used in help examples and in 8 / 5 shop scripts; `&&`, `\|\|` are not documented | [help] [shop] |
| `x Mod y` | `x % y` | [help] |
| `Sub`, `Function`, `Call`, `Return`, `Exit Sub`, `Exit For` | None exist. Bare `Exit` exists, only shown inside `While` in the help | [help] [shop] |
| `Dim arr(10)`, `arr(i)`, `arr[i]` | No arrays. Simulate with indexed names: `_V{i}` | [shop] |
| `Left(s,3)`, `Len(s)`, `Mid`, `Str`, `Val`, `Format`, `MsgBox`, `Print` | None documented; none seen | [help]-silent [shop]-unseen |
| `def`, `function`, `var x`, `{ }` blocks, `;`-terminated statements, `_this.GetParameterValue(...)` | That is UCS:JS (a different script type). In UCS:M a trailing `;` starts a comment | [help] |
| `Me.DX`, `Self.DX`, `parent.DX` | `this.DX` (the current object), `:DX` (parent), `::DX` (grandparent), `Cab.DX` (the cabinet) | [help] [shop] |
| `1/2"` or `0.5"` for inches | `0.5in` or `12in`; metric `300mm` | [help] |
| `ASM_CLASS_BASE` unknown, so use `1` | Both work: `Cab.Class == ASM_CLASS_BASE` (help); `Cab.CLASS = 1` (shop, 8 scripts; `1` = Base) | [help] [shop] |
| Declaring variables before use | Not needed; just assign. Guard with `If X == null Then` to create once | [help] |

### 1.2 What it is

- A macro language with objects addressed by **tree paths** (`Cab.Face.DOR_OPEN.DOR.PULL`), parameters stored on tree nodes, and statements limited to a small fixed set. [help]
- Statement inventory: in the 130 working scripts every non-blank, non-comment line is exactly one of: `For Each`, `If`, `Else`, `End If`, `While`, `End While`, `Dim ... As New`, `Delete`, `Public`, or an assignment. [shop]
- It runs on every build of the assembly, so scripts must be repeatable (guard creation with `== null`). [help][shop]

---

## 2. Anatomy of a script

```
;Description shown in the UCS list (first remark line)
For Each FS|AS Part
If Cab.Class == ASM_CLASS_BASE Then
If DY > 20 Then
Dim BOARD as New Part
BOARD.Visible = True
BOARD.DX = 3
BOARD.DY = :DY + 0
End If
End If
```

(Shape taken from the help's UCS Sample #1; trimmed.) [help]

| Element | Rule | Source |
|---|---|---|
| First line | Must be a comment; the UCS list shows "the first remark line" as Description. 22 of 130 shop scripts start directly with `For Each`, so the interpreter does not enforce it, but write the comment | [help] [shop] |
| Header | `For Each <Object(s)> <ObjectType>`; one per script. 130 of 130 shop scripts contain exactly one; no script has two. Several headers in one script: [help]-silent, [shop]-unseen, treat as impossible | [help] [shop] |
| Header spacing | Spaces around `\|` are fine (`For Each DOR \| DWR Part`); leading space before `For` is fine; trailing comment is fine | [shop] |
| Body | Everything after the header, until end of script. No closing statement (`Next`, `End For`) exists | [help] [shop] |
| Statements | One per line. No line-continuation seen; blank lines, tabs and indentation are ignored | [shop] |
| Case | Not significant. Seen: `If`/`if`, `End If`/`end if`/`End if`, `Dim`/`dim`, `New`/`new`, `As`/`as`/`AS`, `Part`/`part`/`PART`, `Cab.`/`CAB.`/`cab.`, `null`/`NULL`, `True`/`true`, `FALSE`; names such as `MaterialID`/`materialID` | [shop] |
| Comments | `;` to end of line. Never `'`. `;` inside a string: [open] (0 seen in 130 scripts) | [help] [open] |
| Strings | `'text'` single quotes only; empty string `''` works (1 use); a string may span lines (help sample for `<lst>`); non-ASCII text such as Hebrew works inside strings (91 of 130 scripts contain Hebrew); escape characters: [open] | [help] [shop] [open] |
| Numbers | `5`, `0.25`, `.125`, `-1.5`, `7.5mm`; a space before the unit is accepted (`2 mm`) | [help] [shop] |
| Units | `Xmm` metric, `Xin` imperial literal; `Imp(X)` = X / 25.4. In shop scripts `mm` appears in 81 of 130 scripts (485 times); `in` 0 times; `Imp()` in 2 scripts (4 times) | [help] [shop] |
| Bare numbers | Help samples use bare inch values (`1.75`, `24`). How a bare number is read when the system is metric: [open] | [help] [open] |
| Booleans | `True` / `False` (any case) and `1` / `0`. `Visible = 1` 64 times, `Visible = True` 38 times, `Visible<bool> = True` 17 times | [shop] |
| Null | `null` literal; `X == null` tests that a parameter does not exist | [help] |
| Line endings | The exported shop files carry `CR CR LF` in 125 of 130 scripts; a reader/linter must accept `CR`, `LF`, `CRLF` and `CR CR LF` | [shop] |

Evaluation order in a build (what the script runs against):
1. Assembly generated by its Construction Method, connections created; 2. UCSs run for the assembly, its parts and connections; 3. parts generated; 4. parts relocated; 5. connectors create operations; 6. UCSs run again for connection-generated objects, which are then built and relocated. [help]
UCSs run in list order (UCS #1 for the current assembly, then #2 ...). Each UCS walks the assembly in Object Tree order; children of a higher branch have higher priority than the parent of a lower branch. [help]

---

## 3. For Each

```
For Each <name>[|<name>...] <Class>
```

- The first part names objects by **internal name**; the second part gives the object **class**. [help]
- Several names are separated by `|`. Wildcards `*` (any run of characters) and `?` (one character) work in names: `*HBORE`, `B??D`. [help]
- `*` alone is accepted (`For Each * Operation`, 1 shop script). [shop]
- `@n` selects the n-th object of the same name (`LU@2`): shop header `For Each ... LU | RU | LU@2 | RU@2 part`. Index starts at 1. [shop]
- Inside the body, a name written **without** `.` or `:` refers to the For Each object; `this` is an exact substitute for it. [help]
- If the For Each lists several names, the body runs once per matching object, and each run sees one object as "this". [help]

### 3.1 Valid classes (object types) in a For Each

The help gives two lists; the union is below. [help]

`ACAMDwg`, `Arc`, `Assembly`, `BlindDado`, `Connection`, `Dado`, `DadoEx`, `DadoExMaster`, `DadoMaster`, `Door`, `DoveTail`, `DrwFront`, `Guide`, `Hardware`, `Hinge`, `HingePlate`, `Hole`, `HoleMaster`, `IJoint`, `LBoreMaster`, `Line`, `Linebore`, `MDado`, `MDadoEx`, `MHole`, `MLineBore`, `Molding`, `NGAcsry`, `Opening`, `Operation`, `Part`, `Pull`, `Route`.

- `Functions_and_Operators` lists 28 (no `BlindDado`, `DadoExMaster`, `DadoMaster`, `HoleMaster`, `LBoreMaster`); `A_Breakdown_on_UCSs` lists 29 (no `MDado`, `MDadoEx`, `MHole`, `MLineBore`). Which spelling the interpreter prefers for the master/blind classes: [open]. [help]
- Classes in shop headers (130 scripts): `Part` 84, `Assembly` 27, `Opening` 6, `Door` 4, `Operation` 3, `Hinge` 3, `Linebore` 2, `Pull` 1. [shop]
- `Operation` is the generic class for any CNC operation; the specific names filter it: `For Each LFVBORE Operation`. [help]
- `For Each DOR Part` (many scripts) and `For Each DOR Door` (4 scripts) are both seen; whether they differ: [open]. [shop]

### 3.2 Most used targets (names) in working scripts

| Name | Meaning (see `03-parts-catalog.md`, `python tools/ucs.py part/tree`) | Headers containing it | Source |
|---|---|---|---|
| `CAB` / `Cab` (class `Assembly`) | the cabinet | 26 | [shop] |
| `DOR` | door | 29 | [shop] |
| `DWR` | drawer front | 20 | [shop] |
| `TO` `BO` `FS` `AS` `SH` `PT` | top, bottom, fixed shelf, adjustable shelf, shelf, partition | 12, 6, 9, 2, 5, 6 | [help][shop] |
| `S_DSLAB` | door slab | 9 | [shop] |
| `LU` `RU` `UB` `DE` | unfinished left / right end, unfinished back, deck | 6 each | [shop] |
| `ROF` `ROBT` `BBT` | roll-out / inner-drawer parts | 8, 5, 5 | [shop] |
| `HNG` `S_HNGPLT` | hinge, hinge plate | 5 each | [shop] |
| `DOR_OPEN` `DWR_OPEN` `TRAY_OPEN` (class `Opening`) | door / drawer / tray openings | 4, 2, 3 | [shop] |
| `LFVBORE`, `*HBORE` (class `Linebore` / `Operation`) | line-bore operations | 1 each | [help] [shop] |

### 3.3 Class and type constants (for conditions)

- Assembly class: `ASM_CLASS_BASE`, `_UPPER`, `_TALL`, `_VANITY`, `_APPL`, `_ACSRY`, `_DECORATIVE`, `_TOP`, `_MOLDING`, `_DOOR`, `_NG_ACSRY`, `_SPLASH`, `_USER_LIGHT`, `_FIXTURE`, `_BATH`, `_CLOSET`, `_CLOSETBASE`, `_CLOSETUPPER`, `_WALL`, `_WALLFAC`, `_FLOOR`, `_CEILING`. [help]
- Each class has `ASM_TYPE_*` members (`ASM_TYPE_STANDARD`, `_CORNER45`, `_CORNER90`, `_BLINDL`, `_BLINDR`, `_FILLER`, `_PART`, `_SINK`, ...); full list in `Functions_and_Operators.htm`, searchable with `python tools/ucs.py api ASM_TYPE`. [help]
- Numeric equivalents (`Cab.CLASS`): 1 Base, 2 Upper, 3 Tall, 4 Vanity, 5 Appliance, 6 Accessory, 7 Decorative, 8 Top, 9 Molding, 14 Door, 16 Splash, 21 Closet ... [help]
- End types: `ASM_END_FINISHED`(1), `_UNFINISHED`(2), `_EXTENDED`(3), `_RETURN`(4), `_APPL_FE`(5), `_APPL_DOOR`(6), `_PANELIZED`(7); also 8 Clipped, 9 Radius, 10 Angled. Read as `Cab.LEnd` / `Cab.REnd` or `LEND` / `REND`. [help]

---

## 4. Reading and writing parameters

### 4.1 Paths

| Form | Meaning | Source |
|---|---|---|
| `DX` | parameter of the For Each object (`this`) | [help] |
| `this.DX`, `Cab.DX` | the same / the cabinet | [help] [shop] |
| `:DX` | parent of the current object | [help] |
| `::DX` | grandparent (13 scripts); `:::NAME` (3 levels, 1 script) | [help] [shop] |
| `.` | step **down** to a child: `Cab.Face.DOR_OPEN.DOR.PULL`, `CAB.CASE.LU.DZ` | [help] [shop] |
| `@n` | n-th sibling of that name: `CAB.INTERIOR.PT@1.X`, `HNG@2.Y`, `face.mr@2._m:dz` | [help] [shop] |
| `Face.`, `Case.`, `Interior.` | well-known containers of an assembly (9 scripts use `Face.`) | [help] [shop] |
| `{name}` | substitutes the **value** of variable `name` into the path: `CAB.INTERIOR.{_NAME}@{_COUNT}.DX`, `HNG@{n}.Y`, `Cab.Interior{_I}.BO@{_J}.Y` | [help] [shop] |
| `_M:MatID`, `_M:DZ`, `_M:SchedID` | material information of a part: material ID, thickness, material-schedule ID. Valid: `_m:matid`, `tr._m:schedid`, `face.mr@2._m:dz`, `cab.face.mr@2._m:matid` | [help] [shop] |

- Help prose spells the schedule field `_M:SchID` while the help's own samples and the 29 shop scripts using `_M:` write `SchedID`; use `SchedID`. [help][shop]
- Writing happens **only** to the For Each object (bare name or `this.`) or to a `Dim` object (`X.Prop`). Assignments to `:DX`, `Cab.DX`, `::DX` or any other path: 0 seen in 130 scripts. [help]-silent [shop]-unseen
- Parameters not preceded by `.` or `:` refer to the For Each object. [help]
- `Cab.` and `this.` are interchangeable prefixes when the For Each object is the cabinet (`For Each Cab Assembly` with `this.CLASS`). [shop]

### 4.2 Lookup rule and missing parameters

- Equation lookup: if the parameter is not on the object, Cabinet Vision looks in its parent, then upward until the top of the tree, and stops at the first one found. [help]
- If it is found nowhere, the result is `0` in equations. [help]
- In a UCS, `If X == null Then` tests for non-existence; the corpus uses it in 72 of 130 scripts (259 uses), as `== null`, `= null` and `!= null`. [help] [shop]
- Whether `X == null` also finds a parameter inherited from a parent (so a parent's `X` makes the check false): [open].
- Writing a parameter that does not exist **creates** it; if it exists its value is replaced. [help]
- Reading a parameter that does not exist does not stop the script. Syntax errors in equations show `ERROR`/`Syntax Error`; what a script does on an unknown name: [open]. [help] [open]
- Common idiom, create once with a prompt (58 scripts use `<style>`):

```
If U_Opt == null Then
U_Opt<bool> = False
U_Opt<style> = 1
U_Opt<desc> = 'Add option?'
End If
```

### 4.3 Value-type tags (declaring typed parameters)

A tag follows the name directly, before `=`. Without a tag the type is **Measurement**. [help]

| Tag | Meaning | Shop use (files/occ.) | Example |
|---|---|---|---|
| `<meas>` | Measurement; converted between imperial and metric by the active unit. **Default type** | 45 / 179 | `Gap<meas> = 5mm` |
| `<int>` | Integer | 34 / 181 | `N<int> = 3` |
| `<bool>` | Boolean true/false (1/0) | 52 / 89 | `U_On<bool> = False` |
| `<text>` | Text | 10 / 25 | `Note<text> = 'abc'` |
| `<deg>` | Degrees | 17 / 81 | `Ang<deg> = 45` |
| `<dec>` | Decimal (exact numeric) | 1 / 8 | `W<dec> = 23.25` |
| `<crncy>` | Currency | 0 | `Cost<crncy> = 12.5` ([help] only) |
| `<style>` | Parameter style: `0` Value, `1` Attribute, `2` Note | 58 / 201 | `U_Opt<style> = 1` |
| `<desc>` | Prompt text shown to the user for an Attribute or Note | 58 / 169 | `U_Opt<desc> = 'Add option?'` |
| `<lst>` | Choice list written **inside a string** (see 4.4) | 11 / 20 | `Sz<int> = '<lst> A=1\|B=2'` |
| `<val>` | **Read** suffix: `Name<val>` yields the chosen value of a list parameter; also used on the right of `<style>` | 11 / 43 | `If Mode<val> == '2' Then` |
| `<type>` | not in help, not in the corpus (0 uses) | 0 | do not use |

- Style meanings: `0 = Value` (hard set by the UCS, shown in the Object Tree); `1 = Attribute` (user-prompted from the sidebar or Job/Room Parameters tabs; text of the prompt = `<desc>`); `2 = Note` (appears on the Notes pages and as CAD text look-up; the assigned text is the default, editable in the prompt). [help]
- `<currency>`, `<number>`, `<string>` and other tag names are not defined anywhere. [help]-silent [shop]-unseen
- Tags may also be written on the **right-hand side or inside expressions** to type a read: `test<dec> := PID<dec> - TRUNC(PID)<dec>`, `AZ<deg> + _Deg{_I}`; and on properties of new objects: `BOARD.AX<deg> = 0`, `LIN.Visible<bool> = True`. [help] [shop]
- Typed counters: `_N<int> = 1` ... `_N<int> += 1` (the tag may be repeated on every use). [shop]
- `<style>` can be driven by another parameter's value to hide or show attributes: `_Opt{_I}<style> = SH_HI<val>` where `SH_HI` is a list with Show=1 / Hide=2 (so hidden ones become Notes). 58 scripts use `<style>`; this driven form 2 scripts. [shop]

### 4.4 Choice lists (`<lst>`)

- A list is a **string** that begins with the designator `<lst>` and continues with choices separated by `|`; each choice is `prompt=value`. The **first** choice is the default; the displayed order of the others is not significant. [help]
- When a parameter has a list, the sidebar offers the list instead of an edit field (Attribute) or on the Notes tab (Note). [help]

```
If U_Fit == null Then
U_Fit<int> = '<lst> Standard=1|Tight=2|Loose=3'
U_Fit<style> = 1
U_Fit<desc> = 'Fit'
End If
```

- A list can be typed on `<int>` (7 uses) or `<text>` (13 uses) parameters; spaces around `=` and `|` are accepted (`'<lst> A = 1 | B = 2'`). [shop]
- The help sample breaks the string over two lines (`'<lst>Val 2=2` newline `|Val 1=1|Val 3=3'`). [help]
- Reading the chosen value: `If U_Fit == 2 Then`, or the `<val>` form. Both appear in shop code for list parameters; the difference (if any) is [open]. [shop] [open]
- The same list text can be typed as the Value in the System Level Parameters tool: `Opt 2=2|Opt 1=1|Opt 3=3`. [help]

### 4.5 `{}` substitution (name and text building)

- Braces insert the current value of a variable into names, paths and strings. [help]
- In a string: `Name = w{DX}h{DY}d{DZ}`, `COMMENT = {name} ({job.name})`; `'00{_I} text {_I}'`; `NAME = '{_Name}'` (help and shop). [help] [shop]
- In an identifier: `_MoreCon{_I}<bool> = False`, `PK2{_N}.X`, `Dim PK2{_N} As New Hardware`, `Cab.Interior{_I}.BO@{_J}.Y`, `_Spacing{_I}{_N}` (two substitutions in one name). 19 of 130 scripts, 426 uses. [shop]
- As a number: `U_Dado{_N}.COUNT = {_N}`, `100 + {n}`. [shop]
- Inside the braces only a name (optionally typed, `{count<int>}`) was seen; arithmetic inside braces: 0 seen. [shop]
- Typical use: loops over families of parameters `_Opt1`, `_Opt2`, ... created inside a `While`. [shop]

### 4.6 Delete

```
Delete U_Opt
```

- Removes the parameter from the object. [help]
- Written `delete` in shop scripts: 83 uses in 28 scripts, e.g. `delete _OFF_SET{_I}` and the guard `If LEND != 6 Then` / `delete U_Left`. [shop]
- Deleting a **part or operation**: set `QTY = 0`, or use a Delete-type UCS. `QTY = 0` was not seen in the shop. [help]

---

## 5. Assignment forms

| Operator | Meaning | Example | Source |
|---|---|---|---|
| `=` | stores the **equation**; it is re-evaluated whenever it is read, so it follows later changes | `X = 2 + 2`; `Y = DX / 2` | [help] |
| `:=` | **Compute Now**: evaluates the expression in the current state and stores the **value**, replacing the prior value (48 uses, 25 scripts) | `X := 2 + 2` | [help] [shop] |
| `+=` | add to the current value (42 uses, 21 scripts) | `DX += 2` | [help] [shop] |
| `-=` | subtract (33 uses, 12 scripts) | `DX -= 2` | [help] [shop] |
| `*=` | multiply | `DX *= 2` | [help] (0 shop uses) |
| `/=` | divide | `DX /= 2` | [help] (0 shop uses) |
| `X Adjust Add v`, `X Adjust Mult v` | older word forms of `+=` / `*=` (`BOARD.DX Adjust Add 2`, `Y Adjust Add imp(16)`) | | [help] (0 shop uses) |

Where each is right:

- Plain geometry that must follow its parent: `=` (keeps the equation alive). [help]
- A counter, a snapshot, or any value that must **not** change when something else changes: `:=`. Shop idiom: `_Orig<meas> := _Spacing` then keep editing `_Spacing`; `_Prev<int> := n - 1` inside a loop. [shop]
- Counters: initialise with `=`, step with `+=`: `_N<int> = 1` ... `_N<int> += 1`. [shop]
- Object properties take all forms: `LEDLIGHT.DX := 23mm`, `DADOEXMASTER.MATID := 1052`, `PRIORITY<int> := 100 + {n}`. [shop]

Pitfalls:

- Because `=` stores an equation, a value derived from a loop counter or from something you will edit again should be frozen with `:=`; the shop does exactly this (`_Prev<int> := _Count - 1` inside a loop, `_Orig<meas> := _Spacing`). The help states the `=` / `:=` difference; applying it to loops is an inference from both. [help] [shop]
- `+=` / `-=` on a parameter that has an equation: whether it adds to the evaluated value or the equation: [open].
- Assignment is a **statement**, never an expression; the `=` in `If X = 2 Then` is a comparison, the same text alone on a line is an assignment. [help]
- Whether `+=` / `-=` accumulate when the assembly is rebuilt and the UCS runs again: [open].

---

## 6. Operators and expressions

### 6.1 Arithmetic

| Op | Meaning | Source |
|---|---|---|
| `-` | unary minus (`-X`, `-:DZ`, `-this.ROBOX.ROF.DZ`) and binary minus | [help] [shop] |
| `+` | unary plus and binary plus | [help] |
| `*` | multiplication (`X * 2`) | [help] |
| `/` | division (`DX/2`) | [help] |
| `%` | modulus (`Y % Z`); 0 shop uses | [help] |
| `^` | power: `Y ^ Z` raises Y to Z; 0 shop uses | [help] |
| `( )` | grouping, freely nested | [help] [shop] |

- The help example `X = X * 2Y` suggests number-letter adjacency means multiplication; never rely on it, write `*`. [help] [open]

### 6.2 Comparison and logic (return True/False)

| Op | Meaning | Source |
|---|---|---|
| `==` | equivalence: `X == 1` | [help] |
| `=` | also tested as equality **inside `If` / `While` conditions** | [help] [shop] |
| `!=` | inequality | [help] |
| `<` `>` `<=` `>=` | ordering | [help] |
| `!` | logical NOT (`!a`) | [help] |
| `&` | logical AND (`X & Y`); 0 shop uses | [help] |
| `\|` | logical OR (`X \| Y`) | [help] |
| `and`, `or` | word forms; help examples `Cab.REnd = ASM_END_CLIPPED and RClip > 0`, `Cab.ConstID ==15 or Cab.ConstID = 16` | [help] [shop] |

- `==` vs `=` in conditions: the help says `==` "must be used in Object Tree IF statements" (equation fields), but its own UCS samples mix `==` and `=` in the same `If`. In 130 working scripts conditions contain `=` 445 times (84 scripts) and `==` 253 times (78 scripts); only 2 lines mix both. **Write `==`**; expect `=` in other people's scripts and read it as equality. [help] [shop]
- Shop condition operators (condition lines only): `!=` 116, `>` 106, `\|` 38, `<` 13, `and` 13, `<=` 12, `or` 11, `>=` 10; `<>`, `&`, `not`, `!x` 0. [shop]
- Strings are compared with `=` / `==` / `!=` and single-quoted text: `NAME == 'DWR_OPEN'`, `U_Type<val> == '5'`. Wildcards in comparison strings: help shows `Cab.Name = 'BD*'`; 0 seen in shop. [help] [shop]
- Every `If` / `While` condition in the shop compares something; a bare-truth test `If X Then` was not seen (0 of 826). [shop]

### 6.3 Precedence

- Stated in the help: **not stated.** [help]-silent [open]
- Seen working without parentheses: `If Cab.CLASS = 1 | Cab.CLASS = 3 Then` (comparison binds tighter than `\|`); `If :X < ::DX/2 Then`. [shop]
- Mixed `and` / `\|` / `or` without parentheses: not seen; **always parenthesise**: `If (A = 1) and (B = 2) Then`. [shop] [open]

### 6.4 Special expressions

- Material/schedule lookups by name: `MaterialID('name')`, `PullScheduleID('name')` (see 8.2). [shop]
- Schedule comparison: `If Cab.Face.DOR_OPEN.DOR.PULL._M:SchedID = PullScheduleID('Name') Then`. [shop]
- Trig in degrees: `ASIN`/`ACOS`/`ATAN` return degrees (help); shop code feeds degree angles to `COS`/`SIN` (`cos(AZ - 90)`) and converts `ASIN(...)` with `*3.14159/180`. [help] [shop]

---

## 7. Control flow

### 7.1 If

```
If <condition> Then
<statements>
End If

If <condition> Then
<statements>
Else
<statements>
End If
```

- `Then` ends the line; a `;` comment may follow. If the condition is False, flow drops to the matching `End If`. [help]
- Spellings of the closer in the corpus: `end if` 790, `End if` 30, `End If` 5 - all accepted; `EndIf` and `Endif`: 0. [shop]
- `Else` alone on a line: 18 uses in 5 scripts. `ElseIf`, `Else If`: 0. [shop]
- Nesting is unlimited in practice: the help sample nests nine `If`s; the shop has parenthesised conditions `If (A) \| (B) Then`. [help] [shop]
- 804 `If` lines in 122 of 130 scripts. [shop]
- Filters at the top are the normal way to restrict a UCS (class, type, name, end type, construction ID, own parameters): `Cab.Class`, `Cab.Type`, `Cab.Name = 'BD*'`, `Cab.DX = 0`, `Cab.REnd = ASM_END_CLIPPED and RClip > 0`, `Cab.ConstID = 15`. [help]

### 7.2 While

```
_N<int> = 1
While _N <= 4 Do
; body
_N<int> += 1
End While
```

- Help syntax: `While <condition> Do` ... `End While`. The help's own sample loops over indexed names: `While CAB.INTERIOR.{_NAME}@{_COUNT}.DX > 0 Do`. [help]
- Shop: 10 scripts, 24 loops, every one ends with `End While` in any case (`end while`, `End While`, `end While`, `End while`); `Wend`, `EndWhile`, `Loop`: 0. `Do` is always the last token on the line. [shop]
- **Enumerate siblings until none exist**: `While this.HNG@{_N}.Y != null Do` with `_N` starting at 1; used in 5 scripts. [shop]
- The condition may be parenthesised and contain arithmetic: `While (((C - 1) * (P + W)) < (DX - O1 - O2)) do`. [shop]
- Nothing in the help or corpus limits iterations or guards infinite loops; make sure the counter changes. [help]-silent [open]

### 7.3 Exit

```
_COUNT = 1
While CAB.INTERIOR.AS@{_COUNT}.DX > 0 Do
If CAB.INTERIOR.AS@{_COUNT}.ID == ID Then
_FOUND := ID
Exit
End If
_COUNT += 1
End While
```

- Documented as `If <condition> Then` / `Exit` / `End If`; the help shows it only inside a `While` (the sample above is adapted from it, with `AS` in place of the `{_NAME}` variable). It appears to leave the loop. 0 uses in the shop scripts. [help] [shop]
- Whether `Exit` outside a `While` ends the script for the current object: [open].

### 7.4 What does not exist

`ElseIf`, `Select Case`, `For ... Next`, `Do ... Loop`, `Repeat`, `Goto`, `Return`, `Sub`, `Function`, `Call`, arrays, user-defined functions, `Include`, `On Error`, string functions, `Mod` as a word. For all: [help]-silent and [shop]-unseen (every non-comment line of 130 scripts is in the statement inventory of 1.2). Code reuse across UCS:M scripts is by copy only; "Libraries" exist only for UCS:JS. [help] [shop]

---

## 8. Functions

### 8.1 Documented in the help

| Function | Signature | Meaning | Shop |
|---|---|---|---|
| `ABS` | `ABS(X)` | absolute value | 0 |
| `ACOS` | `ACOS(X)` | arccosine, **in degrees** | 0 |
| `ASIN` | `ASIN(X)` | arcsine in degrees | 1 script |
| `ATAN` | `ATAN(X)` | arctangent in degrees | 0 |
| `COS` | `COS(X)` | cosine of an angle (angle unit not stated; shop passes degrees) | 1 script |
| `COSH` | `COSH(X)` | hyperbolic cosine | 0 |
| `EXP` | `EXP(X)` | e to the given power | 0 |
| `IMP` | `Imp(X)` | metric mm to imperial: X / 25.4; for metric: `ABS(Imp(100))` | 2 scripts |
| `LOG` | `LOG(X)` | natural logarithm | 0 |
| `LOG10` | `LOG10(X)` | base-10 logarithm | 0 |
| `ROUND` | `ROUND(X)` | nearest whole number (one argument) | 1 script (6 uses) |
| `RPREC` | `RPREC(X)` | value rounded per the unit-precision system setting | 0 |
| `SIN` | `SIN(X)` | sine of an angle | 2 scripts |
| `SINH` | `SINH(X)` | hyperbolic sine | 0 |
| `SQR` | `SQR(X)` | square of a number | 0 |
| `SQRT` | `SQRT(X)` | square root | 0 |
| `TAN` | `TAN(X)` | tangent of an angle | 0 |
| `TANH` | `TANH(X)` | hyperbolic tangent | 0 |
| `TRUNC` | `TRUNC(X)` | drop the fraction | 1 script |
| `Xmm` | `300mm` | literal: metric measurement | 81 scripts |
| `Xin` | `12in` | literal: imperial measurement | 0 |

All rows [help]; last column [shop]. Example: `_HoleCount = ROUND((:DX - 30mm) / 120mm) - 1` is the shop form; `ROUND` takes **one** argument (no digits argument documented). [help] [shop]

### 8.2 Seen only in working scripts

| Function | Form | Meaning | Count |
|---|---|---|---|
| `MaterialID('name')` | takes the material **name** in single quotes | returns the material's ID; assigned to `MATID`: `X.MatID = MaterialID('Handle A')`. Also written `materialID(` | 47 uses, 17 scripts [shop] |
| `PullScheduleID('name')` | takes the pull-schedule name | returns the schedule's ID; compared with `_M:SchedID`: `If Cab.Face.DOR_OPEN.DOR.PULL._M:SchedID = PullScheduleID('Slim') Then` | 44 uses, 17 scripts [shop] |

- The help lists the IntelliSense "monikers" of the Code editor; they are the sanctioned family of such name-to-ID functions: `MaterialID(`, `TopConstID(`, `DoorStyleID(`, `AsmConstID(`, `DrawerConstID(`, `RollOutConstID(`, `IJointID(`, `AsmScheduleID(`, `SlideRailScheduleID(`, `TopScheduleID(`, `DrawerScheduleID(`, `RollOutScheduleID(`, `ColorScheduleID(`, `RoomScheduleID(`, `DoorScheduleID(`, `PullScheduleID(`, `HingeScheduleID(`, `GuideScheduleID(`, `MoldingScheduleID(`, `WireBasketScheduleID(`, `ClosetRodScheduleID(`, `FinishID(`, `TextureID(`. [help]
- Only two of them occur in the shop (above). Argument form of the others (name string vs. ID), and that each returns the database ID: by analogy only. [open]
- Many shop scripts use a literal ID instead (`MatID = 1234`, 18 uses); a literal ID is brittle across databases; prefer the moniker. [shop]

---

## 9. Creating objects

```
Dim <Name> As New <Class>
<Name>.<Property> = <value>
```

- Creates a new object attached to the current For Each object. Names must be unique among objects you create in one run (help). Re-using one name for a second `Dim` is common in the shop (27 scripts, e.g. left and right boring both `Dim _HPVBORE As New Linebore`): each `Dim` starts a fresh object and following lines address the newest one. [help] [shop]
- `Dim` is also written `dim`, `As`/`as`, `New`/`new`. A variable may share the class name (`dim Hole as new Hole`). Names may contain `{}` substitution. 151 `Dim` statements in 58 of 130 scripts. [shop]
- `<Name>.Visible = True` (or `1`) controls whether a Part shows graphically and on the cut list. [help]
- **Operations** (a `Dim` made while the For Each object is itself an operation) must be attached to the Part: `NewObject.Owner = Owner`. In shop scripts the For Each object was a Part and `Owner` was never used (0). [help] [shop]
- A Part you add by hand in the program is ignored by UCSs unless it has `UCSMOD = 1`; `UCSMOD` does **not** work on parts added by a UCS (size them in the script instead). [help]
- Properties accept value-type tags: `X.AX<deg> = 0`, `X.Visible<bool> = True`, `X.MatID<int> = 5`. [help] [shop]

### 9.1 Classes valid after `As New`

`ACAMDwg`, `Arc`, `Connection`, `Dado`, `DadoEx`, `Door`, `DoveTail`, `DrwFront`, `Guide`, `Hardware`, `Hinge`, `HingePlate`, `Hole`, `IJoint`, `Line`, `Linebore`, `MBlindDado`, `MDado`, `MDadoEx`, `MHole`, `MLinebore`, `Molding`, `NGAcsry`, `Part`, `Pull`, `Route`. [help]

- `Assembly` and `Opening` are For Each classes but are **not** in the `Dim` list. [help]
- `Hardware` is annotated "Must be used with Connectors". The shop creates `Hardware` freely in plain `Part` / `Assembly` scripts (18 scripts, 26 `Dim`s) with no `Connection` anywhere. Treat the help note as unexplained. [help] [shop] [open]
- Shop `Dim` counts by class: `Route` 48 (18 scripts), `Part` 30 (11), `Hardware` 26 (18), `Hinge` 16 (2), `Hole` 10 (3), `Line` 4 (1), `Linebore` 4 (2), `Pull` 3 (2), `Dado` 3 (2), `DadoEx` 2 (2), `MDadoEx` 2 (1), `Guide`, `Door`, `HingePlate` 1 each. `Arc`, `NGAcsry`, `Connection`, `IJoint`, `Molding`, `DrwFront`, `DoveTail`, `ACAMDwg`, `MHole`, `MLinebore`, `MDado`, `MBlindDado`: 0. [shop]

### 9.2 The nine basic properties (all classes)

`X Y Z` position (relative to the **parent**), `DX DY DZ` size, `AX AY AZ` rotation in degrees (right-hand rule; rotation order X, then Y, then Z; axes do not move with the part). `DX` width, `DY` length / height, `DZ` thickness / depth. Parts are built in a standard orientation then moved into place. [help]

### 9.3 Part

| Property | Meaning | Source |
|---|---|---|
| `Visible` | graphic + cut-list visibility (`True`/`1`) | [help] |
| `X Y Z DX DY DZ AX AY AZ` | placement and size | [help] |
| `QTY` | quantity (`QTY<int> = 3`); `QTY = 0` deletes the object | [help] |
| `WEIGHT` | decimal (`WEIGHT<dec> = 23.25`) | [help] |
| `NAME` | the part's description (26 of 30 shop `Part`s) | [help] [shop] |
| `MatID` | material ID | [help] [shop] |
| `BAND`, `MITL`, `MITR`, `MITT`, `MITB`, `F_BAND` `B_BAND` `L_BAND` `R_BAND` | banding and miters; `BAND = 'NNNN'`-style text | [shop] (`BAND` documented as a parameter: N / I / E ...) |
| `COMMENT`, `UCSMOD`, `LibPart` | comment text; modifiability; library part path `'Folder\Name'` (`LibPart = 'My-Cabinets\Panel'`, 6 uses in 5 scripts, on a new Part or on the For Each part) | [help] / [shop] |
| `_FACEWP` | face work plane: 1 Face, 2 Back, 3 Bottom, 4 Right, 5 Top, 6 Left | [help] |

```
;Adds a visible board to each adjustable shelf
For Each AS Part
Dim BOARD as New Part
BOARD.Visible<bool> = True
BOARD.X<meas> = 0
BOARD.Y<meas> = 0
BOARD.Z<meas> = 0
BOARD.DX<meas> = 3
BOARD.DY<meas> = :DY
BOARD.AX<deg> = 0
BOARD.QTY<int> = 1
```

(Pattern of the help's Dishwasher-Strip sample and UCS Sample #1.) [help]

### 9.4 Route, Line, Arc (graphic routes)

| Property | Meaning | Source |
|---|---|---|
| `_FACEWP` | work plane (values above) | [help] |
| `Visible<bool>` | shows the route | [help] |
| `X Y Z`, `DX DY DZ`, `AX AY AZ` | placement and size. Sample values: `Line` `DY = 10` (length), `DZ = 0.25`; `Arc` `DX = DY = 8` is labelled "Circle"; `AZ = -45` rotates the line. Exact meaning of `DZ` on a route is not stated | [help] [open] |
| `_RCUT` | path type: 0 centre-line, 1 inside, 2 outside, 3 outside door route | [help] |
| `TOOLID` | tool database ID (`TOOLID<int> = 64` also seen) | [help] [shop] |
| `_ANG1`, `_ANG2` | arc start / end angle in degrees (counter-clockwise by default) | [help] |
| `_CWARC` | `1` = clockwise arc | [help] |
| `_POCKET` | 0 automatic, 1 pocket, 2 outline only (10 shop `Route`s use it) | [help] [shop] |
| `_LEADEDGE`, `_FUDI` | lead-in/out edge number; face up/down influence (30 shop `Route`s) | [help] [shop] |

```
;Adds a line route to each router face part
For Each RF Part
Dim LIN as New Line
LIN._FACEWP = 1
LIN.Visible<bool> = True
LIN.DX = 0
LIN.DY = 10
LIN.DZ = 0.25
LIN.X = 5
LIN.Y = 5
LIN.Z = 0
LIN.AX = 0
LIN.AY = 0
LIN.AZ = -45
LIN._RCUT = 2
LIN.TOOLID = 5
```

(From the help's "Add Line and Arc Routes", shortened. A circle is `Dim CIR as New Arc` with `DX = DY = 8`; an arc adds `_ANG1 = 315`, `_ANG2 = 45` and, for clockwise, `_CWARC = 1`.) [help]

Shop `Route` (box route, 48 uses): `Visible`, `_FACEWP`, `X Y Z DX DY DZ AX AY AZ`, `TOOLID`, optionally `_POCKET`, `_LEADEDGE`, `_FUDI`; `.RCUT` / `.FACEWP` without underscore were also seen (2 each). [shop]

### 9.5 Hole, Linebore, Dado, DadoEx (operations)

| Class | Properties set (shop, evidence) | Source |
|---|---|---|
| `Hole` | `X Y Z`, `DX = DY` = diameter, `DZ` depth (`= :DZ` for through), `AX AY AZ`, `_FACEWP`, `S_OP = 1` (primary operation), `_MATCH = 1` (global primary), optional `S_DZ`, `_NORM` (projection search limit), `Visible` | [shop] 10 uses, 3 scripts; parameters per [help] |
| `Linebore` | as above plus `REPT` (number of holes), `SPCNG` (spacing); `_HPVBORE.REPT = ROUND(L / 120mm) - 1` | [help] [shop] 4 uses |
| `Dado` | `X Y Z DX DY DZ AX AY AZ`, `_FACEWP`, `PRIORITY`, `Visible`, `NAME` | [shop] 3 uses |
| `DadoEx` | same plus `COUNT`, `RADIUS`, `S_DZ`, `S_OP`, `_MATCH`, `_NORM` | [shop] 2 uses |
| `MDadoEx` | `S_OP`, `Visible`, `NAME`, `DZ`, `MATID`, `DX DY`, `X Y Z`, `AX AY AZ` | [shop] 2 uses |

```
;Adds a second row of vertical bore holes to line-bore operations
For Each LFVBORE Operation
If Cab.DZ > 24 Then
Dim VBORE as New Linebore
VBORE.Owner = Owner
VBORE.Visible = True
VBORE.DX = :DX
VBORE.DY = :DY
VBORE.X = (::DX / 2) - :x
VBORE.Y = 0
VBORE.Z = 0
VBORE.REPT = :REPT
VBORE.SPCNG = :SPCNG
End If
```

(Condensed from UCS Sample #6; `Owner` is required because the For Each object is an operation.) [help]

Operation names usable in For Each: line bores `LFVBORE LRVBORE`; guide bores `GFVBORE GMVBORE GRVBORE`; hinge bores `HPBORE` (plate), `HCBORE` (cup), `HCABORE` (cup anchor); construction bores `LEFHBORE LEMHBORE LERHBORE REFHBORE REMHBORE RERHBORE`; dados `STEDADO SHDADO TODADO BODADO NATDADO NABDADO NAEDADO UBDADO FBDADO PTDADO DADO`. [help]

Special parameters on operations: `REPT` (number of holes), `SPCNG` (spacing), `QTY = 0` (delete). [help]

### 9.6 Hardware, Pull, Hinge, Guide, HingePlate

| Class | Properties | Source |
|---|---|---|
| `Hardware` | `X Y Z`, `AX AY AZ`, `MATID` (material that carries the 3D model), `Visible`, `NAME`; `FACEWP` | [shop] 26 uses |
| `Pull` | help: `Visible`, `DX DY DZ`, `X Y Z`, `AX AY AZ`, `QTY`, `MatID` (size not required if the material is a model); shop adds `NAME` | [help] [shop] |
| `Hinge` | `MatID`, `Visible`, `X`, `Y`, `AY`, `AZ`, `NAME`; hinge placed per hinge opening using `HNG@n.Y` | [shop] 16 uses, 2 scripts |
| `HingePlate` | `MatID`, `Visible`, `X Y Z`, `AX AY AZ` | [shop] 1 use |
| `Guide` | `MatID`, `Visible`, `X Y Z`, `AX AY AZ`, `NAME` | [shop] 1 use |
| `NGAcsry` | `Visible`, `NAME`, `PRICE`, `Weight`, `DX DY DZ`, `Upchg`, `Cubes`, `Labor` (non-graphic accessory) | [help] |

```
;Adds a pull to each door
For Each DOR Part
Dim HANDLE as New Pull
HANDLE.Visible<bool> = True
HANDLE.DX = 0
HANDLE.DY = 0
HANDLE.DZ = 0
HANDLE.Y = :DY - 1.25
HANDLE.Z = 0
HANDLE.QTY = 1
HANDLE.MatID = MaterialID('Round Pull')
If :HNG = 1 Then
HANDLE.X = :DX - 2.75
End If
If :HNG = 2 Then
HANDLE.X = 2.75
End If
```

(Shape of the help's Cam-Lock FAQ; `MatID` there is a literal ID, replaced by the shop-style `MaterialID(...)` lookup. `HNG`: 1 left, 2 right, 3 top, 4 bottom.) [help] [shop]

The `NGAcsry` row above is the property set of the help sample "Add Non-Graphic Accessory" (`For Each CAB Assembly`, then `Dim Addon as New NGAcsry`). [help]

Hardware / Hinge / HingePlate / Guide / Pull need a **material** (that is how a 3D model is attached): `MatID` set with `MaterialID('...')` in 31 shop uses, with a number in 18. [help] [shop]

---

## 10. Public variables

```
Public BSpacing = imp(32) ;Bore spacing
Public Oversized := DX > 40 ;When is the cabinet oversized?
Public HoleD<meas> = 8mm ;Hole diameter
```

- Syntax: `Public VariableName [:]= DefaultValue [;Description]`; each declaration on **one line**. [help]
- `=` or `:=` as in 5. [help]
- Public variables are listed in the **Public Variables** panel on the left of the User Created Standards screen when that UCS is selected; the `;` text is the description. [help]
- Once a user edits a variable in that list a "modified" flag is set; from then on the value always comes from the list, even if the code default changes. Workaround: rename the variable in the code. [help]
- Use in the body as a bare name (`HoleD`, `ExtraD`). [shop]
- Types: the help syntax shows no tag; shop scripts write `Public Name<meas> = 8mm`, `<int>`, or none (`Public Tool_PID = 0`). 9 declarations in 5 scripts. [help] [shop]
- Placement: help says "at the top" only in picture text; **all 5 shop scripts put `Public` lines directly after the `For Each` header**. Put them there. [help] [shop]
- UCS:JS cannot declare public variables in code (added by hand in the sidebar). [help]

---

## 11. UCS settings that live outside the code (brief; steps in `08-menus.md`)

| Setting | What it does | Source |
|---|---|---|
| Type | **Add** (add/link a part or operation to an assembly, opening, part or operation), **Modify** (change a selected part/operation), **Delete** (remove it). Shop sidecars (168): Modify 124, Add 21, Delete 0, Divider 23 | [help] [shop] |
| Macro type | Standard UCS Macro (UCS:M) or JavaScript (UCS:JS); icon in the Type column | [help] |
| Link To / applies-to | which Assembly / Part / Operation the UCS attaches to; becomes the `For Each` | [help] |
| Filters (wizard tabs) | Assembly Class + object type; Assembly Name with `*` and `?` (e.g. `SB*`); Assembly parameter conditions; End Types; Construction Methods; Conditions for the object; Part Values; Part Parameters (`QTY`, `REPT`, `SPCNG`, others). Nothing selected = no restriction. In code the same filters are `If` lines | [help] |
| Wizard vs Code | Re-opening in the Wizard **discards** manual code edits; use Code to change logic | [help] |
| Order | Up/Down buttons set priority; UCSs run in list order | [help] |
| Description | pulled from the first remark line | [help] |
| Enabled | per-UCS switch (24 of 168 shop UCSs disabled) | [help] [shop] |
| Pre-Build | apply **before** the assembly is built; only for UCSs that change **construction parameters** (`BKTYPE`, `ESHAPL`, `ESHAPR`, `ETL`, `ETR`), never for UCSs that add/modify/delete parts or change `X Y Z DX DY DZ AX AY AZ`. Test first without it; use it if results appear only after a room rebuild. Shop: 11 classic UCSs flagged, 6 `Assembly`, 4 `Opening`, 1 `Part` | [help] [shop] |
| Assembly name in shop metadata | `*` for 162 of 168; specific names for 6 | [shop] |
| Convert to JS / Restore | convert a UCS:M to UCS:JS (a copy of the original is kept); Restore discards the JS | [help] |
| Divider | a section header in the list; its code is just `;` | [help] [shop] |
| Editor | IntelliSense for parameters and monikers (`MaterialID(` ...), collapsible nodes, bookmarks, line numbers | [help] |

Pre-Build examples from the help:

```
;Deletes finished back on cabinets at peninsula walls
For Each Cab Assembly
If ::DZ < Imp(.5) Then
BKTYPE = 0
End If
```

[help]

---

## 12. A complete annotated example and a cheat sheet

Generic example (all constructs are from sections 2-10; this is a teaching script, not an extracted one; it contains no shop IDs). Lint it with `python tools/ucs.py lint <file>` before use.

```
;Adds optional mounting rails to base cabinets, with a prompt and choice list
Public RailW<meas> = 40mm ;Rail width (editable in the Public Variables list)
For Each CAB Assembly
If this.CLASS == 1 Then ;base cabinets only
If U_Rails == null Then ;create the attribute once
U_Rails<int> = '<lst> None=0|One rail=1|Two rails=2'
U_Rails<style> = 1 ;1 = Attribute (prompted)
U_Rails<desc> = 'Mounting rails'
End If
If U_RailNote == null Then
U_RailNote<text> = 'Rails added by UCS'
U_RailNote<style> = 2 ;2 = Note
U_RailNote<desc> = 'Rail note'
End If
_N<int> = 1 ;counter (a parameter on the cabinet)
While _N <= U_Rails Do
Dim RAIL{_N} as New Part ;one new Part per pass
RAIL{_N}.Visible<bool> = True
RAIL{_N}.NAME = 'Rail {_N}'
RAIL{_N}.X<meas> = RailW
RAIL{_N}.Y := DY - 100mm * _N ;frozen now, not an equation
RAIL{_N}.Z<meas> = 0
RAIL{_N}.DX<meas> = DX - 2 * RailW
RAIL{_N}.DY<meas> = 60mm
RAIL{_N}.DZ<meas> = 18mm
RAIL{_N}.AX<deg> = 0
_N<int> += 1
End While
If U_Rails == 0 Then
Delete U_RailNote ;remove the note when no rails
End If
End If
```

What it demonstrates: header and first-line comment; `Public`; filter `If`; create-once guard with `== null`; `<int>`/`<text>` tags, `<lst>`, `<style>`, `<desc>`; counter loop with `While`/`+=`; `{}` in a `Dim` name and in a string; `Dim ... As New Part`; property tags `<meas>`/`<deg>`/`<bool>`; `:=` versus `=`; `Delete`. The object-creation property set for `Part` follows 9.3. [help] [shop]

(Parameter name `U_Rails` follows the help's recommendation to prefix user parameters with `U_`.) [help]

### 12.1 Cheat sheet

```
; comment (to end of line)          'text'  (single quotes only)
For Each A|B|C* Part                  header, one per script, runs per matching object
X, this.X     own parameter          :X parent   ::X grandparent   Cab.X cabinet
Cab.Face.DOR_OPEN.DOR.PULL           . = down      RU@2 = 2nd sibling      {v} = substitute v
_M:MatID  _M:DZ  _M:SchedID          material of the part
X = expr   stores equation           X := expr   compute now
X += 1   -= *= /=                    X<int> = 1   typed (meas int bool text deg dec crncy)
X<style> = 1  X<desc> = 'Prompt'     X<lst> in a string: '<lst> A=1|B=2'  (first = default)
If X == null Then                    ... Else ... End If      (== for tests; != for not-equal; no <>)
While c Do ... End While             counter: N<int> = 1 ... N<int> += 1
Delete X                             Exit (inside While)
Dim P As New Part|Route|Line|Arc|Hole|Dado|Linebore|Hardware|Pull|Hinge|...
P.Visible = True  P.X P.Y P.Z P.DX P.DY P.DZ P.AX P.AY P.AZ  P.MatID = MaterialID('name')
300mm  12in  Imp(x)  ROUND TRUNC SQRT SIN COS ABS ...      & | and or ! + - * / % ^
Public Name<meas> = 8mm ;desc        (right after the For Each line)
QTY = 0 deletes an object            UCSMOD = 1 lets a UCS modify hand-added parts
```

[help] [shop]

---

## 13. Where working scripts differ from the help

| Topic | Help says | Working scripts do | Use |
|---|---|---|---|
| First line | "The 1st line of every UCS must be a comment" | 22 of 130 start with `For Each` | write a comment |
| `=` in conditions | `==` "must be used in Object Tree IF statements" (equations); samples mix both | `=` 445 uses, `==` 253 | write `==`; read `=` as equality |
| Unique `Dim` names | "objects must have unique names" | same name re-declared in 27 scripts | use unique names |
| `Hardware` | "Must be used with Connectors" | `Dim ... As New Hardware` in 18 scripts, no connectors | works in practice; [open] why |
| Material field | prose `_M:SchID`, sample `schedid` | `SchedID` | `SchedID` |
| Adjust forms | `X Adjust Add v`, `Adjust Mult` (old samples) and `+= -= *= /=` | only `+=` and `-=` (75 uses) | `+=` etc. |
| Class check | `Cab.Class == ASM_CLASS_BASE` | `Cab.CLASS = 1` (0 uses of `ASM_*`) | either |
| `Public` position | "at the top" (picture) | after the `For Each` line (5 of 5) | after `For Each` |
| Operators | `&` AND, `\|` OR | `\|` 38, `and` 13, `or` 11, `&` 0 | `\|` / `and` / `or` |
| Functions | 19 math functions | MaterialID / PullScheduleID dominate; few math calls | as needed |
| `Exit` | documented inside `While` | 0 uses | rarely needed |

[help] [shop]

---

## 14. Look it up

> **Look it up** (run from the kit root; works from any directory)
> - `python tools/ucs.py api <function or statement>` e.g. `api ROUND`, `api "Dim"`, `api "End While"`, `api "<lst>"`
> - `python tools/ucs.py part <name>` e.g. `part FS`, `part "Fixed Shelf"`
> - `python tools/ucs.py param <name>` e.g. `param QTY`, `param _FACEWP`
> - `python tools/ucs.py tree <node>` e.g. `tree DOR_OPEN` (kind, parents, children, parameters)
> - `python tools/ucs.py lint <file.ucs>` (UCS:M or UCS:JS; exit 1 = errors)
>
> Related guides: `01-mental-model.md`, `02-object-tree.md`, `03-parts-catalog.md`, `07-equations.md`, `08-menus.md` (click-by-click for parameters, choice lists, creating/ordering/Pre-Build UCSs), `09-patterns.md`, `10-pitfalls.md`.

---

## 15. Not known

- Operator **precedence** (help silent); only `=`/`!=` binding tighter than `|` is seen. [open]
- Whether `X == null` also finds a parameter inherited from a parent. [open]
- Whether `+=` / `-=` on a parameter that holds an equation changes the equation or the value; whether re-running on rebuild accumulates. [open]
- How a **bare number** is read in a metric installation (the shop always writes `mm`). [open]
- Difference between `Name` and `Name<val>` when reading a list parameter. [open]
- Exact effect of `Exit` outside a `While`; any loop-iteration limit. [open]
- Escape of `'` inside a string; `;` inside a string; maximum string length; maximum nesting depth. [open]
- Whether a single script may contain more than one `For Each` (never seen). [open]
- Which spelling the interpreter prefers for `LBoreMaster`/`LineBoreMaster`-style classes, and `MBlindDado` vs `BlindDado`. [open]
- Whether `For Each DOR Part` and `For Each DOR Door` differ. [open]
- Why `Hardware` works without Connectors in shop scripts. [open]
- Meaning and legal values of `LibPart`, `BAND` text, `MITL/MITR/MITT/MITB`, `F_BAND`..`R_BAND` beyond the shop usage. [open]
- Argument form and return type of monikers other than `MaterialID` and `PullScheduleID`. [open]
- Whether `&`, `^`, `%`, `*=`, `/=`, `Adjust Add` actually behave as documented (0 shop uses). [open]
- Whether `{}` can contain expressions. [open]
- Units of `SIN`/`COS`/`TAN` arguments (help silent; shop passes degrees). [open]
- Whether `_CV:nnn` (construction-method standard value, documented for Object Tree equations) works inside UCS:M. [open]
