# 09 - Patterns: how real UCS scripts are put together (Cabinet Vision 2026)

Audience: an AI agent that turns one cabinetmaker's request into a script plus install steps. Pick the pattern, copy its idiom, rename the `U_` examples, and fill the install template in `08-menus.md` section 9. Background: `04-ucs-m-language.md` (syntax), `08-menus.md` (menus), `10-pitfalls.md` (what goes wrong). Guides 01, 02, 03, 05, 06 give object-tree, parts and JS background; nothing here depends on them.

Tags: `[help]` official help; `[analysis]` worked out by studying real job files and how the program rebuilds them, not stated in the help; `[cv-verified]` confirmed by a test in Cabinet Vision; `[measured]` counted in real job files; `[probed]` observed by calling the API; `[shop]` seen in one working shop's scripts; `[open]` not settled by anything read.

Evidence: the structure comes from 404 non-empty UCS:M scripts (145 database rows and 259 package scripts; the sets overlap) and 21 UCS:JS scripts, all from one working shop. All 21 UCS:JS rows are switched off in that shop's database, so JS idioms are weaker evidence than UCS:M ones. [shop]

## Conventions used by every script below

- Names starting `U_` are examples. Quoted names such as `'Example Pull Schedule'` are placeholders: replace them with names that exist in the user's database, which this kit cannot see, and list them under Assumptions. [help]
- `:` always means "my parent", and which object is "me" depends on the line. In an `If`, a `While` or a plain assignment (`DX -= 3mm`), "me" is the object the script runs on: a bare `DX` is its own width and `:DX` is its PARENT's. In a cabinet script (`For Each CAB Assembly`) the parent is the wall, so test the cabinet's width with `DX` or `Cab.DX`, never `:DX`. [help]
- In `NewObj.Prop = expr` the expression is stored as an equation on the NEW object, so there "me" is the new object: a bare name starts at the new object and walks up the tree, and `:` is the object the script runs on. So `BOARD.DY = :DY` is the running part's `DY`, and `Route.X = :DX - DX` is part width minus the route's own width. [help][shop]
- Build cycle: `Case` is emptied, `Interior*` and `Face*` are rebuilt, UCS-generated parameters that are not preserved are deleted, and macro equations are popped before each UCS run. So `DY -= 5mm` on a part starts from the generated value each time. Attributes and notes survive. [analysis]
- One `For Each` per UCS:M script. UCS:JS has none: the target is set in **Add Apply Conditions**. UCS:JS lengths are inches; write `Imperial(mm)`. [help]
- One shop's cabinet-level UCS:JS rows were entered with object name `*` and guard in code on `_cab.CLASS`; how many objects `*` matches is `[open]`. [shop]

---

## 1. Attribute with a choice list and conditional visibility, created by the script

**When to use.** "I want a Fit drop-down on every cabinet, and the Extra gap field must show only when Fit is Loose." No trip to the Parameters dialog.

**Setup.** Type Modify. `For Each CAB Assembly`. Pre-Build no. Place it before any script that reads these names. JS: **Add Apply Conditions** on the cabinet, guard on `_cab.CLASS`. [shop]

**The idiom.**

```ucsm
;Creates a door-fit choice and shows the extra gap only for the loose fit
For Each CAB Assembly
If U_Fit == null Then
U_Fit<int> = '<lst> Standard=1|Tight=2|Loose=3'
U_Fit<style> = 1
U_Fit<desc> = 'Door fit'
End If
If U_FitGap == null Then
U_FitGap<meas> = 3mm
U_FitGap<style> = 0
U_FitGap<desc> = 'Extra gap for loose fit'
End If
If U_Fit<val> == '3' Then
U_FitGap<style> = 1
Else
U_FitGap<style> = 0
End If
```

```ucsjs
// Creates a door-fit choice list and shows the extra gap only for the loose fit
if (!_cab.HasParameter('U_Fit')) {
    _cab.CreateChoiceList('U_Fit', 'Standard=1|Tight=2|Loose=3', VAL_INTEGER);
    _cab.ModifyParameter('U_Fit', PARMOD_DESC, 'Door fit');
    _cab.ModifyParameter('U_Fit', PARMOD_STYLE, PARSTYLE_ATTRIBUTE);
}
if (!_cab.HasParameter('U_FitGap')) {
    _cab.SetParameter('U_FitGap', Imperial(3), VAL_MEASUREMENT);
    _cab.ModifyParameter('U_FitGap', PARMOD_DESC, 'Extra gap for loose fit');
}
var fit = _cab.GetParameterValue('U_Fit');
if (fit == 3) {
    _cab.ModifyParameter('U_FitGap', PARMOD_STYLE, PARSTYLE_ATTRIBUTE);
} else {
    _cab.ModifyParameter('U_FitGap', PARMOD_STYLE, PARSTYLE_DEFAULT);
}
```

**Why it is written this way.**
- The `== null` guard creates each question once. Without it every build overwrites the user's answer with the default. [help]
- A list is the string `'<lst> prompt=value|prompt=value'`; the first choice is the default. [help]
- `<style> = 1` makes an Attribute (prompted, shown with the `<desc>` text); `0` is a plain Value that is not prompted. [help]
- The final `If/Else` runs on every build, so visibility follows the answer from the next build on. Whether the field appears at once, without a rebuild, is `[open]`.

