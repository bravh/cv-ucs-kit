# 07 - Equations and formulas

An equation is a small expression that CV evaluates to give a parameter its value. This guide covers where you can type one, the syntax, units, references to other nodes, text substitution, the placement parameters of boards and cabinets, and what the help says about Object Intelligence. Read `01-mental-model.md` and `02-object-tree.md` first.

Tags: `[help]` stated by the help; `[probed]` measured by running; `[analysis]` worked out by studying real job files and how the program rebuilds them, not stated in the help; `[measured]` counted in real jobs; `[open]` not settled.

## 1. Where an equation can be typed

| Place | What you get | Notes |
|---|---|---|
| Object Tree (Room level sidebar, Edit on a parameter) | an equation on one node of one cabinet | the "Part Intelligence" of the help; affects only that Assembly [help] |
| Parameters dialog (SL_Parameters) | the default value of a custom or system parameter, including a choice list | fields: Prompt, Parameter, Value, Type, Class, Style [help] |
| Catalog (Construction Method, a saved Assembly) | an equation stored with the cabinet type | preserved with the catalog entry [help] |
| New Part wizard "Relate to Assembly Part" | writes formulas for you such as `Part X Position + 0` | [help] |
| UCS script | an assignment, which in UCS:M becomes an equation on the current object | `DX = DY / 2` [help] |
| UCS:JS | `_this.DX = 'dy / 2'` (a string is an equation) or `SetParameter('DX','dy / 2')` | a number sets a value [help] |

Choose by reach. One cabinet: the Object Tree. Many cabinets of a kind: a UCS (rule of thumb: two or more items means a UCS). A default for every new cabinet: the Parameters dialog or the catalog. [help]

An equation typed in the Object Tree can be tested with a button that shows "Condition returned" and "Equation returned". A syntax error shows `ERROR / Syntax Error`. A misspelled name is not a syntax error: it reads as 0. [help]

## 2. Equation lines with conditions (IF / THEN)

An Object Tree parameter can hold several lines. CV evaluates them one by one until a condition is non-zero, and the matching line's result is the value. [help]

```
IF TS_WIDTH THEN TS_WIDTH
IF 1 THEN 4
```

Read it as: if `TS_WIDTH` exists and is non-zero use it, otherwise 4. The last line has the condition `1`, which is always true, so it is the default. [help]

Rules:

- Put the most specific line first and the default last.
- A condition is any expression; zero means false and anything else means true.
- `null` tests for existence: `IF U_X == null THEN 3`.
- In a UCS the same thing is an `If ... Then ... End If` block. [help]

## 3. Syntax

### 3.1 Operators

| Group | Operators |
|---|---|
| Arithmetic | unary `+` `-`; binary `+` `-` `*` `/` `%` `^` |
| Comparison | `!` (not) `<` `>` `<=` `>=` `==` `!=` |
| Logic | `&` `|` |
| Assignment (UCS:M) | `=` `:=` `+=` `-=` `*=` `/=` |
| Delete (UCS:M) | `Delete X` |
| Existence | `null` |

All [help]. Notes:

- Multiplication and division bind tighter than addition and subtraction. Parentheses nest freely. Use them whenever in doubt, because the full precedence table is not documented. [open]
- The help examples mix `=` and `==` as the comparison. Use `==` for comparison and `=` for assignment in UCS code. Inside an Object Tree equation a single `=` after `IF` is also seen in the help; avoid it. [help, contradictory]
- `%` is the remainder. `^` is a power.
- `&` and `|` combine tests: `IF DX > 300mm & DY < 900mm THEN 1`.

### 3.2 Functions

`ABS ACOS ASIN ATAN COS COSH EXP IMP LOG LOG10 ROUND RPREC SIN SINH SQR SQRT TAN TANH TRUNC`. [help]

- `IMP(x)` is the help's name for "convert millimetres to inches"; the help also writes it `Imp(.5)`. Argument and result units are not spelled out for every function. [open]
- Angles are in degrees (parameters `AX`, `AY`, `AZ`). Whether `SIN`, `COS` take degrees or radians is not stated. [open] Test `SIN(90)` in the tester before using it.
- `SQR` is the square and `SQRT` the root (the usual meaning); the help gives only the names. [open]

