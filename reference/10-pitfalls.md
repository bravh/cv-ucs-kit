# 10 - Pitfalls: concrete mistakes and their fixes (Cabinet Vision 2026)

Audience: an AI agent that writes UCS scripts. Each entry shows the wrong code, what happens, the right code and a source tag. Patterns to copy are in `09-patterns.md`; syntax is in `04-ucs-m-language.md`; install steps are in `08-menus.md`.

Tags: `[help]` official help; `[analysis]` worked out by studying real job files and how the program rebuilds them, not stated in the help; `[cv-verified]` confirmed by a test in Cabinet Vision; `[measured]` counted in real job files; `[probed]` observed by calling the API; `[shop]` seen in one working shop's scripts; `[open]` not settled by anything read.

"Linter" means `python tools/ucs.py lint <file>`. Where an entry says the linter catches or misses a mistake, that was tested with the exact wrong snippet shown.

---

## Group 1. Writing BASIC, VB or Python instead of UCS:M

### 1. `EndIf` as one word

```ucsm-bad
For Each DOR Part
If U_A == 1 Then
QTY = 0
EndIf
```

Happens: the block never closes; the script does not parse. The linter reports error `m-endif`. [help]

```ucsm
;Removes doors when U_A is 1
For Each DOR Part
If U_A == 1 Then
QTY = 0
End If
```

Blocks close with `End If` (two words) and `End While`. [help]

### 2. `'` or `//` as a comment

```ucsm-bad
For Each DOR Part
' trim the door
DY -= 3mm
```

Happens: `'` opens a string in UCS:M, so the line is read as a broken string. The linter reports `m-foreign-comment`. [help]

```ucsm
;Trims the door
For Each DOR Part
DY -= 3mm
```

A remark starts with `;` in UCS:M. In UCS:JS it starts with `//`. [help]

### 3. `Dim x As Integer`

```ucsm-bad
For Each DOR Part
Dim x As Integer
x = 1
```

Happens: `Dim` only creates objects (`Dim Name As New Class`). A plain variable is a parameter with a type tag. The linter reports `m-foreign-syntax`. [help]

```ucsm
;Counter as a parameter
For Each DOR Part
_X<int> = 1
```

### 4. `ElseIf`

```ucsm-bad
For Each DOR Part
If U_A == 1 Then
QTY = 0
ElseIf U_A == 2 Then
DY -= 1mm
End If
```

Happens: `ElseIf` does not exist. The linter reports `m-endif`. [help]

```ucsm
;Nested If instead of ElseIf
For Each DOR Part
If U_A == 1 Then
QTY = 0
Else
If U_A == 2 Then
DY -= 1mm
End If
End If
```

### 5. Double quotes

```ucsm-bad
For Each DOR Part
U_N<text> = "abc"
```

Happens: strings use single quotes only. The linter reports `m-foreign-syntax`. [help]

```ucsm
;Single-quoted text
For Each DOR Part
If U_N == null Then
U_N<text> = 'abc'
End If
```

### 6. `<>` and `&&`

```ucsm-bad
For Each DOR Part
If U_A <> 1 && U_B == 2 Then
QTY = 0
End If
```

Happens: neither operator exists. The linter reports two `m-foreign-syntax` errors. [help]

```ucsm
;Not-equal and AND
For Each DOR Part
If U_A != 1 and U_B == 2 Then
QTY = 0
End If
```

UCS:M uses `!=`, `==`, `and` or `&`, `or` or `|`. UCS:JS uses the C-style `!=`, `==`, `&&`, `||`. [help]

---

## Group 2. Wrong target

### 7. A class that does not exist

```ucsm-bad
For Each DOR Cabinet
DY -= 1mm
```

Happens: `Cabinet` is not a `For Each` class; the script runs on nothing. The linter warns `m-unknown-class` and suggests `Assembly`: a cabinet is targeted as `For Each CAB Assembly`. The valid classes are `Assembly`, `Part`, `Operation`, `Opening`, `Hinge`, `Pull` and others; check with `api` before use. [help]

```ucsm
;A part target
For Each DOR Part
DY -= 1mm
```

### 8. A part code that does not exist

```ucsm-bad
For Each DOOR Part
DY -= 1mm
```

Happens: no part is called `DOOR`, so nothing matches. The linter warns `m-unknown-part`. Run `python tools/ucs.py part DOR` to confirm a code. [help]

```ucsm
;The door container is DOR
For Each DOR Part
DY -= 1mm
```

### 9. Container versus board

`DOR` is the door container. Its child `S_DSLAB` is the board (Door Slab). Material, banding and cut-list fields belong to the board. In real jobs `BAND` is on 461 of 878 `S_DSLAB` objects and on 15 of 530 `DOR` objects. [measured]