**Menu steps it needs.** None: the script creates the question itself. The question exists only after the script has run on that cabinet (`08-menus.md` section 4).

**Variations.**
- One list that switches whole groups of attributes between style 1 (shown) and style 2 (Note) by comparing it to `'1'`, `'2'`, and so on. [shop]

---

## 2. A Job / Room / Cabinet-level switch made by menu and read by a script

**When to use.** "One setting for the whole job (or room) that every cabinet follows, for example shallower shelves."

**Setup.** Type Modify. `For Each AS Part`. Pre-Build no. Any order, because it only reads. JS: Apply Conditions on part `AS`.

**The idiom.**

```ucsm
;Makes adjustable shelves 10 mm shallower when the menu switch U_ShelfSetback is 1
For Each AS Part
If U_ShelfSetback == 1 Then
DX -= 10mm
End If
```

```ucsjs
// Makes adjustable shelves 10 mm shallower when the menu switch U_ShelfSetback is 1
var sw = _this.GetParameterValue('U_ShelfSetback');
if (sw == null) return;
if (sw == 1) {
    _this.DX = _this.DX - Imperial(10);
}
```

**Why it is written this way.**
- A shelf's `DX` is its front-to-back depth and `DY` its width across the opening (`03-parts-catalog.md` section 5.3). [analysis]
- A bare name is looked up on the part, then its parents. [help]
- **`[open]`:** whether an `If` condition in a script reaches a Job or Room parameter from a cabinet or part script is not settled by anything read. The Cabinet class is the only level whose read is documented (`08-menus.md` section 2.5). [open]
- So make "0 or missing" mean "do nothing" (list `Off=0|On=1`). A wrong guess then fails safe.
- JS: `GetParameterValue(name)` searches up the tree unless the second argument is `true`; whether the script runtime exposes the Job and Room is `[open]`. [help]

**Menu steps it needs.** One row in **Utilities > Parameters**: Prompt `Shelf setback`, Parameter `U_ShelfSetback` (example), Type Integer, Style Attribute, Value `<lst>Off=0|On=1`, Class **Job**, **Room** or **Cabinets**. Steps: `08-menus.md` sections 2.3 to 2.5 and the template in 9.2. Existing jobs need **Update Job** (08 section 3).

**Variations.**
- Prove the read before trusting it with a one-off probe on a test cabinet. If the cabinet's Notes tab shows 0 while the Job or Room value is 1, move the switch to the Cabinet class. Switch the probe off afterwards. The linter's `m-attr-no-guard` hint is expected here: the probe must refresh on every build.

```ucsm
;PROBE, switch off after use: shows in a Note what the cabinet reads for U_ShelfSetback
For Each CAB Assembly
U_Probe<text> := 'Switch reads {U_ShelfSetback}'
U_Probe<style> = 2
U_Probe<desc> = 'Probe'
```

- A switch that also adds a part (pattern 6) is one script: Type Add, with the switch test wrapped around the `Dim`.


---

## 3. Schedule- or material-driven behaviour

**When to use.** "If the door uses this pull schedule and this door style, add the pull" or "use the thickness of the material".

**Setup.** Type Modify. `For Each DOR Part` (drawer fronts: `DWR`). Pre-Build no. JS: Apply Conditions on part `DOR`. `DOR` is the door container; its board is `S_DSLAB`, which carries material and banding. [measured]

**The idiom.**

```ucsm
;Adds a pull to doors of one door style when the cabinet uses one pull schedule
For Each DOR Part
If _STYLEID == DoorStyleID('Example Door Style') Then
If Cab.Face.DOR_OPEN.DOR.PULL._M:SchedID == PullScheduleID('Example Pull Schedule') Then
Dim HANDLE As New Pull
HANDLE.Visible = True
HANDLE.MatID = MaterialID('Example Round Pull')
HANDLE.NAME = 'Example pull'
HANDLE.X = :DX / 2
HANDLE.Y = :DY - 80mm
HANDLE.Z = 0
End If
End If
```

```ucsjs
// Adds a pull to doors of one pull schedule (Apply Conditions: part DOR)
var wanted = _this.QueryID(ID_PULLSCHEDULE, 'Example Pull Schedule');
if (!wanted) return;
var current = _this.Evaluate('Cab.Face.DOR_OPEN.DOR.PULL._M:SchedID');
if (current != wanted) return;
var handle = _this.CreateChild(OBJ_PULL, 'HANDLE', 'Example pull');
if (!handle) return;
handle.SetMaterial('Example Round Pull');
handle.VISIBLE = true;
handle.X = _this.DX / 2;
handle.Y = _this.DY - Imperial(80);
handle.Z = 0;
```