### 3.3 Literals and units

CV stores lengths in inches. You may type a unit on a number. [help]

| Typed | Means |
|---|---|
| `12in` | 12 inches |
| `300mm` | 300 millimetres, stored as 11.811 inches |
| `10` | a bare number; the unit depends on the context [open] |

In the Object Tree you can type `12in` or `300mm` directly into a value. [help] The unit buttons on the UCS and parameter screens toggle the display between inches and millimetres; they do not change what is stored. [help]

In UCS:JS a number is always inches, and `Imperial(mm)` divides by 25.4. [probed]

Example:

```
;Sets a custom parameter to the cabinet depth minus 2 mm (U_ name is an example)
For Each Cab Assembly
U_SHELFD<meas> := DZ - 2mm
```

### 3.4 Value tags

A parameter has a type, written as a tag after its name. [help]

| Tag | Type |
|---|---|
| `<crncy>` | currency |
| `<meas>` | measurement (length) |
| `<deg>` | degrees |
| `<int>` | integer |
| `<bool>` | true or false |
| `<dec>` | decimal |
| `<text>` | text |
| `<style>` | 0 Value, 1 Attribute, 2 Note |
| `<desc>` | description |
| `<lst>` | choice list designator (see section 3.6) |

In the Parameters dialog the Type field offers Measurement, Degrees, Integer, Boolean, Decimal and Text. [help]

`<style>` decides what survives a rebuild. A Value is recomputed; an Attribute or Note is preserved. See `01-mental-model.md`, section 7. In practice: for a flag that a UCS sets, an Attribute (`<style> = 1`) persists across builds, so guard it with `If U_X == null Then`. [analysis]

### 3.5 Loops

UCS:M has `While ... Do ... End While` and `Exit`. [help]

```
;Counts the adjustable shelves of the first Interior section into a cabinet parameter
For Each Cab Assembly
_N<int> = 1
While Cab.Interior.AS@{_N}.DX > 0 Do
_N<int> += 1
End While
U_SHELFCOUNT<int> := _N - 1
```

Equations in the Object Tree have no loops. Use a UCS.

### 3.6 Choice lists

A list value starts with the designator `<lst>`. Entries are `prompt=value` separated by `|`. The first entry is the default. [help]

```
;Adds a choice list to a left and right end (the _UCSLST name comes from the help example)
For Each LF|RF Part
If _UCSLST == null Then
_UCSLST<int> = '<lst>Val 2=2|Val 1=1|Val 3=3'
_UCSLST<style> = 1
_UCSLST<desc> = 'UCS'
End If
```

The help example writes the same list on two lines and uses `=` after `If`. The version above is the same idea with `==` and one line; whether the multi-line string form is required is [open]. The `_UCSLST` name is a help example and does not resolve as a system parameter.

If an Attribute has a choice list, the sidebar offers the list in place of the edit box. A Note with a list shows it in the Notes tab. [help]

## 4. References to other parameters

### 4.1 By name

A bare name reads the parameter by that name on the current node, then upward: part, cabinet, wall face, wall, room, and (probably) job. The first hit wins. A name found nowhere reads as 0. [help]

```
IF TS_WIDTH THEN TS_WIDTH
```

### 4.2 By path

Paths use `.` for children and `:` for parents. [help]

| Path | Reads |
|---|---|
| `DX` | this node's DX |
| `:DX` | the parent's DX |
| `::DZ` | two levels up |
| `Cab.DY` | the cabinet's DY |
| `CAB.CASE.DE.X` | the X of the deck inside the case |
| `Cab.Interior.AS@2.DX` | the second adjustable shelf's width |

Shape of an Object Tree equation: the first segment is always `CAB`, whatever the cabinet is called. [help]

Do not hard-code board thickness. Reuse a sibling's value: `case.dx/2 - (board.dx/2)`, `Cab.DY - DZ`, `Face.Z - DX`. [help] The help also advises:

- Thickness comes from the material; avoid formulas on ends (there are ten end types).
- Prefer reusing a sibling's value, for example `CAB.CASE.DE.X`.
- X, Y or Z equal to 0 need no formula.
- Rotation almost never needs a formula.

