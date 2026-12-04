# Shapes, machining operations and CAD objects from UCS:JS

> **Read this when...**
> 1. a script must change the outline of a cabinet, door, shelf or counter top (`cvShape`, `SetShape`, `Boolean`);
> 2. a script must add a route, dado, hole, line bore or other machining operation to a part (`CreateChild(OBJ_ROUTE ...)`, `_FACEWP`, `TOOLID`);
> 3. you wonder why an operation cannot be found or created, or where operations come from (stored, projected, hardware-generated);
> 4. a script must draw 2D annotation (lines, text, dimensions, symbols) with `AddCAD` / `RemoveCAD`;
> 5. general API, units, parameters and tree rules are in `05-ucs-js-api.md`; menus in `08-menus.md`; classic `Dim ... As New` in `04-ucs-m-language.md`.

> **Look it up** (run from any folder; `ucs.py` is in this kit's `tools/`):
> `python tools/ucs.py api AddArcRad` (any Shape or CAD member, e.g. `api SetLinear`, `api CAD_LW`, `api AXIS_XY`);
> `python tools/ucs.py param _FACEWP` (also `TOOLID`, `_POCKET`, `_RCUT`, `REPT`, `SPCNG`, `S_OP`);
> `python tools/ucs.py tree ROUTE` / `tree DOR` (which parts carry which operations in real jobs); `python tools/ucs.py lint my.js --lang js`.

Source tags: `[help]` official help 2026; `[probed]` live engine notes; `[shop]` working shop scripts; `[analysis]` / `[cv-verified]` / `[measured]` study of real job files; `[open]` not known. Help first when sources disagree.
Units: every length passed to or read from a shape, operation or CAD object in these examples is **inches** unless a comment says otherwise (`Imperial(mm)` converts millimetres in; see `05` section 3).

---

## 1. Shapes (`cvShape` / `CMShape`)

### 1.1 Requirements and rules

- Using the Shape object needs the **xShaping** multiplier; without it CV shows a message that xShaping is required. [help]
- `_cvSystem.CreateObject('cvShape')` then returns `null`, `GetShape()` returns `null`, and `SetShape()` returns `false`. [help]
- Shop scripts therefore test the created object: `if (!shape) return;`. [shop]
- A UCS that changes the shape of a **top-level** object (cabinet, counter top) should be **Pre-Build**: normally CV runs Pre-Build UCS, then creates the parts, then runs the other UCS, so a non-Pre-Build shape change arrives after the parts were made from the old shape. [help]
- Changes on top-level objects are more permanent than on parts, because parts are rebuilt and reset each build while top-level objects are not; the same holds for added parameters. [help]
- A shape set by a UCS on a part is temporary and regenerated at every UCS run; do not try to edit it later. [help]

### 1.2 The Shape object

Create one with `var shape = _cvSystem.CreateObject('cvShape');`, or get an object's with `_this.GetShape([axis])`. [help]

| Property | Type | Meaning | Src |
|---|---|---|---|
| `Axis` | int | shape axis (`AXIS_XY`, `AXIS_XZ`, `AXIS_ZY`) | [help] |
| `Closed` | bool | the shape is a closed loop | [help] |
| `Count` | int | number of edges | [help] |

| Signature | Returns | Meaning | Example | Src |
|---|---|---|---|---|
| `AddLine(double x1, double y1, double x2, double y2)` | void | line from start to end | `shape.AddLine(5, 9, 5, 6)` | [help] |
| `AddArc3Pt(double x1, double y1, double x2, double y2, double x3, double y3)` | void | arc by start point, a point on the arc, end point | `shape.AddArc3Pt(0, 10, 14, 12, 18, 10)` | [help] |
| `AddArcRad(double x, double y, double radius, double a1, double a2)` | void | arc by **centre** (x, y), radius, start and end angle in **degrees** | `shape.AddArcRad(6, 9, 1, 90, 180)` | [help] |
| `Boolean(string action, cvShape shape)` | void | boolean against a second shape: `'add'` adds it, `'sub'` subtracts it | `shape.Boolean('sub', notch)` | [help] |
| `Check([bool closed][, bool message])` | int, 0 = no error | validity check; `closed` demands one closed loop; `message` (default false) shows a message box | `shape.Check(true, true)` | [help] |
| `GetSideType(int edge)` | int | side type of the zero-based edge (section 1.6) | `shape.GetSideType(2)` | [help] |
| `SetSideType(int edge, int type)` | void | set the side type of a zero-based edge | `shape.SetSideType(2, TOP_SIDE_Splash)` | [help] |
| `Parse(string xml)` | void | load geometry from the XML written by `ToXML` | `shape.Parse(xml)` | [help] |
| `ToXML()` | string | geometry as XML, "the same as is used by CV to transfer geometry to S2M" | `shape.ToXML()` | [help] |
| `Reset()` | void | remove all geometry | `shape.Reset()` | [help] |

- `Check` return values are described as: `Empty` (no geometry), `Not Closed` (closed requested but open), `Too Many` (too many loops), `Geometry` (error locating loops, likely crossed geometry); the numeric codes are not given, so test only `=== 0` / `!== 0`. [help] [open]
- The help's `Boolean` text writes `add` without quotes in one place; pass both as strings. [help]
- `Check` does not detect a self-intersecting polygon, and `Boolean('sub', ...)` then fails silently. [shop]
- The XML is in millimetres, `<template firstid="1" unit="mm"><geometry><entity id="1" type="line2d"><begin><x>0</x><y>0</y></begin><end><x>420.7</x><y>0</y></end></entity> ...`; an omitted coordinate means 0; arcs are `arc3pt` entities with `<begin>`, `<mid>`, `<end>`; entities may carry `<parameters>` (`!MACSID`, `_SIDET`, `_BLDTYPE`) and `reversed="true"`. [probed] [shop]
- A shop script reads `unit="mm"` or `"in"` from the XML before converting; do the same. [shop]
- Pro tip from the help: copy `ToXML()` to the clipboard with `_cvSystem.CopyToClipboard` to inspect it in a text editor. [help]

### 1.3 `AddArcRad`: three sources, one trusted

> **Conflict box (read before writing an arc).**
> - **Help (trusted):** `AddArcRad(double x, double y, double radius, double a1, double a2)`: centre, radius, start and end angle in degrees. All the help's examples agree (`shape.AddArcRad(6, 9, 1, 90, 180)`; rounded-corner pocket `AddArcRad(width-radius, radius, radius, -90, 0)`). [help]
> - **Shop:** a shop script builds an outline from `AddArcRad(29.915122, 21.734356, 7.129628, 226.681063, 270.682123)`, `AddArcRad(0, 0, 30, 33.475069, 180)` and similar: third argument a radius, last two angles in degrees, centre first. This matches the help. [shop]
> - **Probed note:** the API-Bridge notes list `AddArcRad(x1,y1,x2,y2,r)` among signatures "recovered from ClearScript overload errors". No call result is recorded and no other source supports that order. [probed]
> - **Generator README** (the DXF to Cabinet Vision converter): documents `AddArcRad(cx, cy, r, start, end)`, the **same order as the help**, but describes the angles as radians (`0, 6.283185`); its own code converts them to degrees before emitting the call. So that source differs only in the angle unit, not in the argument order. [shop]
> - **Rule:** write `AddArcRad(cx, cy, r, startDeg, endDeg)`. If an arc looks wrong, use `AddArc3Pt` (three points) instead of guessing, or check with `ToXML()`. [help]

Direction of an arc: every help example runs the arc counter-clockwise from `a1` to `a2`; a shop outline also passes `a1 > a2` (`AddArcRad(60, 0, 30, 360, 146.524931)`); the meaning of that case is not documented. [help] [shop] [open]

### 1.4 Coordinates, units, direction, closure

- A shape is flat: two coordinates per point. `AXIS_XY`: x is the width direction and y the height direction of the object. [shop]
- The origin is the object's local origin, the bottom-left corner of a cabinet or part (a cabinet shape is built from `(0,0)` to `(DX, DY)`). [shop]
- Cabinet and part shapes in working scripts are built in **inches**, from `_this.DX`, `_this.DY` and `Imperial(...)`. [shop]
- The help's examples mix object sizes (inches) with small literals (`1`, `3`), which only makes sense in inches too. [help]
- `ToXML()` writes **millimetres**; convert when you read it back (`value / 25.4`). [probed] [shop]
- One shop script builds a route's pull shape with vertices in millimetres (`DX_mm`, `-30`, `+20`) while the same route's `DX/DY` are inches. Which unit a **route** shape uses is therefore unsettled: after the first `SetShape`, read `ToXML()` and compare the extents with the route's `DX/DY`. [shop] [open]
- Edges are listed in the order added; keep them head to tail. Every help example and the cabinet script traverse the outline counter-clockwise: bottom left to right, up the right side, across the top right to left, down the left side. [help] [shop]
- For a **closed** shape the end of the last edge must equal the start of the first; verify with `Check(true, ...)` before applying. [help]
- A degenerate (zero-length) edge must never be added. [shop]
- Edge indices for side types are zero-based and follow the order of the `Add...` calls (the arch example sets edges 0 to 3 for bottom, right, top arc, left). [help]

### 1.5 Reading, setting and removing an object's shape

| Call | Behaviour | Src |
|---|---|---|
| `_this.IsShaped()` | true if the object has a shape | [help] |
| `_this.GetShape([axis])` | the shape; "for an object without a shape the shape will be a rectangle"; `null` without xShaping | [help] |
| `_this.SetShape(axis, shape)` | applies the shape on that axis; true on success, false for an invalid shape or no licence | [help] |
| `_this.RemoveShape()` | removes the shape and restores the default cube; takes **no** arguments | [help] [probed] |

- `AXIS_XY` = 1, `AXIS_XZ` = 2, `AXIS_ZY` = 3. [help] [probed]
- The help's `GetShape(TMPL_XZ)` example uses a constant that is not documented; use `AXIS_XZ`. [help] [probed]
- `GetShape().Parse(xml); SetShape(1, s)` applied a new outline in the probe. [probed]
- A shop script reads all three axes (`GetShape(AXIS_XY)`, `...XZ`, `...ZY`) and keeps the first with `Count > 0`, because a part without shape can report a shape object with no edges. [shop]
- Do **not** call `RemoveShape()` right before `SetShape()`: `SetShape(AXIS_XY, ...)` already replaces the existing shape atomically, and a failed second call would leave the object unshaped. [shop]
- Never call `RemoveShape()` as a "test": a zero-argument probe executes it. [probed]
- A cabinet `DY` does not follow the shape: set `_cab.DY` yourself if the outline changes the height. [shop]
- A shop script that fits a cabinet to its wall shape gates itself with an attribute (for example `U_APPLY`), applies the shape once, sets the attribute back to 0 and skips the work when the cabinet has no wall ancestor (Cabinet Edit Mode). [shop]

### 1.6 Edge side types

`SetSideType(edge, type)` labels each edge of the shape so that CV knows what the edge is (finished end, top, door rail, counter-top molding ...). [help]
In the shop's wall-fit script, side types are applied **after all edges have been added**, because calling `SetSideType` during construction "seems to only stick on the most-recently-added edge", and `ASM_SIDE_Top` (6) is "confirmed working" on the cut top edges. [shop]

| Group | Constants (value) | Applies to | Src |
|---|---|---|---|
| Assembly side | `ASM_SIDE_Face` 1, `FinEnd` 2, `UnfinEnd` 3, `UnfinBack` 4, `FinBack` 5, `Top` 6, `Bottom` 7, `PanelizedEnd` 8, `None` 9, `Filler` 10, `ExtendedEnd` 11, `ReturnEnd` 12, `AppliedEnd` 13, `AppliedDoor` 14, `AutoEnd` 18, `AutoBack` 19, `FinPartition` 20, `ClippedBack` 22, `NoEnd` 23, `NoBack` 24, `SkinEnd` 25 | assemblies | [help] |
| Door side | `DOOR_SIDE_TopRail` 1, `BottomRail` 2, `LeftStile` 4, `RightStile` 5 | doors | [help] |
| Top side | `TOP_SIDE_Unfinished` 1, `Finished` 2, `Molding` 3, `Splash` 4, `Butt` 5 | counter tops | [help] |

- The help's own examples spell the constants `DOORSIDE_TopRail` and `TOPSIDE_Molding` (no underscore in the group part); the tables and the probe's constant list use `DOOR_SIDE_*` and `TOP_SIDE_*`, so those are the names to use. [help] [probed]
- The help lists door side values 1, 2, 4, 5 (3 is not defined). [help]
- Enter all names exactly: they are case sensitive. [help]

### 1.7 Worked examples (from the help, names repaired; not run in CV)

**A rounded recess in the front of a fixed shelf (`Boolean` with `'sub'`).** Apply to the shelf part. [help]

```javascript
function createNotch(margin, depth) {
    var bot = margin;
    var top = _this.DY - margin;
    var x1 = _this.DX - depth;
    var x2 = _this.DX + 1;
    var shape = _cvSystem.CreateObject('cvShape');
    shape.AddLine(x2, bot, x2, top);
    shape.AddLine(x2, top, x1 + 1, top);
    shape.AddArcRad(x1 + 1, top - 1, 1, 90, 180);
    shape.AddLine(x1, top - 1, x1, bot + 1);
    shape.AddArcRad(x1 + 1, bot + 1, 1, 180, 270);
    shape.AddLine(x1 + 1, bot, x2, bot);
    return shape;
}
var shape = _this.GetShape();
if (shape == null) return;                     // no xShaping licence
shape.Boolean('sub', createNotch(3, 1));
_this.SetShape(shape.Axis, shape);
```

**An arched door (`AddArc3Pt` and `SetSideType`).** Apply to the door part. The help writes the drop and the sizes as plain numbers (inches here). [help]

```javascript
function createArch(width, height, drop) {
    var arch = _cvSystem.CreateObject('cvShape');
    arch.AddLine(0, 0, width, 0);                                    // edge 0 bottom
    arch.AddLine(width, 0, width, height - drop);                    // edge 1 right
    arch.AddArc3Pt(width, height - drop, width / 2, height, 0, height - drop);   // edge 2 top arc
    arch.AddLine(0, height - drop, 0, 0);                            // edge 3 left
    return arch;
}
var drop = 3;
_this.DY += drop;                                // the door grows by the arch height
var shape = createArch(_this.DX, _this.DY, drop);
var err = shape.Check(true, false);
if (err !== 0) {
    _cvSystem.CopyToClipboard(shape.ToXML());    // look at it in a text editor
    return;
}
shape.SetSideType(0, DOOR_SIDE_BottomRail);
shape.SetSideType(1, DOOR_SIDE_RightStile);
shape.SetSideType(2, DOOR_SIDE_TopRail);
shape.SetSideType(3, DOOR_SIDE_LeftStile);
_this.SetShape(AXIS_XY, shape);
```
The help's version calls `shape.Check(true, true)` and copies the XML on every run; the version above copies only on failure. The help also writes `if (var != 0)` after `shape.Check(true)`, which is a typo for the stored result. [help]
Note: `_this.DY += drop;` runs on every build; on a part that is rebuilt each time this is safe, on a top-level object it would grow every run (see `05` section 9). [help] [analysis]

**A lock-plate pocket with rounded corners, as a shaped route on a door edge.** The pocket shape is applied to a route created under the door; see section 2.4 for the route parameters. [help]

```javascript
function makePocket(width, height, radius) {
    var pocket = _cvSystem.CreateObject('cvShape');
    pocket.AddLine(radius, 0, width - radius, 0);
    pocket.AddArcRad(width - radius, radius, radius, -90, 0);
    pocket.AddLine(width, radius, width, height - radius);
    pocket.AddArcRad(width - radius, height - radius, radius, 0, 90);
    pocket.AddLine(width - radius, height, radius, height);
    pocket.AddArcRad(radius, height - radius, radius, 90, 180);
    pocket.AddLine(0, height - radius, 0, radius);
    pocket.AddArcRad(radius, radius, radius, 180, 270);
    return pocket;
}
var route = _this.CreateChild(OBJ_ROUTE, 'PLATE', 'Lock Plate');
if (route == null) return;
route.SetParameter('_EDGWP', 2);          // edge 2, "Right edge" in the help
route.SetParameter('_POCKET', 1);         // 1 = Pocket
route.SetParameter('AX', 0);
route.SetParameter('AY', 0);
route.SetParameter('AZ', 0);
route.SetParameter('DX', 0.5);
route.SetParameter('DY', 2);
route.SetParameter('DZ', 0.1375);
route.SetParameter('X', 0.1375);
route.SetParameter('Y', 5);
route.SetParameter('Z', 0);
route.SetShape(AXIS_XY, makePocket(0.5, 2.0, 0.125));   // shape LAST, after position and size
```

**A flat generated outline (what DXF converters emit).** A generator-made script creates a route `PATH` with `SetParameter('TOOLID', 77, VAL_INTEGER)`, `AX/AY/AZ` 0, `DX`/`DY`, `DZ` 0.01, `Z` equal to the door thickness, then hundreds of `shape.AddLine(x1, y1, x2, y2)` calls, `shape.Check(true, true)` and `route.SetShape(AXIS_XY, shape)`. [shop]

---

## 2. Machining operations from JavaScript

### 2.1 What can be created

| Constant | Makes | Evidence from JS | Src |
|---|---|---|---|
| `OBJ_ROUTE` | a route operation | many shop scripts, with `SetShape` for shaped routes | [shop] |
| `OBJ_DADO` | a dado | shop scripts (named `DADOEX<n>`, `BendDADO<n>`) | [shop] |
| `OBJ_HOLE`, `OBJ_LINEBORE`, `OBJ_LINE`, `OBJ_ARC`, `OBJ_DEPDADO`, `OBJ_BLINDDADO` and the `...MASTER` constants | other operations | constants exist; no shop JS call | [help] [open] |
| UCS:M `Dim ... As New Hole / Linebore / Dado / DadoEx / Line / Arc / Route` | the same operations in the classic language | many shop UCS:M scripts | [help] [shop] |

- Create the operation under the **part it cuts**: `part.CreateChild(OBJ_ROUTE, 'NAME', 'Description')`. [shop]
- The route family (`ROUTE`, `ARC`, `LINE`) is one record type in the file format (a route, an arc route and a line route share one save routine). [analysis]
- The job-file operation classes are `CVRouteOp`, `CVArcOp`, `CVLineOp`, `CVDadoOp`, `CVDadoExOp`, `CVHoleOp`, `CVLineboreOp` plus the masters `CVHoleMasterOp` and `CVLineBoreMasterOp`. [measured] [analysis]
- Hardware (`OBJ_HARDWARE`, `OBJ_PULL`, `OBJ_HINGE` ...) is a different family; this guide does not cover it. UCS:M says `Hardware` "must be used with Connectors". [help]
- Always test `CreateChild`'s result for `null` before using it. [probed]

### 2.2 The parameters that position and describe an operation

Meanings are quoted from the help's system-parameter table (`python tools/ucs.py param NAME`). [help]

| Parameter | Property? | Documented meaning / values | Src |
|---|---|---|---|
| `X` `Y` `Z` | yes | position of an object (measurement); on an operation, in the part's local coordinates | [help] [measured] |
| `DX` `DY` `DZ` | yes | width, length, thickness/depth of an object; for an operation `DZ` is the cut depth | [help] [shop] |
| `AX` `AY` `AZ` | yes | rotation about X, Y, Z, range -180 to 180, degrees | [help] |
| `_FACEWP` | no (`SetParameter(..., VAL_INTEGER)`) | "Face Work Plane to place the Object (typically an Operation or Intelli-Joint) on", range 1 to 6: 1 Face, 2 Back, 3 Bottom, 4 Right, 5 Top, 6 Left | [help] |
| `_EDGWP` | yes | "the edge (work plane) to place an object on", 1 to the number of the part's edges | [help] |
| `TOOLID` | yes | "Tool Selected for Operation": database ID number (PSNC.accdb), valid tool IDs only | [help] |
| `REPT` | yes | "number of times a Boring operation is repeated" (M_ = primary, S_ = secondary) | [help] |
| `SPCNG` | yes | spacing of one repeated operation to the next (measurement) | [help] |
| `VISIBLE` | yes | 0 non-visible, 1 visible (UCS part) | [help] |
| `_POCKET` | no | route: 0 automatic (S2M Center preferences), 1 pocket, 2 outline only | [help] |
| `_RCUT` | no | route path: 0 centre-line, 1 inside cut, 2 outside cut, 3 outside door route | [help] |
| `_ANG1`, `_ANG2` | no | arc begin and end angle, 0 to 360 | [help] |
| `_CWARC` | no | 0 counter-clockwise (default), 1 clockwise | [help] |
| `_LEADEDGE` | no | location of the lead-in/lead-out for the part (the part's valid edge numbers) | [help] |
| `_FUDI` | no | "Face Up Down Influence": weight for S2M Center when deciding which face is up (e.g. 10 on a dado counts as 11 dadoes) | [help] |
| `S_OP` | no | 1 = primary operation | [help] |
| `_MATCH` | no | 0 local, 1 global primary operation | [help] |
| `_NORM` | no | projection search limit (CV will not place an operation unless a part physically touches, unless this limit is set) | [help] |

- The **plane number** `_FACEWP` is the key placement parameter; give it explicitly on every operation you create. [help] [shop]
- Real jobs state `_FACEWP` 1 or 2 on almost all stored operations; planes 4 and 6 appear only on one master line-bore specimen. [measured]
- Where `_FACEWP` is not given the operation's own `Z` names the face (projected operations). [measured]
- `_EDGDY` returns the parent edge length when `_FACEWP` or `_EDGWP` is present: `DY = _EDGDY` makes a dado run the edge. [help]
- A line-bore row: `DY = SPCNG x (REPT - 1)`; a master line-bore row: `DY = SPCNG x REPT`. [measured]
- Repeat/spacing parameters are properties on the assembly object, so `bore.REPT = 3; bore.SPCNG = Imperial(32);` is valid; no shop JS example creates a line bore, so treat it as untested. [help] [open]

### 2.3 A route in JavaScript

```javascript
// Straight route across a door face. [help] parameters, [shop] order of calls.
var r = _this.CreateChild(OBJ_ROUTE, 'ROUTE1', 'Face route');
if (r == null) return;
r.VISIBLE = true;
r.X = Imperial(-25);                    // start 25 mm outside the part edge
r.Y = Imperial(40);
r.Z = 0;
r.DX = _this.DX + Imperial(50);         // length along the route's X
r.DY = Imperial(12);                    // width of the cut
r.DZ = Imperial(6);                     // depth
r.AX = 0;
r.AY = 0;
r.AZ = 0;
r.SetParameter('_FACEWP', 1, VAL_INTEGER);      // 1 = Face
r.SetParameter('_RCUT', 2, VAL_INTEGER);        // outside cut
r.SetParameter('TOOLID', 5, VAL_INTEGER);       // a tool id that exists in the shop's tool database
```
- Properties and `SetParameter` are interchangeable; shop scripts use both in the same function. [shop]
- Set position and size **before** `SetShape`; CV does not derive `DX`/`DY` from the shape, so the route's bounding box must be set yourself, then the shape last. [shop]
- A shop route sets `_LEADEDGE` to 1 when its shape is already in part-local coordinates with `AZ = 0`; any other value makes CV apply an extra transform and can move the shape off the part. [shop]
- A shaped route uses `r.SetShape(AXIS_XY, shape)`; the shop adds `shape.Check(true, true)` first. [shop]
- Delete an old route of the same name first when the parent is not rebuilt (`FindAssembly(name)` may return `null` for routes, so keep your own reference or read `Evaluate('this.NAME.X')`). [shop]
- The `ROUTE` and `Dado` parameters `_FUDI`, `_LEADEDGE` shown in shop code are optional extras; the minimum is `_FACEWP`, size, position and `TOOLID`. [shop] [open]

### 2.4 A dado in JavaScript

```javascript
// A through-groove across the whole width of a part. [shop]
var dado = _this.CreateChild(OBJ_DADO, 'DADOEX1', 'Groove');
if (dado == null) return;
dado.X = Imperial(-8);                  // 8 mm before the edge, so it cuts through
dado.Y = _this.DY - Imperial(30);
dado.Z = 0;
dado.DX = _this.DX + Imperial(16);
dado.DY = Imperial(6);
dado.DZ = Imperial(5);
dado.AX = 0;
dado.AY = 0;
dado.AZ = 0;
dado.VISIBLE = true;
dado.SetParameter('_FACEWP', 1, VAL_INTEGER);
```
- The shop's bending-dado script puts the dado on the **back** plane for an "inside" bend: `_FACEWP` is a user choice 1 or 2, and the dado is turned with `AZ = -90`, long side along `DY`. [shop]
- A UCS:M dado in the shop additionally sets `S_OP = 1`, `S_DZ`, `_MATCH = 1` and `_NORM`; no JS shop script sets them, so whether a JS-created dado is projected onto a neighbour is unknown. [shop] [open]

### 2.5 The same in UCS:M, for contrast

The help's sample page "Add Line and Arc Routes" (shortened):

```text
;Adds a line route and a clockwise arc route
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
Dim CWARC as New Arc
CWARC._FACEWP = 1
CWARC.Visible<bool> = False
CWARC.DX = 10
CWARC.DY = 10
CWARC.DZ = 0.25
CWARC.X = 15
CWARC.Y = 15
CWARC._ANG1 = 45
CWARC._ANG2 = 315
CWARC._CWARC = 1
CWARC._RCUT = 1
CWARC.TOOLID = 5
```
[help]

Differences to remember:

| | UCS:M | UCS:JS | Src |
|---|---|---|---|
| Create | `Dim LIN as New Line` | `_this.CreateChild(OBJ_LINE, 'LIN')` (by name only; untested) | [help] [open] |
| Target part | `For Each RF Part` | set in the UCS dialog | [help] |
| Plane | `LIN._FACEWP = 1` | `lin.SetParameter('_FACEWP', 1, VAL_INTEGER)` | [help] |
| Numbers | unit written in the literal when wanted (`25mm`) | inches, `Imperial(mm)` | [help] [shop] |
| Names | `Dim A{n} as New ...` substitutes the counter | `'A' + n` | [shop] |
| Shaped route | not available | `r.SetShape(AXIS_XY, shape)` | [help] |
| Existing operations | readable as `this._DGVBORE1.S_CL` | not reachable by traversal (section 3.3) | [shop] |

---

## 3. Where operations come from, and what a script can see

### 3.1 Three routes, one hole

An operation reaches a part in exactly one of three ways, and only the first is an ordinary object stored in the part: [measured]

| # | Route | What it is | Records in the corpus |
|---|---|---|---|
| 1 | a stored **operation record** | `CVRouteOp`, `CVArcOp`, `CVDadoOp`, `CVDadoExOp`, `CVHoleOp`, `CVLineboreOp`: a child of the part it cuts | 658 |
| 2 | a stored **connection record** | `CVSmartFace` (`_BORECONN`, `_DADOCONN`, `_HRDWCONN`, `_LBORECONN`, `_IJCONN`): not a cut, it declares an edge work plane and names the part on the other side of the joint | 2,879 |
| 3 | an operation inside the **material** of a hardware item | no object is stored; CV materialises it at load | 38,872 |

- The same physical hole can arrive by route 1 or route 3 depending on the cabinet. [measured]
- In one corpus only 8 of 1,415 face items carry stored projected operations, 52 carry only their own, and 1,355 carry no stored operation at all (everything is derived). [measured]
- Counts are for the engine's own corpus; they show proportions, not rules. [measured]

### 3.2 `_FACEWP` or `!SLAVEOP`: where a stored operation came from

A stored operation carries either `_FACEWP` (a plane number) or `!SLAVEOP` (an integer), never both (658 of 658). [measured]

| Marker | Meaning | Examples | Src |
|---|---|---|---|
| `_FACEWP`, no `!SLAVEOP` | the part's **own** operation | `ROUTE`, `ARC`, `Dado`, `DADOEX`, master `CABHOLE`, `LFVBORE`/`LRVBORE` | [measured] |
| `!SLAVEOP = 0` | projected from **hardware** onto this part | `_CNRFVBORE`, `_HPVBORE`, `_DGVBORE1..5`, `HOLEMASTER`, through half of `LEFHBORE` | [measured] |
| `!SLAVEOP = 2` | the matching hole of a **neighbour** panel | `CABHOLE` | [measured] |
| `!SLAVEOP = 3` | projected onto a **door leaf** | `_HGCVBORE` (hinge cup), `_HGAVBORE` (anchors), `LBOREMASTER` | [measured] |
| `!SLAVEOP = 4` | the edge half of a joint (a marker, `DX = DZ = 0`) | `LEFHBORE`, `REFHBORE`, `OP` | [measured] |

- Projected operations are written in the **target part's own coordinates**, so they need no plane. [measured]
- `!CONNECTID` pairs the two halves of one cam joint (a cam hole and a bolt hole on two different parts); its value is the id of the connector that owns the joint. [measured]
- A primary operation (`S_OP = 1`) lets CV create the secondary one on the neighbouring face: CV tests whether the operation's mid-point lies on a neighbouring face, and otherwise projects a normal up to `_NORM` away. [help]

### 3.3 What that means for a script

- A script that **creates** an operation creates route 1 (an own operation with a plane). It cannot create route 2 or 3 records. [help] [measured]
- A script that wants to **read** a hardware-generated or connection operation cannot find it by walking the parent: `GetChildren()`, `GetDescendants()` and `GetFirstChild()/GetNextSibling()` returned none of `LEFHBORE`, `_DGVBORE1..5`; only true sub-assemblies such as `_BORECONN` appeared. [shop]
- In UCS:M the same value is read with a dotted path: `this._DGVBORE1.S_CL`. [shop]
- Whether `GetParameterValue('this.LEFHBORE.REPT')` or `Evaluate(...)` does the same in UCS:JS is untested (a test script exists, its result is not recorded). [open]
- **Workaround:** attach the script to the operation's code instead of the part, then use `_this` for the operation and `_this.GetParent()` for the part. UCS:M does it as `For Each _DGFRVBORE | LBOREMASTER | HOLEMASTER Operation`. [shop] [help]
- Operations projected from hardware depend on the hardware being built first, so such a script may need Pre-Build ordering and a later position in the UCS list. [analysis] [open]
- Operations seen as stored children in real job files (names only, from `data/tree.json`): `ROUTE`, `ARC`, `LINE`, `DADO`, `DADOEX`, `HOLE`, `HOLEMASTER`, `LBORE`, and hardware-sourced `_HGAVBORE`, `_HGCVBORE`, `_HPVBORE`, `_CNRFVBORE`, `_CNRFCVBORE`. Seeing a node in the file tree does not mean `GetChildren` returns it. [measured] [shop]
- A UCS-created child is removed at the start of the next build; a stored operation with `!SAVEOP` is not. [analysis]

---

## 4. CAD objects (2D annotation)

### 4.1 Model

- Dynamic 2D CAD can be generated for an object: create a CAD object with `_cvSystem.CreateObject(...)`, set its properties, then add it with `_this.AddCAD(axis, obj)`. [help]
- The assembly keeps one internal list of dynamic CAD per axis; it is displayed like the manually drawn assembly overlay, and the CAD origin coincides with the assembly's origin. [help]
- **Licence:** `AddCAD` and `RemoveCAD` need the **x2D CAD** licence; `AddCAD` returns `false` without it. [help]
- `AddCAD` stores a **copy** of the object, so one CAD object can be modified and added many times; re-using objects is faster and uses less memory. [help]
- CAD added to a part is temporary and regenerated at every UCS run; on a **top-level assembly** it is permanent, so adding constantly duplicates CAD and bloats the job and memory. [help]
- **Rule: clear before redrawing.** Call `_this.RemoveCAD(axis)` first, on the same axis you draw on; every shop CAD script starts with it. [help] [shop]
- `RemoveCAD(int axis)` takes the axis; the help's example `_this.RemoveCAD();` is a typo. [help] [shop]
- Make the CAD visible: the assembly parameter `_CADSHOW` (0 do not show, 1 plan CAD, 2 elevation CAD, 3 both) must allow it; shop CAD scripts set `_this.SetParameter('_CADSHOW', '3')`. [help] [shop]
- Coordinates are in the object's local plane, in inches. [shop]
- `Color` is a Windows COLORREF, `0xBBGGRR`: `0x0000FF` is red, `0x00FF00` green, `0xFF0000` blue. [help] [shop]

### 4.2 The axes

| Constant | Value | Plane in practice | Src |
|---|---|---|---|
| `AXIS_XY` | 1 | the front (elevation) view: x width, y height | [help] [shop] |
| `AXIS_XZ` | 2 | the top (plan) view: x width, second coordinate depth | [help] [shop] |
| `AXIS_ZY` | 3 | the side view | [help] [open] |

A shop script draws plan-view dimension lines in `AXIS_XZ` using `_this.DZ` as the second coordinate, and elevation labels in `AXIS_XY` using `X`, `Y`. [shop]

### 4.3 The nine classes

Creation call: `_cvSystem.CreateObject('<name>')`. Always test the result for `null` (`if (obj !== null)`). [help]

| `CreateObject` name | Class | Properties (type) | Methods | Src |
|---|---|---|---|---|
| `cvLine` | `CMCadLine` | `X1 Y1 X2 Y2` (double), `Color`, `LineWidth`, `LineType`, `DashScale` (double, default 1) | `GetAngle()` degrees; `GetLength()`; `Set(double x1, double y1, double x2, double y2)`; `SetByPolar(double x, double y, double angle, double length)` | [help] |
| `cvArc` | `CMCadArc` | `Color`, `LineWidth`, `LineType`, `DashScale` | `SetBy3Pnts(double x1, double y1, double x2, double y2, double x3, double y3)`; `SetByRadius(double x, double y, double radius, double begang, double endang)` | [help] |
| `cvCircle` | `CMCadCircle` | `X Y Radius` (double), `Color`, `LineWidth`, `LineType`, `DashScale` | `Set(double x, double y, double radius)` | [help] |
| `cvRect` | `CMCadRect` | `X1 Y1 X2 Y2`, `Color`, `LineWidth`, `LineType`, `DashScale` | `GetHeight()`; `GetWidth()`; `SetByCorner(double x1, double y1, double x2, double y2)`; `SetBySize(double x, double y, double width, double height)` | [help] |
| `cvText` | `CMCadText` | `X Y`, `Color`, `Text`, `Font`, `VAlign`, `HAlign`, `Bold`, `Vertical`, `Clearance`, `Height`, `Angle`, `FixedScale` | `SetOrigin(double x, double y)` | [help] |
| `cvTextBox` | `CMCadTextBox` | `X1 Y1 X2 Y2`, `Color`, `Angle`, `Frame`, `Text`, `TextFont`, `TextHAlign`, `TextBold`, `TextHeight` | `SetByCorner(double x1, double y1, double x2, double y2)`; `SetBySize(double x, double y, double width, double height)` | [help] |
| `cvLeader` | `CMCadLeader` | `X Y`, `Color`, `LineWidth`, `LineType`, `DashScale`, `Count`, `ArrowType`, `ArrowSize`, `Text`, `TextFont`, `TextVAlign`, `TextHAlign`, `TextBold`, `TextVertical`, `TextClearance`, `TextHeight`, `TextAngle`, `TextFixedScale` | `AddNode(double x, double y)`; `SetOrigin(double x, double y)` | [help] |
| `cvSymbol` | `CMCadSymbol` | `X Y`, `Symbol` (path), `Scale` (default 1) | `Insert(double x, double y, string path[, double scale])` | [help] |
| `cvDimension` | `CMCadDimension` | see 4.4 | `SetAligned`, `SetAngular`, `SetDiameter`, `SetInternal`, `SetLinear`, `SetRadius`, `SetSimple` (4.4) | [help] |

Help typos in this family: the `cvLine.Set` text says "by origin and direction angle and length" but the signature takes end points (the polar form is `SetByPolar`); the `cvArc.SetBy3Pnts` signature misses a comma; `GetWidth`'s example shows `SetByCorner(0, 0, _this,DX, _this.DY)` with a comma for the dot. [help]
Types: booleans are JS booleans, `Color` is an integer, `LineWidth` / `LineType` / alignment / arrow values are the `CAD_*` constants of 4.5. [help]
Shop scripts create `cvLine` (`X1 Y1 X2 Y2 Color LineType`) and `cvTextBox` (`SetBySize`, `Text`, `TextHeight`, `TextHAlign`, `Color`) only; the other seven classes are documented but unused there. [shop] [open]
The help's `_cvSystem.CreateObject` page says only `cvShape` is supported; the CAD pages and the shop scripts show the nine CAD names working, so the CAD pages are trusted. [help] [shop]

### 4.4 `cvDimension`

Properties: `Style` (string, dimension style name), `Color`, `LineShow` (bool), `LineWidth`, `LineExtend` (bool), `Tail` (bool), `TailOffset` (double), `Chain` (bool), `ArrowSize` (double), `ArrowLeft`, `ArrowRight` (arrow type), `TickSize` (double), `TickLeft`, `TickRight` (bool), `TextShow` (bool), `TextVPosition` (`CAD_DVP_*`), `TextHPosition` (`CAD_DHP_*`), `TextFont` (string), `TextBold` (bool), `TextClearance`, `TextHeight` (double), `TextFrame` (bool). [help]

| Method | Parameters in order | Src |
|---|---|---|
| `SetSimple(double x1, double y1, double x2, double y2)` | point 1, point 2 | [help] |
| `SetLinear(double x1, double y1, double x2, double y2, double x3, double y3)` | point 1, point 2, dimension-line position | [help] |
| `SetAligned(double x1, double y1, double x2, double y2, double x3, double y3)` | point 1, point 2, dimension-line position | [help] |
| `SetInternal(double x1, double y1, double x2, double y2, double x3, double y3)` | point 1, point 2, dimension-line position | [help] |
| `SetRadius(double x1, double y1, double x2, double y2, double x3, double y3)` | centre, point on arc, dimension-line position | [help] |
| `SetDiameter(double x1, double y1, double x2, double y2, double x3, double y3)` | centre, point on arc, dimension-line position | [help] |
| `SetAngular(double x1, double y1, double x2, double y2, double x3, double y3, double x4, double y4)` | intersection, point 1, point 2, dimension-line position | [help] |

The help gives `SetAngular` an example with only six values although the signature has eight; use eight. [help]

### 4.5 `CAD_*` constants (full lists)

| Group | Constants (value) | Used by | Src |
|---|---|---|---|
| Line type (matches Windows GDI) | `CAD_LT_SOLID` 0, `DASH` 1, `DOT` 2, `DASHDOT` 3, `DASHDOTDOT` 4 | `LineType` | [help] |
| Line weight (points) | `CAD_LW_QUARTER` 1, `HALF` 2, `THREEQUARTER` 3, `ONE` 4, `ONEANDQUARTER` 5, `ONEANDHALF` 6, `ONEANDTHREEQUARTER` 7, `TWO` 8, `TWOANDHALF` 9, `THREE` 10, `THREEANDHALF` 11, `FOUR` 12, `FOURANDHALF` 13, `FIVE` 14, `SIX` 15, `EIGHT` 16 | `LineWidth` | [help] |
| Vertical text alignment | `CAD_TVA_BASE` 0, `BOTTOM` 1, `MIDDLE` 2, `TOP` 3 | `VAlign`, `TextVAlign` | [help] |
| Horizontal text alignment | `CAD_THA_LEFT` 0, `CENTER` 1, `RIGHT` 2 | `HAlign`, `TextHAlign` | [help] |
| Arrow type | `CAD_AT_NONE` 0, `CLOSED` 1, `CLOSEDBLNK` 2, `OPEN30` 3, `OPEN90` 4, `DOT` 5, `DOTBLNK` 6, `DOTSML` 7, `DOTSMLBLNK` 8, `ORIGIN` 9, `ORIGIN2` 10, `TICK` 11, `OBLIQUE` 12, `BOX` 13, and value 14 printed as `CAD_AbbT_BOXBLNK` | `ArrowType`, `ArrowLeft`, `ArrowRight` | [help] |
| Dimension text vertical position | `CAD_DVP_CENTERED` 0, `ABOVE` 1, `OUTSIDE` 2, `BELOW` 3 | `TextVPosition` | [help] |
| Dimension text horizontal position | `CAD_DHP_CENTERED` 0, `AT1` 1, `AT2` 2, `OVER1` 3, `OVER2` 4 | `TextHPosition` | [help] |

The help prints the arrow constant for 14 as `CAD_AbbT_BOXBLNK`; the other thirteen follow the `CAD_AT_*` pattern, so `CAD_AT_BOXBLNK` is probably intended, but neither is confirmed on the engine. [help] [open]
`TextHAlign = 1` centred and `LineType = 1` dashed are used as plain numbers in shop scripts. [shop]

### 4.6 Worked example 1: a dimension

Draws a linear dimension below a part, in the front view. Apply to a part or assembly, type Add. [help] parameters, [shop] `_CADSHOW` and clear-first rule; not run in CV.

```javascript
// Linear dimension along the bottom edge. Needs the x2D CAD licence.
_this.RemoveCAD(AXIS_XY);                          // clear before redrawing
_this.SetParameter('_CADSHOW', '3');               // show plan and elevation CAD

var dim = _cvSystem.CreateObject('cvDimension');
if (dim !== null) {
    dim.Color = 0xff0000;                          // COLORREF 0xBBGGRR: blue
    dim.Style = 'Assembly';                        // dimension style name used in the help example
    dim.Tail = true;
    // point 1, point 2, position of the dimension line (inches, part-local)
    dim.SetLinear(0, 0, _this.DX, 0, _this.DX / 2, -Imperial(40));
    _this.AddCAD(AXIS_XY, dim);
}
```

### 4.7 Worked example 2: a text label

Prints the part width in millimetres in a text box above the part. Pattern from several shop scripts, which use `cvTextBox` for labels. [shop]

```javascript
_this.RemoveCAD(AXIS_XY);                          // clear before redrawing
_this.SetParameter('_CADSHOW', '3');

var widthMM = Math.round(Metric(_this.DX));        // inches in, millimetres out
var label = _cvSystem.CreateObject('cvTextBox');
if (label !== null) {
    label.SetBySize(0, _this.DY + Imperial(10), _this.DX, Imperial(40));   // x, y, width, height
    label.Text = String(widthMM);
    label.TextHeight = Imperial(30);               // inches, so 30 mm
    label.TextHAlign = CAD_THA_CENTER;
    label.Color = 0x0000ff;                        // red
    _this.AddCAD(AXIS_XY, label);
}
```
Variants: `cvText` takes `X`, `Y`, `Text`, `Height` and is set with `SetOrigin`; `FormatText('{X}')` fills a label from a parameter but printed millimetres in a probe, so format numbers yourself when the unit matters. [help] [probed]

---

## 5. Cheat sheet

```text
Shape       s = _cvSystem.CreateObject('cvShape')   (null => no xShaping)
            s.AddLine(x1,y1,x2,y2)  s.AddArc3Pt(x1,y1,xm,ym,x2,y2)  s.AddArcRad(cx,cy,r,aDeg1,aDeg2)
            s.Boolean('add'|'sub', other)  s.Check([closed][,msg]) == 0  s.SetSideType(i,t)  s.ToXML()  s.Parse(xml)  s.Reset()
Part shape  _this.GetShape([AXIS_XY])   _this.SetShape(AXIS_XY, s)   _this.RemoveShape()   _this.IsShaped()
Rules       counter-clockwise, closed, no zero-length edges, side types after all edges, Pre-Build for top-level shapes
Operation   op = part.CreateChild(OBJ_ROUTE|OBJ_DADO, 'NAME', 'desc');  if (op == null) return;
            op.X Y Z DX DY DZ AX AY AZ VISIBLE;  op.SetParameter('_FACEWP', 1..6, VAL_INTEGER);  TOOLID  _POCKET  _RCUT
            size and position FIRST, SetShape(AXIS_XY, shape) LAST
Operations  stored / projected (!SLAVEOP) / hardware-generated; not reachable from the parent by GetChildren; attach to the op itself
CAD         o = _cvSystem.CreateObject('cvLine|cvArc|cvCircle|cvRect|cvText|cvTextBox|cvDimension|cvLeader|cvSymbol')
            _this.RemoveCAD(axis) first;  _this.AddCAD(axis, o);  _CADSHOW = '3';  Color 0xBBGGRR;  needs x2D CAD
Axes        AXIS_XY=1 (elevation)  AXIS_XZ=2 (plan)  AXIS_ZY=3 (side)
Units       inches everywhere in the API;  ToXML() is millimetres;  Imperial(mm)  Metric(in)
```

## 6. Not known

- Whether a route or other operation shape is read in inches or millimetres, and what an `AddArcRad` with `a1 > a2` means. [open]
- Whether `Check(true)` accepts a clockwise loop, and the numeric `Check` error codes. [open]
- Whether `GetParameterValue` / `Evaluate` with a dotted path reaches a stored or hardware-generated operation from its parent in UCS:JS; whether an operation code is a valid apply target in the JS dialog. [open]
- Whether JS-created dados, holes and line bores are projected onto neighbouring parts, and how they behave without `S_OP`, `_MATCH`, `_NORM`. [open]
- That `OBJ_HOLE`, `OBJ_LINEBORE`, `OBJ_LINE`, `OBJ_ARC` and the master constants work from a JS part script (no shop example). [open]
- Which of `CAD_AT_BOXBLNK` / `CAD_AbbT_BOXBLNK` is the real constant; whether `AXIS_ZY` is the side view; the behaviour of `cvArc`, `cvCircle`, `cvRect`, `cvText`, `cvLeader`, `cvSymbol`, `cvDimension` on the live engine. [open]
- That hardware cannot be created from a script running on an operation (reported in earlier working notes; not reproduced). [open]