**Why it is written this way.**
- `MaterialID('name')`, `PullScheduleID('name')` and `DoorStyleID('name')` take the NAME in single quotes and give the database ID. In the shop's scripts `PullScheduleID` appears in 17 of 145 database scripts and `MaterialID` in 21; `DoorStyleID` only in 7 of 259 package scripts. [shop]
- `_M:SchedID` is the schedule ID of the part's material. The pull path is `Cab.Face.DOR_OPEN.DOR.PULL`; for drawer fronts it is `Cab.Face.DWR_OPEN.DBOX.DWR.PULLD`. [shop]
- A drawer pull `PULLD` sits under the drawer front `DWR` in 36 real placements and under the drawer-box bottom `BBT` in 25. A `For Each PULLD` script therefore tests its parent first: `If :NAME == 'DWR' Then`. [measured]
- JS `QueryID` returns 0 when the name is not found. The `if (!wanted) return;` guard stops a failed lookup from matching every door. [help]

**Menu steps it needs.** None. The schedule, material and door style must already exist in their managers (`08-menus.md` section 6.4). [help]

**Variations.**
- Skip doors of another schedule with `!=` joined by `and`; in JS compare `_this.GetParameterValue('_STYLEID')` with `_this.Evaluate("DoorStyleID('Example Door Style')")`. [shop]

---

## 4. Add hardware

**When to use.** "Add a marker, hook or pull to every cabinet that has the switch on."

**Setup.** Type Add or Modify (which one matters is `[open]`). `For Each CAB Assembly`. Pre-Build no. JS: Apply Conditions on the cabinet.

**The idiom.**

```ucsm
;Adds a visible hardware marker at the centre of the cabinet front when the switch is on
For Each CAB Assembly
If U_Marker == null Then
U_Marker<bool> = False
U_Marker<style> = 1
U_Marker<desc> = 'Add marker'
End If
If U_Marker == 1 Then
Dim MARK As New Hardware
MARK.Visible = True
MARK.MatID = MaterialID('Example Marker')
MARK.NAME = 'Example marker'
MARK.X = :DX / 2
MARK.Y = :DY / 2
MARK.Z = :DZ
End If
```

```ucsjs
// Adds a visible hardware marker at the centre of the cabinet front when the switch is on
if (!_cab.HasParameter('U_Marker')) {
    _cab.SetParameter('U_Marker', 0, VAL_BOOL);
    _cab.ModifyParameter('U_Marker', PARMOD_DESC, 'Add marker');
    _cab.ModifyParameter('U_Marker', PARMOD_STYLE, PARSTYLE_ATTRIBUTE);
}
if (_cab.GetParameterValue('U_Marker') == 1) {
    var mark = _cab.CreateChild(OBJ_HARDWARE, 'MARK', 'Example marker');
    if (!mark) return;
    mark.SetMaterial('Example Marker');
    mark.VISIBLE = true;
    mark.X = _cab.DX / 2;
    mark.Y = _cab.DY / 2;
    mark.Z = _cab.DZ;
}
```

**Why it is written this way.**
- Hardware, Pull, Hinge, HingePlate and Guide all need a material; the material carries the 3D model. [help]
- The cabinet's origin is its bottom, back, left corner and Z grows forward, out of the wall, so `Z = :DZ` is the front (`03-parts-catalog.md` section 5.1). [help]
- The help says Hardware must be used with connectors; one shop creates it freely in Part and Assembly scripts (22 of 145 database scripts) with no connection. Whether Hardware without connectors is valid in all builds is `[open]`. [help][shop]
- `OBJ_HARDWARE` and `OBJ_PULL` have no numeric value in the API data; always use the name. [probed]

**Menu steps it needs.** None. The material must exist.

**Variations.**
- Hinges and hinge plates use `Dim X As New Hinge` and `Dim X As New HingePlate`; for a pull by schedule see pattern 3. [shop]

---

## 5. Add an operation: route, hole, dado, line bore

**When to use.** "Add a pocket on the back of the door", "drill a row of 5 mm holes", "cut a groove".

**Setup.** Type Modify. `For Each DOR Part` (route) or `For Each LU Part` (holes and groove). Pre-Build no. Place it after the script that creates its switch. JS: Apply Conditions on the part.

**The idiom.**

```ucsm
;Adds a rectangular pocket route to the back of doors, inset 80 mm from every edge
For Each DOR Part
Public ToolNo<int> = 1 ;Tool number in the tool database
If U_Pocket == null Then
U_Pocket<bool> = False
U_Pocket<style> = 1
U_Pocket<desc> = 'Add back pocket'
End If
If U_Pocket == 1 Then
Dim POCKET As New Route
POCKET.Visible = True
POCKET._FACEWP = 2
POCKET._POCKET = 1
POCKET.X = 80mm
POCKET.Y = 80mm
POCKET.Z = 0
POCKET.DX = :DX - 160mm
POCKET.DY = :DY - 160mm
POCKET.DZ = 6mm
POCKET.TOOLID = ToolNo
End If
```

```ucsm
;Adds a line bore and a dado to unfinished left ends
For Each LU Part
Public PinD<meas> = 5mm ;Pin hole diameter
Dim PINS As New Linebore
PINS.Visible = True
PINS._FACEWP = 1
PINS.REPT = 3
PINS.SPCNG = 32mm
PINS.DX = PinD
PINS.DY = PinD
PINS.DZ = 12mm
PINS.X = 37mm
PINS.Y = 100mm
PINS.Z = 0
PINS.S_OP = 1
Dim GROOVE As New Dado
GROOVE.Visible = True
GROOVE.NAME = 'Back groove'
GROOVE._FACEWP = 2
GROOVE.X = 10mm
GROOVE.Y = 0
GROOVE.Z = 0
GROOVE.DX = 10mm
GROOVE.DY = :DY
GROOVE.DZ = 8mm
```