### 4.3 Material and standards values

Some references start with an underscore and a short prefix. [help]

| Reference | Meaning |
|---|---|
| `_CV:238` | a construction-standard value (number 238) |
| `_M:DZ` | the material's thickness |
| `_M:MatID`, `_M:SchedID` | material identifiers |

The meaning of other numbers after `_CV:` is not listed in the help. [open] `_M:DZ` resolves in the parameter catalog.

### 4.4 In UCS:JS

```
//UCS:JS - copy the cabinet height into a custom parameter, then read it back
var h = _cab.GetParameterValue('DY');
_cab.SetParameter('U_HGT', h);
```

`GetParameterValue(name)` searches up the tree by default; add `true` to read only the local parameter. It returns null when the name is missing. [help, probed] Type `VAL_INTEGER` is 4 and `VAL_BOOL` is 5. [probed]

A string passed as a value is an equation: `_this.DX = 'dy / 2'`. [help] A JS `var` is not a parameter, so `'DX + MY_VALUE'` with a `var` fails. Build the string with the value: `'DX + ' + myValue`. [help, inference]

## 5. Text substitution with braces

Braces insert a parameter's value into text. [help]

```
NAME = w{DX}h{DY}d{DZ}
PARTMAT = {material}
```

- `{DX}` inserts the value of DX, as text.
- A path may go inside: the help's text example uses `{job.name}`, a hint that `job.` is a path root. [help]
- The braces also build a path: `Cab.Interior.AS@{_N}.DX` uses the value of `_N` as the number.
- Whether an expression (`{DX/2}`) is allowed inside braces is not stated. [open]
- In JS the equivalent is `FormatText('WIDTH{DX}')`. [help]

## 6. Position, size and angle: X Y Z DX DY DZ AX AY AZ

Every node has these nine. Their meaning depends on the node type. [help]

| Parameter | Board | Cabinet |
|---|---|---|
| X, Y, Z | offset from the parent's reference point | offset from the wall face reference |
| DX | width of the board in its own X direction | width |
| DY | length | height |
| DZ | thickness | depth |
| AX, AY, AZ | rotation about X, Y, Z in degrees | rotation of the cabinet |

Details:

- Reference point of a cabinet: left-bottom-back. Of a board in normal orientation: left-bottom-back, always on the back of the material. [help]
- Rotation order: X, then Y, then Z. The axes do not move with the part. Positive is counter-clockwise looking toward the origin. Sizes do not change under rotation. [help]
- The program's transform is T(X,Y,Z) then Rz(AZ), Ry(AY), Rx(AX). Y is up. Z points out of the wall. [analysis, verified]
- A cabinet's Case DY is the cabinet DY minus the toe height. [help]
- Parts added by hand come in at X equal to minus half the cabinet width. [help]
- X, Y, Z are relative to the parent, so moving a container moves its parts. DX, DY, DZ of a parent do not scale children unless an equation says so. [help, inference]

Orientation types for boards [help]:

| Type | Boards | Reference point |
|---|---|---|
| front | doors, backs | left-bottom-back |
| left | LF, LU | right-bottom-back |
| right | RF, RU | left-bottom-front |
| top | shelves, stretchers | same as normal |
| bottom | deck, bottom | left-top-front |

Typical equations from the help [help]:

| Goal | Equation |
|---|---|
| a shelf centred in the case | `case.dx/2 - (board.dx/2)` |
| a part at the cabinet's top edge, minus its own thickness | `Cab.DY - DZ` |
| a face part pulled in by a board's width | `Face.Z - DX` |

Equations that set size or position of a part must not use Pre-Build. They take effect as soon as the parameter changes. [help]

Example: a UCS that makes every adjustable shelf 2 mm narrower, written as an equation of its parent's width rather than a hard number.

```
;Makes adjustable shelves 2 mm narrower than their parent (rebuilt each time, so repeatable)
For Each AS Part
DX := :DX - 2mm
```

`:DX` is the parent's DX. Because `DX` on a regenerated part starts from the construction value, an absolute assignment gives the same result on every build. Whether the parent of `AS` is `Interior` (so that `:DX` is the interior width) depends on the cabinet; check with `tree AS --all`. [measured]