```ucsm-bad
For Each DOR Part
BAND = 'DDDD'
```

Happens: the value lands on the container, which the cut list does not read for banding. The linter does not catch this: both codes exist. [measured]

```ucsm
;Banding is set on the door slab board
For Each S_DSLAB Part
BAND = 'DDDD'
```

Whether `S_DSLAB` follows a resized `DOR` is `[open]`. [open]

### 9a. `:` in a condition of a cabinet script

```ucsm-bad
For Each CAB Assembly
If :DX > 900mm Then
U_Wide<bool> := True
End If
```

Happens: in an `If` the object is the cabinet, so `:DX` is the width of the cabinet's PARENT, the wall. Almost every wall is wider than 900 mm, so the test is true for every cabinet. The linter hints `m-parent-on-cabinet`. [help]

```ucsm
;Marks cabinets wider than 900 mm
For Each CAB Assembly
If DX > 900mm Then
U_Wide<bool> := True
End If
```

Inside `NewObj.Prop = ...` the line belongs to the new object, so there `:DX` IS the cabinet's width (`09-patterns.md`, conventions). [help]

## Group 3. Units

### 10. A bare number on a measurement

```ucsm-bad
For Each DOR Part
U_G<meas> = 3
```

Happens: the number is read in the active unit system (inches or mm), so the same script gives 3 in or 3 mm on different computers. The linter hints `m-meas-no-unit`. [help]

```ucsm
;Pinned to millimetres
For Each DOR Part
If U_G == null Then
U_G<meas> = 3mm
End If
```

### 11. Millimetre literals in JS

```ucsjs-bad
_this.DY = 720;
```

Happens: the JS API is in inches, so this is 720 inches. The linter hints `js-mm-literal`. [help]

```ucsjs
// Millimetres converted to inches
_this.DY = Imperial(720);
```

### 12. `Imperial()` in UCS:M and `Imp()` in JS

```ucsm-bad
For Each DOR Part
DY -= Imperial(3)
```

Happens: `Imperial` is the JS name; UCS:M names the function `Imp` (millimetres to inches, `Imp(3)`), or you write `3mm`. The linter reports `m-foreign-syntax`. [help]

```ucsm
;Millimetres with a unit suffix
For Each DOR Part
DY -= 3mm
```

In JS the function is `Imperial(mm)`; `Imp` is not defined there. The linter reports `js-ucs-m-syntax` for `Imp(` in JS. [help]

---

## Group 4. The build cycle

### 13. Pre-Build on a script that changes parts

```ucsm-bad
;Marked Pre-Build in the UCS list
For Each DOR Part
DY -= 3mm
```

Happens: Pre-Build runs before the generator has built the parts, so the door does not exist yet and the change is lost or applied to the wrong object. The help allows Pre-Build only for construction parameters. The linter cannot see the checkbox. [help]

```ucsm
;Pre-Build is for construction parameters only
For Each CAB Assembly
If U_NoBack == 1 Then
BKTYPE = 5
End If
```

### 14. A hidden style-0 value that is expected to persist

```ucsm-bad
For Each CAB Assembly
If U_Memo == null Then
U_Memo<text> = 'typed by user'
U_Memo<style> = 0
End If
```

Happens: UCS-generated macro parameters that are not an Attribute, Note, System or Catalog value are deleted before each run. A style-0 value is probably recreated every time and loses what was typed. [analysis]

```ucsm
;An Attribute survives the rebuild
For Each CAB Assembly
If U_Memo == null Then
U_Memo<text> = 'typed by user'
U_Memo<style> = 1
U_Memo<desc> = 'Memo'
End If
```

---

## Group 5. Attributes

### 15. `+=` on a value that survives the rebuild

On a regenerated part, `DY -= 3mm` starts from the generated value every build, so it is repeatable. An Attribute on the cabinet survives, so `+=` on it adds again on every build. [analysis]

```ucsm-bad
For Each CAB Assembly
If U_Extra == null Then
U_Extra<meas> = 0mm
U_Extra<style> = 1
End If
U_Extra += 2mm
```

Happens: `U_Extra` grows by 2 mm each build. The linter does not catch it. [analysis]

```ucsm
;Assigns an absolute value, so a rebuild gives the same result
For Each CAB Assembly
If U_Extra == null Then
U_Extra<meas> = 0mm
U_Extra<style> = 1
End If
U_Total<meas> := U_Extra + 2mm
```

### 16. No guard

```ucsm-bad
For Each CAB Assembly
U_Fit<int> = '<lst> Standard=1|Tight=2'
U_Fit<style> = 1
```

Happens: every build resets the user's choice to the first item. The linter hints `m-attr-no-guard`. [help]