```ucsjs
// Adds a back pocket route to a door (Apply Conditions: part DOR)
var route = _this.CreateChild(OBJ_ROUTE, 'POCKET', 'Back pocket');
if (!route) return;
route.VISIBLE = 1;
route.X = Imperial(80);
route.Y = Imperial(80);
route.Z = 0;
route.DX = _this.DX - Imperial(160);
route.DY = _this.DY - Imperial(160);
route.DZ = Imperial(6);
route.SetParameter('_FACEWP', 2, VAL_INTEGER);
route.SetParameter('_POCKET', 1, VAL_INTEGER);
route.SetParameter('TOOLID', 1, VAL_INTEGER);
```

**Why it is written this way.**
- `_FACEWP` picks the work plane: 1 Face, 2 Back, 3 Bottom, 4 Right, 5 Top, 6 Left. [help]
- `Z = 0` is the surface and `DZ` the depth. `_POCKET = 1` clears the area. `TOOLID` is a tool-database ID, so it is a `Public` value the user can edit; `Public` lines go right after `For Each`. [help]
- `DX = DY` is the diameter of a Hole or Linebore. `REPT` is the number of holes and `SPCNG` the spacing. Hole is rare in the shop's scripts (3 of 145 database scripts), Linebore 2 of 145, Dado 5, Route 18. [help][shop]
- `S_OP`, `_MATCH` and `_NORM` link an operation to the one it mates with; their exact meaning is `[open]`. [shop]
- JS: `CreateChild(OBJ_ROUTE, name, description)`, set the basic properties, then `SetParameter('_FACEWP', n, VAL_INTEGER)`; always test for null. [shop]

**Menu steps it needs.** None (the script creates `U_Pocket`). Ask the user for the real tool number.

**Variations.**
- Master dados use `Dim X As New MDadoEx` or `DadoEx`. `POCKET.QTY = 0` switches an operation off without removing the code. [shop]

---

## 6. Add a part

**When to use.** "Add a cover strip along the front of base cabinets."

**Setup.** Type Add. `For Each CAB Assembly`. Pre-Build no (the help forbids it for scripts that add parts). Place it after the script that creates its switch. JS: Apply Conditions on the cabinet.

**The idiom.**

```ucsm
;Adds a cover strip along the front top edge of base cabinets when U_Strip is on
For Each CAB Assembly
If Cab.CLASS == 1 Then
If U_Strip == null Then
U_Strip<bool> = False
U_Strip<style> = 1
U_Strip<desc> = 'Add cover strip'
End If
If U_Strip == 1 Then
Dim STRIP As New Part
STRIP.Visible = True
STRIP.NAME = 'Cover strip'
STRIP.MatID = MaterialID('Example Board')
STRIP.X = 0
STRIP.Y = :DY - 18mm
STRIP.Z = :DZ - 50mm
STRIP.DX = :DX
STRIP.DY = 18mm
STRIP.DZ = 50mm
End If
End If
```

```ucsjs
// Adds a cover strip along the front top edge of base cabinets (Apply Conditions: cabinet)
if (_cab.CLASS != ASM_CLASS_BASE) return;
var strip = _cab.CreateChild(OBJ_PART, 'STRIP', 'Cover strip');
if (!strip) return;
strip.SetMaterial('Example Board');
strip.VISIBLE = true;
strip.X = 0;
strip.Y = _cab.DY - Imperial(18);
strip.Z = _cab.DZ - Imperial(50);
strip.DX = _cab.DX;
strip.DY = Imperial(18);
strip.DZ = Imperial(50);
```

**Why it is written this way.**
- `CLASS` is a query-only cabinet parameter: 1 = Base, 2 = Upper, 3 = Tall, 4 = Vanity, and so on. In JS compare `_cab.CLASS` with `ASM_CLASS_*`. In UCS:M both forms work: the name, `Cab.Class == ASM_CLASS_BASE` (what the UCS wizard writes), or the number, `Cab.CLASS == 1` (what most working scripts use). [help][shop]
- Position is in the cabinet's frame: origin bottom, back, left; X right, Y up, Z forward. The front is at `Z = :DZ`, so a strip 50 mm deep that ends at the front starts at `:DZ - 50mm` (`03-parts-catalog.md` section 5.1). [help]
- The strip is left unrotated, so its `DX`, `DY`, `DZ` lie along the cabinet's X, Y, Z. A catalog board is normally built flat and rotated into place (03 section 5.2); which of the strip's dimensions the cut list then calls length, width and thickness needs a test cabinet. [open]
- One shop makes the part name a variable (`Dim {Sty} As New Part`, with the name coming from a list choice) in at least one script. [shop]

**Menu steps it needs.** None.