## 7. Updating values: = versus := versus +=

| Operator | Effect | Repeatable? |
|---|---|---|
| `X = v` | sets an equation or a value | yes if v is absolute |
| `X := v` | sets an absolute value; use for parameters you create | yes |
| `X += v`, `-=`, `*=`, `/=` | update the current value | only on a regenerated value |

Why: on every build CV removes UCS effects from values that are not preserved, then your UCS runs. So `+=` on a regenerated board value starts from the construction value each time and is safe. `+=` on a parameter that persists (an Attribute or Note) or that a UCS created itself does not give the same result twice. Use `:=` with an absolute value. [analysis, inference]

`+=` on a parameter flagged System or Attribute is [open]; do not use it.

## 8. Object Intelligence and the Intelligence Workshop

What the help says is brief.

- The Parameters dialog says custom and system parameters "can be used to trigger UCS's, Object Intelligence, or add Notes". [help]
- The New Part wizard offers "Relate to Assembly Part", which writes formulas for X, Y and Z. [help]
- The FAQ "Know the Difference Between a UCS and Part Intelligence": Part Intelligence is instructions written at the Part level, affecting only that Assembly; a UCS applies to all, some or conditional Assemblies. [help]
- "Learn Formulas" points to the **Intelligence Workshop**, a set of lessons (the Basics pages and exercises 1 to 6). [help]

What the Workshop teaches, in short [help]: the Object Tree is where you type equations; the first level is always `CAB`; use the equation tester; use IF lines for defaults; reuse sibling values.

What the help does not state: a formal definition of "Object Intelligence", the full list of function names and their units, and the evaluation order of intelligence inside the tree. Treat any claim about those as [open].

## 9. Common mistakes

| Mistake | Fix |
|---|---|
| A misspelled name returns 0 and nothing complains | test with `null`; check names with `python tools/ucs.py param NAME` |
| A hard-coded 0.75 for board thickness | reuse a sibling DX or `_M:DZ` |
| Mixing mm and inches | write the unit: `10mm`, `1in`; in JS use `Imperial()` |
| `+=` on a custom Attribute | `:=` with an absolute value, plus a null guard |
| A JS `var` inside an equation string | build the string with the value |
| Pre-Build on a position equation | not needed; Pre-Build is for construction inputs only |
| Writing equations on the room or job from a UCS | not possible; UCSs run on cabinets and below |
| An equation on a part that CV regenerates, expecting it to persist | put it in a UCS, which runs on every build |

## 10. Quick reference

```
Compare   ==  !=  <  >  <=  >=         Logic   &  |  !
Assign    =  :=  +=  -=  *=  /=        Delete  Delete X
Parent    :DX   ::DZ                   Child   Cab.Interior.AS@2.DX
Text      NAME = w{DX}h{DY}            Choice  '<lst>A=1|B=2'
Units     10mm  1in   (JS: Imperial(mm))
Types     <meas> <int> <bool> <dec> <text> <deg> <crncy> <style> <desc>
```

> **Look it up**
>
> - `python tools/ucs.py param NAME` - does a parameter exist and what is it.
> - `python tools/ucs.py tree NAME --all` - which node holds which parameters.
> - `python tools/ucs.py lint FILE` - check a script.
> - Help: `Parametric_Editing` (Writing_Formulas, Part_and_Object_Orientation, the Intelligence Workshop pages), `Tips_Tricks_FAQs\UCS\Functions_and_Operators`, `SL_Parameters`.

## 11. Not known

- The full operator precedence table, and whether `==` and `=` are interchangeable inside Object Tree equations. [open]
- Argument units of `SIN`, `COS`, `TAN` and the exact meaning of `SQR`, `RPREC`, `IMP` for every case. [open]
- The unit of a bare number in a UCS:M equation (inches assumed). [open]
- Whether an expression is allowed inside `{}`. [open]
- Whether the multi-line choice-list string in the help is required. [open]
- What numbers other than 238 mean after `_CV:`. [open]
- Whether Room and Job parameters are read by a bare name in UCS:M, and by `GetParameterValue` in JS. [open]
- The behaviour of `+=` on a System or Attribute parameter. [open]
- A formal definition of Object Intelligence. [open]