```ucsm
;Created once
For Each CAB Assembly
If U_Fit == null Then
U_Fit<int> = '<lst> Standard=1|Tight=2'
U_Fit<style> = 1
U_Fit<desc> = 'Door fit'
End If
```

### 17. `=` where `:=` is meant

`=` stores an equation that follows later changes. `:=` computes the value now and stores the result. [help]

```ucsm-bad
For Each DOR Part
U_Orig<meas> = DY
DY -= 3mm
```

Happens: `U_Orig` is an equation reading `DY`, so it follows the trimmed height and is never the original. The linter does not catch it. [help]

```ucsm
;Freezes the original height before trimming
For Each DOR Part
U_Orig<meas> := DY
DY -= 3mm
```

### 18. A `<style>` value that does not exist

`<style>` is 0 (Value, not prompted), 1 (Attribute) or 2 (Note). [help]

```ucsm-bad
For Each CAB Assembly
If U_Memo == null Then
U_Memo<text> = 'x'
U_Memo<style> = 'attribute'
End If
```

Happens: the style is not a recognised value. The linter does not catch it. [help]

```ucsm
;Style 1 is Attribute
For Each CAB Assembly
If U_Memo == null Then
U_Memo<text> = 'x'
U_Memo<style> = 1
End If
```

### 19. The wanted default is not first in the list

```ucsm-bad
For Each CAB Assembly
If U_Fit == null Then
U_Fit<int> = '<lst> Tight=2|Standard=1'
U_Fit<style> = 1
End If
```

Happens: the first choice is the default, so new cabinets get Tight when the shop wants Standard. [help]

```ucsm
;The default choice comes first
For Each CAB Assembly
If U_Fit == null Then
U_Fit<int> = '<lst> Standard=1|Tight=2'
U_Fit<style> = 1
End If
```

## Group 6. Ordering between scripts

### 20. The reader above the creator

A part script reads `Cab.U_HoleKit`, but the cabinet script that creates it is lower in the list. On the first build of a new cabinet the part script reads a missing value; later builds work because the attribute then exists. [help]

```ucsm-bad
;List position 1: part script reads before the question exists
For Each LU Part
If Cab.U_HoleKit == 1 Then
QTY = 0
End If
```

Happens: no error appears, which hides the problem; the first build misses the holes. The linter does not catch it. [analysis]

Fix: move the creating script above the reader with Up and Down, or create the attribute by menu so it always exists (`08-menus.md` section 2.5). [help]

## Group 7. UCS:JS specifics

### 21. `For Each` in a JS script

```ucsjs-bad
For Each DOR Part
DY = 1
```

Happens: `For Each` is UCS:M. The linter reports error `js-ucs-m-syntax`. A JS UCS has no `For Each`; the target is chosen in **Add Apply Conditions**, and the script sees it as `_this`. [help]

```ucsjs
// The target object is _this; the Apply Conditions name part DOR
_this.DY = _this.DY - Imperial(1);
```

### 22. Treating a .NET list as an array

```ucsjs-bad
var kids = _this.GetChildren();
for (var i = 0; i < kids.length; i++) {
    kids[i].VISIBLE = true;
}
```

Happens: `.length` is undefined, so the loop silently runs zero times. The linter hints `js-net-list`. [probed]

```ucsjs
// .NET lists use Count and Item(i)
var kids = _this.GetChildren();
for (var i = 0; i < kids.Count; i++) {
    kids.Item(i).VISIBLE = true;
}
```

### 23. Arbitrary properties

```ucsjs-bad
_this.MyValue = 3;
```

Happens: parameters are not properties. The linter warns `js-unknown-member`. [help]

```ucsjs
// Parameters go through SetParameter and GetParameterValue
_this.SetParameter('U_MyValue', 3, VAL_INTEGER);
var v = _this.GetParameterValue('U_MyValue');
```

### 24. Wrong case

```ucsjs-bad
_this.dy = Imperial(3);
_this.getparametervalue('U_A');
```

Happens: JS member names are case-sensitive, so these do nothing or throw. The linter warns `js-wrong-case` twice. [help]

```ucsjs
// Exact member case
_this.DY = Imperial(3);
var a = _this.GetParameterValue('U_A');
```

### 25. `AddCAD` without `RemoveCAD`

```ucsjs-bad
_cab.AddCAD(AXIS_XY, label);
```

Happens: on a top-level assembly dynamic CAD is permanent and is added again on every build. The linter hints `js-addcad-no-removecad`. [help]

```ucsjs
// Remove first, then add
_cab.RemoveCAD(AXIS_XY);
var label = _cvSystem.CreateObject('cvTextBox');
if (label == null) return;
label.SetBySize(0, 0, _cab.DX, Imperial(40));
label.Text = 'Cabinet';
_cab.AddCAD(AXIS_XY, label);
```