**Variations.**
- Banding is `STRIP.BAND = 'DDDD'`; the letters are in the help's `BAND` entry. [help]
- Material: working scripts give a new object its material as a database ID number (most common), as `MaterialID('name')`, or by copying a carcass board's material with a path such as `STRIP.MatID = Cab.Case.LU._M:MATID`. The kit cannot see the user's material names, so a name is always a placeholder to list under Assumptions; what a failed `MaterialID` lookup does is `[open]`. [shop]

---

## 7. Resize or move a part

**When to use.** "Take 3 mm off the bottom of every door."

**Setup.** Type Modify. `For Each DOR Part`. Pre-Build no. Place it after scripts that set the values it reads. JS: Apply Conditions on part `DOR`.

**The idiom.**

```ucsm
;Trims a public amount off the bottom of every door
For Each DOR Part
Public Trim<meas> = 3mm ;Amount cut from the bottom edge
DY -= Trim
Y += Trim
```

```ucsjs
// Trims 3 mm off the bottom of every door (Apply Conditions: part DOR)
var trim = Imperial(3);
_this.DY = _this.DY - trim;
_this.Y = _this.Y + trim;
```

**Why it is written this way.**
- `DY` is the height and `Y` the bottom edge, both relative to the parent: to shorten from the bottom, reduce `DY` and raise `Y` by the same amount. [help]
- `-=` and `+=` start from the regenerated value every build, so they do not pile up on parts. [analysis]
- `DOR` and its board `S_DSLAB` both carry `DX DY DZ`. Whether the board follows a resized `DOR` is `[open]`; the shop resizes `DOR` itself. [shop]

**Menu steps it needs.** None. `Public` values are edited in the UCS list (`08-menus.md` section 6).

**Variations.**
- Freeze a value before changing it, so later lines read the original: `U_Orig<meas> := DY`. [shop]

---

## 8. Delete a part or an operation

**When to use.** "Remove the pull when the cabinet has no-pulls on", "no shelf-pin bores on this cabinet".

**Setup.** Type Modify (no Delete-type script exists in the 404 scripts; what the Delete type changes is `[open]`). `For Each PULL Part` or `For Each LFVBORE|LRVBORE Operation`. Pre-Build no. JS: Apply Conditions on the object.

**The idiom.**

```ucsm
;Removes the pull from every door when the cabinet attribute U_NoPulls is on
For Each PULL Part
If Cab.U_NoPulls == 1 Then
QTY = 0
End If
```

```ucsjs
// Removes the pull when the cabinet attribute U_NoPulls is on (Apply Conditions: part PULL)
if (_cab.GetParameterValue('U_NoPulls') == 1) {
    _this.QTY = 0;
}
```

**Why it is written this way.**
- `QTY = 0` removes the object the script runs on, or one it created with `Dim`. The help lists it as the way to delete an object (`api Delete`). [help][shop]
- Working scripts target pulls both as `For Each PULL Part` and as `For Each PULL Pull`; whether the two differ is `[open]`. [shop]
- `Delete U_X` deletes a PARAMETER, never a part. [help]
- The script runs again on the regenerated part, so the removal repeats on every build. [analysis]
- The condition reads the cabinet with `Cab.` because a script changes only its own object. [shop]
- One shop's JS also removes a child with `FindAssembly(name).Remove()`; `Remove` is not in the API data of this kit. [shop][open]

**Menu steps it needs.** A Cabinet-class Boolean, for example `U_NoPulls` (Prompt `No pulls`, Type Boolean, Class **Cabinets**, Style Attribute, Value `0`): `08-menus.md` section 2.5 and template 9.2. Or create it in the script as in pattern 1.

**Variations.**
- Keep the part but hide it with `Visible = False`; no `Else` branch is needed, because the part returns on the next build. [help]

---

## 9. Counters and built names with `{}`; `While ... Do`

**When to use.** "N hooks evenly spaced, N is a question."

**Setup.** Type Modify. `For Each AS Part`. Pre-Build no. JS: ordinary `for` loops.

**The idiom.**

```ucsm
;Adds a row of evenly spaced hooks along the front of adjustable shelves
For Each AS Part
If U_Hooks == null Then
U_Hooks<int> = 3
U_Hooks<style> = 1
U_Hooks<desc> = 'Number of hooks'
End If
_N<int> = 1
While _N <= U_Hooks Do
Dim HOOK{_N} As New Hardware
HOOK{_N}.Visible = True
HOOK{_N}.MatID = MaterialID('Example Hook')
HOOK{_N}.NAME = 'Hook {_N}'
HOOK{_N}.X = :DX - 40mm
HOOK{_N}.Y = :DY * {_N} / (U_Hooks + 1)
HOOK{_N}.Z = 0
_N<int> += 1
End While
```

```ucsjs
// Adds a row of evenly spaced hooks along the front of adjustable shelves (Apply Conditions: part AS)
var count = _this.GetParameterValue('U_Hooks');
if (count == null) return;
for (var n = 1; n <= count; n++) {
    var hook = _this.CreateChild(OBJ_HARDWARE, 'HOOK' + n, 'Hook ' + n);
    if (!hook) break;
    hook.SetMaterial('Example Hook');
    hook.VISIBLE = true;
    hook.X = _this.DX - Imperial(40);
    hook.Y = _this.DY * n / (count + 1);
    hook.Z = 0;
}
```

**Why it is written this way.**
- `While <condition> Do` ... `End While`. The counter is a parameter (`_N<int>`), set with `=` at the start of every run and stepped with `+=`. [help][shop]
- `{_N}` is replaced by the counter's current value as text BEFORE the line is evaluated. In `Y = :DY * {_N} / ...` it freezes that pass's number. With a bare `_N` the equation could be re-evaluated later with the final counter and every hook would land in the same place. [help][shop]
- A shelf's `DY` is its width across the opening and `DX` its depth, and on the shelf `X = 0` is the back edge and `X = DX` the front edge (`03-parts-catalog.md` section 5.3). So the hooks are spread along `Y` and sit 40 mm behind the front edge at `X = :DX - 40mm`. Check one shelf. [analysis][help]
- A loop whose condition never becomes false hangs the build; no iteration limit is documented. [open]

**Menu steps it needs.** None. For a count at Job level use pattern 2.

**Variations.**
- Freeze with `:=` instead of `{}`: `HOOK{_N}.Y := :DY * _N / (U_Hooks + 1)`. [shop]

---

## 10. A series of scripts that depend on each other; ordering; Divider rows; Public variables

**When to use.** "Two scripts: the cabinet question, then the holes in the left end."

**Setup.** One UCS per target. The question script (cabinet) sits above the scripts that read it. A Divider row groups the series, and names carry `n/N`. [shop]

**The idiom.**

```ucsm
;Hole kit 1/2 - cabinet question
For Each CAB Assembly
If U_HoleKit == null Then
U_HoleKit<bool> = False
U_HoleKit<style> = 1
U_HoleKit<desc> = 'Add hole kit to left end'
End If
If U_HoleKit == 1 Then
If U_HoleInset == null Then
U_HoleInset<meas> = 37mm
U_HoleInset<style> = 1
U_HoleInset<desc> = 'Hole inset from front'
End If
Else
If U_HoleInset != null Then
Delete U_HoleInset
End If
End If
```

```ucsm
;Hole kit 2/2 - holes in the left end
For Each LU Part
Public HoleD<meas> = 8mm ;Hole diameter
If Cab.U_HoleKit == 1 Then
Dim KITHOLE As New Hole
KITHOLE.Visible = True
KITHOLE._FACEWP = 1
KITHOLE.X = Cab.U_HoleInset
KITHOLE.Y = 100mm
KITHOLE.Z = 0
KITHOLE.DX = HoleD
KITHOLE.DY = HoleD
KITHOLE.DZ = :DZ
KITHOLE.S_OP = 1
End If
```

The Divider row's whole code is one comment line such as `;Hole kit`, with no `For Each`. 23 of 189 database rows are dividers. [shop]

**Why it is written this way.**
- UCSs run in list order and the order is set with Up and Down. Database ids are not the order. [help][shop]
- A script that reads an attribute must sit below the script that creates it, or the first build of a new cabinet reads a missing value. Reading with `Cab.` in the part script is the link. [help]
- The cabinet attribute survives rebuilds, so later builds do not depend on order; only the first build does. [analysis]
- `Public` is UCS:M only, on its own line right after `For Each`, with `;description`. Once the user edits it in the list, the stored value wins over the code. UCS:JS has no `Public` line. [help][shop]
- Whether two UCS:M scripts may declare the same `Public` name is `[open]`.

**Menu steps it needs.** None. Create rows top to bottom (`08-menus.md` section 9, install template), and name which script each follows.

**Variations.**
- JS twin: `_cab.GetParameterValue('U_HoleKit')`, then pattern 5's `CreateChild(OBJ_HOLE, ...)`.

---

## 11. CAD annotation in JS (AddCAD / RemoveCAD)

**When to use.** "Print the cabinet width under each cabinet on the elevation."

**Setup.** UCS:JS only. Needs the x2D licence. Type Add. **Add Apply Conditions** on the cabinet. Pre-Build no.

**The idiom.**

```ucsjs
// Draws the cabinet width as a text label under each cabinet on the front view
_cab.RemoveCAD(AXIS_XY);
var label = _cvSystem.CreateObject('cvTextBox');
if (label == null) return;
label.SetBySize(0, -Imperial(60), _cab.DX, Imperial(40));
label.Text = _cab.FormatText('{DX}');
label.TextHeight = Imperial(30);
label.TextHAlign = 1;
_cab.AddCAD(AXIS_XY, label);
var line = _cvSystem.CreateObject('cvLine');
if (line == null) return;
line.X1 = 0;
line.Y1 = -Imperial(10);
line.X2 = _cab.DX;
line.Y2 = -Imperial(10);
line.Color = 255;
line.LineType = 1;
_cab.AddCAD(AXIS_XY, line);
```

**Why it is written this way.**
- On a top-level assembly dynamic CAD is permanent. Adding it on every build duplicates it, so `RemoveCAD(axis)` comes FIRST, on the same axis. [help]
- `AddCAD(axis, object)`: `AXIS_XY` front, `AXIS_XZ` top, `AXIS_ZY` side. Objects come from `_cvSystem.CreateObject('cvLine' | 'cvTextBox')` and are in inches. [help]
- `TextHAlign` and `LineType` value meanings are `[open]`; the numbers here are examples to check on a test cabinet.
- One shop sets `_this.SetParameter('_CADSHOW', '3')` beside its CAD; the meaning is `[open]`. [shop]