### 26. No null check after a lookup

`GetParameterValue` returns null for a missing parameter, `QueryID` returns 0 for a missing name, `CreateChild` and `FindAssembly` can return null. [help]

```ucsjs-bad
var wanted = _this.QueryID(ID_PULLSCHEDULE, 'Example Pull Schedule');
var current = _this.Evaluate('Cab.Face.DOR_OPEN.DOR.PULL._M:SchedID');
if (current == wanted) {
    _this.QTY = 0;
}
```

Happens: if the name is wrong, `wanted` is 0 and every door whose schedule reads 0 is deleted. The linter does not catch it. [help]

```ucsjs
// A failed lookup stops the script
var wanted = _this.QueryID(ID_PULLSCHEDULE, 'Example Pull Schedule');
if (!wanted) return;
var current = _this.Evaluate('Cab.Face.DOR_OPEN.DOR.PULL._M:SchedID');
if (current == wanted) {
    _this.QTY = 0;
}
```

### 27. Door and counter-top side constants

The help spells them two ways (`DOORSIDE_` and `DOOR_SIDE_`, `TOPSIDE_` and `TOP_SIDE_`). The linter does not know either spelling and does not flag an invalid one (miss). Pass the number, or use `ASM_SIDE_*`. [open]

## Group 8. Installing

### 28. The wrong UCS type

A script that only reads and sets values is a Modify script. A script that creates new parts is an Add script. In the shop's package, type 1 is Add and 2 is Modify; no Delete-type script exists in the 404 scripts read, and what the Delete type changes is `[open]`. Pick the type the Wizard offers for the target and do not switch types to "fix" a script. [shop][open]

### 29. Forgetting Enabled

A new UCS can be saved switched off. Nothing is built from it until **Enabled** is ticked. All 21 JS rows in one shop's database are switched off, so a script that "does nothing" may simply be off. [shop]

### 30. Forgetting the menu parameter

A script that reads `Cab.U_NoPulls` finds nothing if the Boolean was never created by menu or by a UCS. Either create it in the script (pattern 1 in `09-patterns.md`) or add the Parameters row (`08-menus.md` section 2.5, template 9.2). The linter cannot know. [help]

### 31. Expecting existing cabinets to change

A saved UCS does nothing to a cabinet until it is rebuilt. Every open builds each cabinet twice, and **Update Job** reapplies menu parameters (`08-menus.md` section 3). A Pre-Build change needs the rebuild too. [analysis][help]

## Before you answer

1. Every script starts with a comment line (`;` for UCS:M, `//` for UCS:JS).
2. UCS:M: `End If`, `;` comments, single quotes, `!=` and `and`, one `For Each`.
3. UCS:JS: no `For Each`, `Count` and `Item(i)`, `GetParameterValue` and `SetParameter`, exact case, `RemoveCAD` before `AddCAD`.
4. Every part code, parameter, class and function resolves with `part`, `param`, `tree`, `api`.
5. The target is the board, not the container, where the field belongs to the board (material, banding, cut list: `S_DSLAB`, not `DOR`). Size, position, hinges and pull belong to the container `DOR`.
5a. In a cabinet script no condition reads the cabinet through `:` (pitfall 9a).
6. Units are pinned: `mm` suffix in UCS:M, `Imperial(mm)` in UCS:JS.
7. Every attribute has an `== null` guard and a `<desc>`; the default choice is first.
8. The script gives the same result on a second build.
9. Order is stated: which script creates, which reads.
10. The install steps name the UCS type, the `For Each` line or Apply Conditions, Pre-Build, Enabled, and the menu parameters.
11. `lint` shows 0 errors. Every warning and hint is either fixed or explained under Assumptions; aim for none.
12. Every placeholder name (`U_...`, `Example ...`) is listed under Assumptions.

## Look it up

> **Look it up** (run from any directory)
> - `python tools/ucs.py lint <file> [--lang m|js] [--strict]`
> - `... part <code>`, `... param <name>`, `... tree <node> [--all]`, `... path Cab <code>`
> - `... api <name>` for a UCS:M function or statement, a JS member or a JS constant.
> - Patterns: `09-patterns.md`. Syntax: `04-ucs-m-language.md`. Menus: `08-menus.md`.

## Not known

1. Whether `+=` on the cabinet root accumulates across builds, and whether a bare name or `== null` reads a Job or Room parameter from a part script.
2. Whether `U_Fit == 3` and `U_Fit<val> == '3'` differ.
3. Whether a resized `DOR` resizes its `S_DSLAB`.
4. What the Delete type changes compared with Modify.
5. The runtime's spelling of the door and counter-top side constants.