**Menu steps it needs.** None. The user needs the licence and a view that shows CAD.

**Variations.**
- UCS:M cannot draw CAD: it has no CAD statement. A Note (`<style> = 2`) is the closest M feature. [help]

---

## 12. Shape edit in JS (GetShape / SetShape, side types)

**When to use.** "Notch the front of every fixed shelf", "slope the top of a cabinet".

**Setup.** UCS:JS only. Needs the xShaping licence. Part shapes: Type Modify, Apply Conditions on the part, Pre-Build no. Cabinet shapes: Pre-Build ON. [help]

**The idiom.**

```ucsjs
// Cuts a 25 mm deep notch, 50 mm from each edge, in the front of fixed shelves (Apply Conditions: part FS)
var shape = _this.GetShape();
if (shape == null) return;
var margin = Imperial(50);
var x1 = _this.DX - Imperial(25);
var x2 = _this.DX + Imperial(2);
var cut = _cvSystem.CreateObject('cvShape');
if (cut == null) return;
cut.AddLine(x2, margin, x2, _this.DY - margin);
cut.AddLine(x2, _this.DY - margin, x1, _this.DY - margin);
cut.AddLine(x1, _this.DY - margin, x1, margin);
cut.AddLine(x1, margin, x2, margin);
if (cut.Check(true, false) != 0) return;
shape.Boolean('sub', cut);
_this.SetShape(AXIS_XY, shape);
```

```ucsjs
// Slopes the top of a cabinet down to the right by the attribute U_SlopeDrop (Pre-Build)
if (!_cab.HasParameter('U_SlopeDrop')) return;
var drop = _cab.GetParameterValue('U_SlopeDrop');
if (drop <= 0) return;
var shape = _cvSystem.CreateObject('cvShape');
if (shape == null) return;
shape.AddLine(0, 0, _cab.DX, 0);
shape.AddLine(_cab.DX, 0, _cab.DX, _cab.DY - drop);
shape.AddLine(_cab.DX, _cab.DY - drop, 0, _cab.DY);
shape.AddLine(0, _cab.DY, 0, 0);
shape.SetSideType(2, ASM_SIDE_Top);
if (shape.Check(true, false) != 0) return;
_cab.SetShape(AXIS_XY, shape);
```

**Why it is written this way.**
- Shapes are in inches. `GetShape()` of an unshaped object returns its rectangle. `Boolean('sub' | 'add', other)` combines two shapes. The cutter overshoots the edge so no sliver is left. [help]
- `Check(closed, message)` returns 0 when the outline is valid; stop before `SetShape` otherwise. [help]
- Edges are numbered from 0 in the order added. Call `SetSideType` after all edges are added. [help][shop]
- Use the `ASM_SIDE_*` constants (`ASM_SIDE_Top` = 6). The door and counter-top constant names are spelled two ways in the help (`DOORSIDE_` and `DOOR_SIDE_`, `TOPSIDE_` and `TOP_SIDE_`): pass the number instead. [help][open]
- Top-level shapes are meant for Pre-Build and are more permanent than part shapes. One shop's wall-fit script uses a trigger attribute that it resets to 0 after fitting, so later rebuilds leave the shape alone. [help][shop]
- The cabinet slope depends on a Pre-Build UCS reading `U_SlopeDrop` before any UCS has created it: create the attribute by menu (below). [open]
- UCS:M has no shape statement; a part outline can only be changed in UCS:JS. [help]

**Menu steps it needs.** The slope script: a Cabinet-class Measurement `U_SlopeDrop` (`08-menus.md` section 2.5), and tick **Pre-Build** (08 section 7).

**Variations.**
- Arcs: `AddArc3Pt` (start, a point on the arc, end) and `AddArcRad`. Use `api AddArc3Pt` for the argument list. [help]

---

## 13. Reading the parent, the cabinet and siblings

**When to use.** "Use the opening's width", "the second hinge's position", "the cabinet depth".

**Setup.** Type Modify. `For Each DOR Part`. Pre-Build no. JS: Apply Conditions on part `DOR`.

**The idiom.**

```ucsm
;Records on each door the opening width, the cabinet depth and the second hinge position
For Each DOR Part
U_OpenW<meas> := :DX
U_CabDepth<meas> := Cab.DZ
If HNG@2.Y != null Then
U_Hinge2Y<meas> := HNG@2.Y
End If
```

```ucsjs
// Records on each door the opening width, the cabinet depth and the second hinge position
var opening = _this.GetParent();
if (opening == null) return;
_this.SetParameter('U_OpenW', opening.DX, VAL_MEASUREMENT);
_this.SetParameter('U_CabDepth', _cab.DZ, VAL_MEASUREMENT);
var hinge2 = _this.FindAssembly('HNG@2');
if (hinge2 != null) {
    _this.SetParameter('U_Hinge2Y', hinge2.Y, VAL_MEASUREMENT);
}
var kids = _this.GetChildren();
var pulls = 0;
for (var i = 0; i < kids.Count; i++) {
    if (kids.Item(i).NAME == 'PULL') pulls++;
}
_this.SetParameter('U_PullCount', pulls, VAL_INTEGER);
```

**Why it is written this way.**
- `:` is the parent, `Cab.` the cabinet, `.` goes down, `name@n` is the n-th sibling of that name. [help]
- JS: `GetChildren()` returns a .NET List. Use `.Count` and `.Item(i)`, never `.length`. [probed]
- `FindAssembly(path)` returns null when nothing is found. [help]
- The usual chain from the cabinet to a door is `Cab.Face.DOR_OPEN.DOR` (86% of real placements); `Cab.Case.DOR_OPEN` is the alternative. [measured]
- Whether `HNG@2` is the second hinge in generation order or in position order is `[open]`.
- A script writes only to its own object (or one it created); reading elsewhere and writing here is the normal shape. [shop]

**Menu steps it needs.** None.

**Variations.**
- In UCS:M, a loop over siblings: `While HNG@{_N}.Y != null Do` (pattern 9). [shop]

---

## 14. Pre-Build construction change

**When to use.** "Remove the back from cabinets where the user says so", "leave out the top".

**Setup.** Type Modify. `For Each CAB Assembly`. **Pre-Build ON** (list column, `08-menus.md` section 7). JS: Apply Conditions on the cabinet, Pre-Build ON.

**The idiom.**

```ucsm
;Leaves the back off a cabinet when U_NoBack is on (Pre-Build)
For Each CAB Assembly
If U_NoBack == 1 Then
BKTYPE = 5
End If
```

```ucsjs
// Leaves the back off a cabinet when U_NoBack is on (Pre-Build)
if (_cab.GetParameterValue('U_NoBack') == 1) {
    _cab.SetParameter('BKTYPE', 5, VAL_INTEGER);
}
```

**Why it is written this way.**
- Pre-Build runs the UCS before the cabinet generator builds its parts, so the generator builds from the changed value. [help]
- It is meant only for construction parameters such as `BKTYPE`, `ESHAPL`, `ETL`. Never use it for a script that adds, modifies or deletes parts, or sets `X Y Z DX DY DZ AX AY AZ`. [help]
- `BKTYPE` values: 0 Unfinished, 1 Finished, 3 Clip Back Support, 4 Face, 5 No Back. [help]
- One shop flags 24 of 259 package scripts as Pre-Build, including some that the help warns against. Follow the help and test without Pre-Build first. [shop]
- Deletion marks (`DELBO`, `DELTP`, `DELALL`, `DELCA`, `DELTA`) are set on the cabinet; the engine honours some by presence and some by value. Which is which is `[open]`. [shop][analysis]
- A cabinet-level change is more permanent than a part change [help], while macro equations are popped before each run [analysis]. Switch the question off again on a test cabinet to see which holds. [open]
- The menu parameter must exist before the first Pre-Build run, because no earlier UCS has created it. [open]

**Menu steps it needs.** A Cabinet-class Boolean `U_NoBack` (Prompt `No back`, Class **Cabinets**, Style Attribute, Value `0`): `08-menus.md` section 2.5. When installing, tick Pre-Build (template 9.1).

**Variations.**
- Parent condition from the help sample: `If ::DZ < Imp(.5) Then BKTYPE = 0`. For cabinet and counter-top shapes see pattern 12. [help]

---

## Look it up

> **Look it up** (run from any directory)
> - `python tools/ucs.py lint <file> [--lang m|js] [--strict]` before you answer.
> - `... part <code>`, `... param <name>`, `... tree <node> [--all]`, `... path Cab <code>` for every name.
> - `... api <name>` for a UCS:M function or statement, a JS member (`api Assembly.CreateChild`) or a JS constant (`api ASM_SIDE_Top`).
> - Syntax: `04-ucs-m-language.md`. Menus and install steps: `08-menus.md`. Mistakes: `10-pitfalls.md`.

## Not known

1. Whether a bare name or an `If` condition reads a Job or Room parameter from a part or cabinet script (UCS:M), and whether `GetParameterValue` or `Evaluate` reaches them in UCS:JS. Test with the pattern 2 probe.
2. How **Add Apply Conditions** with `*` expands, and how the `OBJECT` parameter limits it (the parameter list gives 10 = Cabinet, 17 = Part, 18 = Operation).
3. Whether the Add / Modify / Delete type changes what a script may do.
4. Whether `U_Fit == 3` and `U_Fit<val> == '3'` differ.
5. Whether a `<style>` flip is visible at once or only after a rebuild.
6. Whether `+=` accumulates on a cabinet root.
7. Whether a resized `DOR` resizes its `S_DSLAB` board.
8. Whether Hardware works without connectors, and whether a JS `Remove()` on a child exists.
9. The meaning of `_CADSHOW`, and of `S_OP`, `_MATCH`, `_NORM` beyond their use.
10. Whether two UCS:M scripts may declare the same `Public` name.
11. The iteration limit of `While`.
12. The runtime's spelling of the door and counter-top side constants.
13. Whether a fixed shelf (`FS`) and a bottom (`BO`) carry the same rotation as `AS` and `TO`, which decides where their front edge is (`03-parts-catalog.md` section 5.3).
