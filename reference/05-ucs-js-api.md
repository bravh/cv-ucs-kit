# UCS:JS: the JavaScript API (`_this`, `_cab`, parameters, tree, creation)

> **Read this when...**
> 1. you are about to write, convert or review a UCS:JS script (JavaScript that Cabinet Vision runs once per matching object);
> 2. you need an exact method signature, constant or global helper (`_this`, `_cab`, `Imperial`, `_cvSystem`, `_cvMath`, `_cvString`);
> 3. a number is off by 25.4 (inches versus millimetres), or a loop over `GetChildren()` silently does nothing;
> 4. you must decide what a script can reach in the tree, what it may create under what, and how to stay safe across rebuilds;
> 5. shapes, CAD objects and machining operations are in `06-shapes-cad-ops.md`; menus and attaching a script in `08-menus.md`; the classic language in `04-ucs-m-language.md`.

> **Look it up** (run from any folder; `ucs.py` is in this kit's `tools/`):
> `python tools/ucs.py api GetChildren` (any method, property, global or constant; also `api OBJ_ROUTE`, `api ASM_CLASS`);
> `python tools/ucs.py param _FACEWP` (system parameter meaning); `python tools/ucs.py part DOR` (part code);
> `python tools/ucs.py tree DOR_OPEN` and `path Cab PULL` (tree nodes and chains); `python tools/ucs.py lint my.js --lang js`.

Source tags: `[help]` official help 2026; `[probed]` observed on the live engine (API-Bridge notes); `[shop]` seen in working shop scripts; `[analysis]` / `[cv-verified]` / `[measured]` from the study of real job files; `[open]` not known. Where sources disagree the help is trusted first, and the disagreement is stated.

---

## 1. What UCS:JS is

### 1.1 The language and the engine

- UCS:JS ("JavaScript Macro") is an alternative to the classic macro (UCS:M); the two run side by side. [help]
- The code runs on an embedded ClearScript V8 engine; CV exposes its objects through a managed .NET API. [probed] [help]
- The script is plain JavaScript with CV objects pre-loaded; it is case sensitive. [help]
- ES6 syntax is accepted: the help's own samples use `const` and `new Map(...)`. [help]
- Every UCS constant (`VAL_*`, `OBJ_*` ...) is declared as `const`/`let` in the global lexical scope, so never redeclare one with `var` or `let` (it would be a redeclaration error). [probed]
- Each job script is loaded as a global function named `fn<ScriptName>` (e.g. `fnMy_Script`); that is consistent with a top-level `return;` ending the script. [probed]
- A top-level `return;` is used by working scripts to skip an object. [shop]

### 1.2 UCS:JS versus UCS:M (the help's own comparison, plus notes)

| Topic | UCS:M | UCS:JS | Src |
|---|---|---|---|
| Which objects it applies to | `For Each AS\|FS Part` in the code | **no `For Each` in code**; it is a property of the UCS ("Add Apply Conditions" in the UCS dialog), evaluated by CV before the script is primed; wildcards `*` and `?` allowed, and using `*` is only advised together with the OBJECT parameter | [help] |
| Current object | implicit; special `Cab` object for the assembly | `_this` (the For Each object) and `_cab` (the current assembly) | [help] |
| Public variables | `Public PUB_VALUE=4` in code | defined in the UCS Manager UI (Public Variables panel, "Add Public Variable"), injected as a JS `var` | [help] |
| Ordinary variables | all variables are parameters on the current object, usable in equations | normal JS `var`; **not** parameters, so a `var` cannot appear in an equation string | [help] |
| Parameters | a system and a user parameter look alike (`DX = 5`, `MY_PARAM = 5`) | methods (`SetParameter`) plus 24 shorthand properties (`_this.DX = 5`) | [help] |
| Case | case insensitive | case sensitive (`_this.dx` and `_Cab` are invalid), except inside strings handed to `Evaluate` or assigned as equations | [help] |
| Functions / data structures | none | any JS function, array, `Map` ... | [help] |
| Libraries | none | shared code in the UCS dialog's Libraries tab | [help] |
| Debugging | none described | VS Code debugger | [help] |
| Create objects | `Dim R As New Route` | `_this.CreateChild(OBJ_ROUTE, 'R')` (section 6) | [help] |
| Convert | UCS Manager "Convert to JS" turns an M script into JS and keeps the M copy for "Restore UCS" (the JS is then lost) | | [help] |
| Wizard | the UCS Wizard can write its result as UCS:JS | | [help] |

**When to choose UCS:JS** (judgement from the table, no extra source): loops and arrays, helper functions or shared libraries, one evaluation of a parameter reused many times (the help calls this a performance advantage), shapes and 2D CAD (documented only for UCS:JS), parsing a text parameter. [help]
**When to stay with UCS:M:** simple parameter edits that should live as parameters on the object, and creating `Hardware` (every shop script that makes hardware is UCS:M; JS `OBJ_HARDWARE` has no shop example). [shop] [open]

### 1.3 How a script is attached

The target is set in the UCS dialog (column "Part", the Apply Conditions button), not in code: see `08-menus.md` for the click path. [help]
Order, enabled and Pre-Build are columns of the same dialog. [help]
Pre-Build is for construction parameters only (e.g. `BKTYPE`, `ESHAPL`, `ETL`) and must not be used by a UCS that adds, modifies or deletes parts. [help]
A UCS:JS that changes the shape of a top-level object (cabinet, counter top) should be Pre-Build. [help]
Recommended first line: a `//` comment; the dialog's Description column is "pulled from the first remark line". [help]

### 1.4 Execution model

- CV evaluates the apply condition per candidate object; if it matches, the runtime is primed with `_cab` and `_this` and the script runs, else it is bypassed. [help]
- So the script body runs once per matching object, and again on every build. [help]
- On every open or rebuild CV builds a cabinet twice, first with UCS off and then with UCS on. [analysis]
- CV calls UCS from these points: before parts are created (Pre-Build), after parts are created, for hardware pre-build, when a door is built, and when a counter top is built (twice). [analysis]
- `_cab` exists only while a job is open and follows the user's current selection; do not treat `_cab` identity as stable, climb with `GetParent()` and address by path. [probed]
- Scripts run on a .NET thread that is not the UI thread; simple property reads and writes were safe. [probed]
- The V8 domain is single and shared: globals defined by one script persist until CV exits. [probed]
- `_this` can be reassigned inside a script (`_this = _dorPart;`) and later code then acts on the new object. [shop]

### 1.5 Debugging

- Install Visual Studio Code and activate the "Debug User Created Standards" button (System-level Utilities, Tools group); then UCS:JS can be debugged in VS Code. [help]
- The engine's V8 inspector listens on `127.0.0.1:9229` while CV runs (Chrome DevTools protocol). [probed]
- No console exists; shop scripts collect lines in an array and call `_cvSystem.CopyToClipboard(lines.join("\n"))` once at the end, then paste into a text editor. [shop]
- `alert(...)` / `_cvSystem.Alert(...)` opens a modal message box on every run of every matching object, so use it only with a narrow apply condition. [help]
- Do not write to the clipboard on every normal rebuild: one shop script warns that it "can cause crashes with CV dialogs", and keeps the clipboard behind a flag. [shop]
- A script that fails silently usually ended at an early `return`, or iterated a .NET list with `.length` (section 5.3). [shop]
- Full recipe in section 9.3.

---

## 2. `_this`, `_cab` and the Assembly object

`_this` is the object the UCS is applied to; `_cab` is the current assembly (the cabinet or other top-level object). Both are `CMAssembly` objects (the help also writes `CVAsmManaged`). [help]
"Properties are shorthand for getting and setting common parameters; methods are for more complex operations." [help]

### 2.1 Properties (24, read/write)

| Name | Type constant | Meaning | Shop use / note | Src |
|---|---|---|---|---|
| `NAME` | VAL_TEXT | Name | read for logic; "In the case of a Part it will control the Parts Description" per the NAME system parameter | [help] |
| `DESC` | VAL_TEXT | Description | | [help] |
| `COMMENT` | VAL_TEXT | Comment | | [help] |
| `CLASS` | VAL_INTEGER | Object class, one of `ASM_CLASS_*` | `_cab.CLASS == ASM_CLASS_BASE` | [help] [shop] |
| `TYPE` | VAL_INTEGER | Object type, one of `ASM_TYPE_*` | | [help] |
| `X` `Y` `Z` | VAL_MEASUREMENT | position (inches, section 3) | | [help] [probed] |
| `DX` | VAL_MEASUREMENT | width | | [help] |
| `DY` | VAL_MEASUREMENT | height / length | | [help] |
| `DZ` | VAL_MEASUREMENT | depth / thickness | | [help] |
| `AX` `AY` `AZ` | VAL_DEGREES | rotation about X, Y, Z | `AZ = -90` | [help] [shop] |
| `QTY` | VAL_INTEGER | quantity | | [help] |
| `VISIBLE` | VAL_BOOL | object visible | `dado.VISIBLE = true` or `= 1` | [help] [shop] |
| `BAND` | VAL_TEXT | part banding definition | | [help] |
| `REPT` | VAL_INTEGER | line bore repeat count | | [help] |
| `SPCNG` | VAL_MEASUREMENT | line bore spacing | | [help] |
| `_EDGWP` | VAL_INTEGER | edge work plane | | [help] |
| `TOOLID` | VAL_INTEGER | operation tool ID | | [help] |
| `IJNT` | VAL_INTEGER | Intelli-Joint ID | | [help] |
| `IJLOCAL` | VAL_BOOL | Intelli-Joint local scope | | [help] |
| `_CONNID` | VAL_INTEGER | connection ID | | [help] |

(Rows with a combined name stand for several properties; the table lists all 24.) Setting `DX/DY/DZ/X/Y/Z` changes the assembly immediately, but its children (Case, doors, shelves) stay stale until Update Job. [probed]
A property can also take an equation string: `_this.DX = 'dy / 2';` assigns an equation, and mixed case is fine inside it because CV evaluates it. [help]
**Every other parameter** (`_FACEWP`, `_POCKET`, `CONSTID`, `_CATALOG`, a user attribute ...) has no property: use `GetParameterValue` / `SetParameter`. [help]

### 2.2 Methods (30 signatures)

Signatures are as in the help, with obvious typos repaired: `)[optional]string description)` is written `[, string description]`; `GetShape()...[optional]int axis)` is `GetShape([int axis])`; `value[optional]` forms are written with `[, ]`. [help]
The help's `CMCad????` is a placeholder for any CAD object (see `06`). [help]

**Parameters and evaluation**

| Signature | Returns | Meaning | Example (from help) | Src |
|---|---|---|---|---|
| `GetParameterValue(string name[, bool local])` | variant; `null` when missing | value of a parameter; with `local` false (default) the search climbs the tree, with `true` it stays on this object | `_this.GetParameterValue('DX', true)` | [help] [probed] |
| `HasParameter(string name)` | bool | does it exist on this object | `_this.HasParameter('DX')` | [help] |
| `SetParameter(string name, variant value[, WORD type])` | void | set a value; type defaults to `VAL_MEASUREMENT` | `_this.SetParameter('PAR_MY', 23.5)` | [help] |
| `SetParameter(string name, string equation[, string condition][, WORD type])` | void | set an equation; condition defaults to `'1'`; type defaults to `VAL_MEASUREMENT` | see 4.4 (the help's own example, `DX / 2` unquoted, is a typo) | [help] |
| `ModifyParameter(string name, WORD action, Object value)` | void | change description, type or style | `_this.ModifyParameter('MYPARM', PARMOD_STYLE, PARSTYLE_ATTRIBUTE)` | [help] |
| `RemoveParameter(string name)` | void | delete a parameter from this object | `_this.RemoveParameter('PAR_MY')` | [help] |
| `CreateChoiceList(string name, string choicelist, WORD type)` | void | make a choice list on a parameter; list is pipe separated `description=value` pairs | `_this.CreateChoiceList('PAR_CHOICE', 'Medium=50\|Big=99\|Small=1', VAL_INTEGER)` | [help] |
| `SetChoiceValue(string name, variant value)` | void | select a choice; falls back to the first item if the value does not match | `_this.SetChoiceValue('PAR_CHOICE', 99)` | [help] |
| `Evaluate(string equation)` | variant; `null` on error | evaluate a CV equation using the object's parameters | `_this.Evaluate('DX * DY * DZ')` | [help] |
| `EvaluateCondition(string condition)` | bool | evaluate a CV condition | `_this.EvaluateCondition('DY > 5')` | [help] |
| `FormatText(string format)` | string | CV text substitution (`{DX}`) | `_this.FormatText('WIDTH{DX}')` | [help] |

**Tree**

| Signature | Returns | Meaning | Example | Src |
|---|---|---|---|---|
| `GetParent()` | CMAssembly or `null` | parent object | `_this.GetParent()` | [help] |
| `GetChildren()` | .NET `List` of child objects | direct children; a basic cabinet gives `[Case, Interior, Face]` | `_this.GetChildren()` | [help] |
| `GetChildren(string filter)` | .NET `List` | filtered children; `?` and `*` wildcards, several filters separated by `\|` | `_this.GetChildren('face\|?c*')` | [help] |
| `GetDescendants()` | .NET `List` | deep list of everything below | `_this.GetDescendants()` | [help] |
| `GetDescendants(string filter)` | .NET `List` | deep list, filtered like `GetChildren` | `_this.GetDescendants('AS')` | [help] |
| `GetFirstChild()` | object or `null` | first child | `_this.GetFirstChild()` | [help] |
| `GetNextSibling()` | object or `null` | next sibling | `_this.GetNextSibling()` | [help] |
| `FindAssembly(string path)` | object or `null` | locate an assembly by CV object path | `_this.FindAssembly(':AS@3')` | [help] |
| `SetParent(CMAssembly parent)` | void | move this object under a new parent | `_this.SetParent(_cab)` | [help] |

**Creating, replacing, looking up**

| Signature | Returns | Meaning | Example | Src |
|---|---|---|---|---|
| `CreateChild(long type, string name[, string description])` | the NEW child (not `_this`) | create a child of the object it is called on, "not always `_this`" | `_this.CreateChild(OBJ_PART, 'FS', 'JS Fixed Shelf')` | [help] |
| `ReplacePart(string librarypart)` | bool | replace the object with a library part (catalog + part path) | `_this.ReplacePart('Custom Cabinets\\Special End')` | [help] |
| `SetMaterial(variant value)` | bool | set the material by name or ID | `_this.SetMaterial('3/4 Oak Ply')` | [help] |
| `QueryID(WORD type, string name)` | long; `0` when nothing found | database ID of a named resource (`ID_*` type) | `_this.QueryID(ID_ASSEMBLYCONSTRUCTION, 'Frameless')` | [help] |

**Shape and CAD** (details in `06-shapes-cad-ops.md`)

| Signature | Returns | Meaning | Example | Src |
|---|---|---|---|---|
| `GetShape([int axis])` | CMShape | the shape (a rectangle if none); needs xShaping, else `null` | `_this.GetShape(AXIS_XY)` | [help] |
| `IsShaped()` | bool | is the object shaped | `_this.IsShaped()` | [help] |
| `SetShape(int axis, CMShape shape)` | bool | apply a shape; needs xShaping, else `false` | `_this.SetShape(AXIS_XY, shape)` | [help] |
| `RemoveShape()` | void | remove the shape, back to the default cube | `_this.RemoveShape()` | [help] |
| `AddCAD(int axis, CMCad???? object)` | bool | add a CAD object to the dynamic CAD layer; needs x2D CAD, else `false` | `_this.AddCAD(AXIS_XY, line)` | [help] |
| `RemoveCAD(int axis)` | void | remove the dynamic CAD on that axis; needs x2D CAD | `_this.RemoveCAD(AXIS_XY)` | [help] |

Help typos to know about: its `RemoveCAD` example is written `_this.RemoveCAD();` with no argument, `QueryID` and `GetShape` examples use a variable named `key`/`TMPL_XZ` that is not defined (use `AXIS_XZ`). [help] [probed]
The `GetChildren('face|?c*')` example output in the help (`[Case, Face]`) does not follow ordinary `?`/`*` matching for `Case`; do not rely on that example, test your filter. [open]

### 2.3 Extras seen only in practice (not in the help)

| Member | What it does | Src |
|---|---|---|
| `obj.Remove()` | deletes an object; shop scripts call it on a found child before re-creating it | [shop] |
| `Evaluate('CABNO')` | the cabinet number shown in CV's property panel | [probed] |
| `Evaluate('imp(110)')`, `Evaluate("DoorStyleID('...')")` | UCS:M functions and monikers work inside `Evaluate` strings | [probed] [shop] |
| `GetParameterValue('Cab.Face.Y')`, `GetParameterValue('this._STYLEID')`, `GetParameterValue(path + '.X')` | name arguments may be path expressions (`Cab.`, `this.`, `@n`) | [shop] |
| `Evaluate(':NAME')`, `Evaluate('::DX')`, `Evaluate('Cab.Face.DOR_OPEN.DOR.PULL._M:SchedID')` | `:` = parent, `::` = grandparent, `_M:SchedID` = a material/schedule query | [shop] |
| built-in names that answer `HasParameter`: `Name Type Class Desc Price Weight Room X Y Z DX DY DZ` | other library/catalog parameters (`_CATALOG`, `_STYLEID`, `RADIUS` ...) exist but cannot be enumerated: read them by name | [probed] |
| `Evaluate('X*25.4')`-style strings | return a number, which is how scripts get millimetres | [shop] |

---

## 3. Units: inches inside, `Imperial()` to convert

- All lengths read from or written to the API are **inches**: `X Y Z DX DY DZ SPCNG` and every `VAL_MEASUREMENT` parameter. [probed] [shop]
- Angles are degrees. [help]
- `Imperial(double value)` is the global shortcut for `_cvMath.Imperial`: it converts a **millimetre** value to inches (`value / 25.4`). [help]
- `Metric(double value)` is the global shortcut for `_cvMath.Metric`: it converts **inches to millimetres** (`value * 25.4`). [help]
- The names are about the target unit: `Imperial(32)` returns 1.2598 (inches); `Metric(1)` returns 25.4. [help]
- `alert(string message)` is the global shortcut for `_cvSystem.Alert`. [help]

| You want | Write | Result |
|---|---|---|
| a 6 mm wide groove | `dado.DX = Imperial(6);` | 0.2362 in |
| the part width in mm | `var wMM = Metric(_this.DX);` or `_this.DX * 25.4` | number in mm |
| the door 16 mm taller | `_this.DY = _this.DY + Imperial(16);` | inches stay inches |
| a value from a CV equation in mm | `_this.Evaluate('(::DX - X - DX)*25.4')` | mm |
| a literal inside an equation string | `_this.Evaluate('imp(60)')` | 60 mm as inches |
| compare with a metric limit | `Metric(_this.DY) > 700` | bool |

**The classic mistake:** writing millimetre numbers straight into a property, e.g. `dado.DX = 6;` makes a 6 inch (152 mm) dado. The mirror mistake is comparing `_this.DX > 600` (600 inches). Always convert at the boundary: `Imperial()` on the way in, `* 25.4` or `Metric()` on the way out. [probed] [shop]
Related details:
- `FormatText('{Name} {DX}')` printed millimetres in the probe, although `DX` itself is inches. Whether that follows the user's display unit is not known; do not parse `FormatText` output as a number. [probed] [open]
- A `<meas>` public variable may be injected as a number (inches) or as a string such as `"8mm"` or `"0.315in"`; coerce it before use, and never redeclare a public variable with `var` ("Identifier already declared"). [shop]
- In UCS:M the unit is written in the literal (`25mm`, `Imp(.5)`); in JS there is no unit suffix on numbers. [help] [shop]
- Compare floating point values with the tolerance helpers `_cvMath.isEQ` etc. (CV's own tolerance is 1.19e-04). [help]

---

## 4. Parameters

### 4.1 Read

```javascript
var dx1 = _this.DX;                               // property: only the 24 names of section 2.1
var dx2 = _this.GetParameterValue('DX');          // method: any parameter, climbs the tree
var own = _this.GetParameterValue('DX', true);    // local = true: this object only
var cat = _this.GetParameterValue('_CATALOG');    // no property exists for _CATALOG
var vol = _this.Evaluate('DX * DY * DZ');         // a CV equation
```
[help] [shop]

- `GetParameterValue` returns the stored value, or `null` for an unknown name. [help] [probed]
- Read a value once into a `var` and reuse it; the help calls this the main performance advantage over UCS:M. [help]
- Existence: `HasParameter('NAME')` is true only when the parameter is on **this** object. [help]
- Shop scripts also test existence with `GetParameterValue(name) == null`. [shop]
- A boolean attribute can come back as `true`, `1`, `"1"` or `"true"`; test all four. [shop]
- Parameter values read through `Evaluate`/`GetParameterValue` with a path (`"Cab.Face.DWR_OPEN@2.X"`) return `null` when that node does not exist; shop loops use that to stop. [shop]

### 4.2 Write a value

```javascript
_this.SetParameter('MY_PARAM', 23.5);                       // type defaults to VAL_MEASUREMENT
_this.SetParameter('_FACEWP', 1, VAL_INTEGER);              // explicit type
_this.SetParameter('NOTE_TXT', String(label), VAL_TEXT);    // text MUST pass VAL_TEXT
_this.SetParameter('MAKE_IT', true, VAL_BOOL);
```
[help] [shop]

- The default type is `VAL_MEASUREMENT`; a shop script records that text values "must be explicit". [help] [shop]
- Probe note: the 2-argument form adds or updates, and the probed overload list reads `(string, string[, string[, ushort]])`; the help's `(name, value[, type])` is trusted. [probed]
- A value assigned through a property (`_this.DX = 5`) and through `SetParameter('DX', 5)` are the same operation. [help]

### 4.3 Value types (`VAL_*`)

| Constant | Value | Use for | UCS:M tag | Src |
|---|---|---|---|---|
| `VAL_MEASUREMENT` | 1 | lengths (inches) | `<meas>` | [help] [probed] |
| `VAL_DEGREES` | 2 | angles | `<deg>` | [help] [probed] |
| `VAL_RADIANS` | 3 | angles in radians | | [help] [probed] |
| `VAL_INTEGER` | 4 | whole numbers, IDs, plane numbers | `<int>` | [help] [probed] |
| `VAL_BOOL` | 5 | true/false | `<bool>` | [help] [probed] |
| `VAL_DECIMAL` | 6 | exact decimals | `<dec>` | [help] [probed] |
| `VAL_PARTID` | 7 | part ID reference | | [help] [probed] |
| `VAL_TEXT` | 8 | strings | `<text>` | [help] [probed] |
| `VAL_CURRENCY` | 9 | money | `<crncy>` | [help] [probed] |

The numeric values come from the probe; the help lists names only. [probed]

### 4.4 Write an equation (instead of a value)

```javascript
_this.SetParameter('HALF_W', 'DX / 2');                    // stored as a formula, recomputed by CV
_this.SetParameter('HALF_W', 'DX / 2', '1', VAL_MEASUREMENT);   // equation, condition, type
_this.DX = 'dy / 2';                                        // property form: assigns an equation
var half = _this.Evaluate('(DX+dy)/2');                     // evaluate once, now
```
[help]

- The second `SetParameter` form stores an equation; its condition defaults to `'1'`. [help]
- Equations are CV text, case insensitive, and can only reference parameters, never JS `var`s: `_this.DY = 'DX + MY_VALUE'` is invalid when `MY_VALUE` is a `var`. [help]
- To bake the number in, compute it in JS (or use `Evaluate`) and write a value; to keep the link live, write an equation. [help]
- How CV decides that a string passed to `SetParameter` is an equation rather than text is not documented; shop code passes plain text with `VAL_TEXT` and equations without a type. [open] [shop]
- UCS:M equivalent: `X := expr` computes now, `X = expr` stores the expression. [help]

### 4.5 `ModifyParameter` (`PARMOD_*`, `PARSTYLE_*`)

| Constant | Value | `value` argument | Src |
|---|---|---|---|
| `PARMOD_DESC` | 1 | text of the new description (the prompt) | [help] [probed] |
| `PARMOD_TYPE` | 2 | one of the data type enumeration values (presumably `VAL_*`; not shown in the help) | [help] [open] |
| `PARMOD_STYLE` | 3 | one of the style constants below | [help] [probed] |
| `PARSTYLE_DEFAULT` | 0 | plain value shown in the Object Tree | [help] [probed] |
| `PARSTYLE_ATTRIBUTE` | 1 | a trigger prompted from the sidebar / Job / Room parameter tabs | [help] [probed] |
| `PARSTYLE_NOTE` | 2 | a note shown on the Notes pages, usable as CAD text look-up | [help] [probed] |

The standard recipe for a user attribute (identical in many shop scripts): [shop]

```javascript
if (!_this.HasParameter('GROOVE_W')) {
    _this.SetParameter('GROOVE_W', Imperial(6), VAL_MEASUREMENT);
    _this.ModifyParameter('GROOVE_W', PARMOD_DESC, 'Groove width');
    _this.ModifyParameter('GROOVE_W', PARMOD_STYLE, PARSTYLE_ATTRIBUTE);
}
```

### 4.6 Choice lists

- `CreateChoiceList(name, 'Description=value|Description=value', type)` creates a list on the parameter; the help's example is `'Medium=50|Big=99|Small=1'` with `VAL_INTEGER`. [help]
- `SetChoiceValue(name, value)` picks the item whose value matches, else the first item. [help]
- Probe: a list written with `;` (`'A;B;C'`) also created the parameter, and `SetChoiceValue(name,'B')` read back `0`. The help's `|` separated `description=value` form is trusted; the `;` form is unexplained. [probed] [open]
- No shop JS script uses `CreateChoiceList`; they use a plain integer attribute and describe the values in the prompt text (for example "1=outside, 2=inside"). [shop]
- UCS:M writes a list as a string value: `U_SIDE<int> = '<lst> Inside = 2 | Outside = 1'`. [shop]

### 4.7 Delete

- `RemoveParameter(name)` deletes a parameter from this object (probed as working). [help] [probed]
- UCS:M uses `Delete DX`. [help]
- Deleting the object itself: in UCS:M, `QTY = 0` deletes it; whether `_this.QTY = 0` does the same in JS is not known. [help] [open]

### 4.8 `Evaluate`, `EvaluateCondition`, `FormatText`

- `Evaluate(eq)` runs the CV expression engine with this object's parameters; it accepts UCS:M functions (`imp(60)`, `ABS()`), navigation (`:`, `::`, `Cab.`, `this.`) and monikers such as `DoorStyleID('name')`. [help] [probed] [shop]
- `EvaluateCondition(cond)` returns a bool: `_this.EvaluateCondition('DY > 5')`. [help]
- `FormatText('WIDTH{DX}')` substitutes `{parameter}` text; remember it printed millimetres in the probe. [help] [probed]
- Each `Evaluate` call costs a CV evaluation; store results in a `var`. [help]

### 4.9 UCS:M to UCS:JS map

| UCS:M | UCS:JS | Src |
|---|---|---|
| `DX = 5` | `_this.DX = 5;` (inches) or `_this.SetParameter('DX', 5)` | [help] |
| `MY_PARAM = 5` | `_this.SetParameter('MY_PARAM', 5)` | [help] |
| `A<int> = 3` | `_this.SetParameter('A', 3, VAL_INTEGER)` | [help] |
| `A<desc> = 'Prompt'` | `_this.ModifyParameter('A', PARMOD_DESC, 'Prompt')` | [help] |
| `A<style> = 1` | `_this.ModifyParameter('A', PARMOD_STYLE, PARSTYLE_ATTRIBUTE)` | [help] |
| `A<style> = 2` | `... PARSTYLE_NOTE` | [help] |
| `A<lst>` list | `_this.CreateChoiceList('A', 'Prompt=1\|Other=2', VAL_INTEGER)` | [help] |
| `If A == null Then` | `if (!_this.HasParameter('A'))` or `GetParameterValue('A') == null` | [help] [shop] |
| `Delete A` | `_this.RemoveParameter('A')` | [help] |
| `If Cab.DX > 30 Then` | `if (_cab.DX > 30)` | [help] |
| `this.DOR.S_DSLAB.DX` | `_this.GetParameterValue('this.DOR.S_DSLAB.DX')` (path form) | [shop] |
| `Imp(x)` | `Imperial(x)` | [help] |
| `For Each AS\|FS Part` | apply condition in the UCS dialog | [help] |
| `Public P<meas> = 4` | Public Variables panel, then `P` is a JS `var` | [help] |
| `Dim R As New Route` | `_this.CreateChild(OBJ_ROUTE, 'R')` | [help] |
| `If Cab.ConstID = AsmConstID('Frameless') Then` | `_cab.GetParameterValue('CONSTID') == _this.QueryID(ID_ASSEMBLYCONSTRUCTION, 'Frameless')` | [help] |

---

## 5. Tree traversal

### 5.1 Climbing

```javascript
var parent = _this.GetParent();          // null at the top
var cur = _cab;
for (var lvl = 0; lvl < 8; lvl++) {      // climb with a bound, never an open loop
    cur = cur.GetParent();
    if (cur == null) break;
}
```
- `GetParent()` returns the parent or `null`. [help]
- A cabinet climbs `cabinet, Front/Back Face, WALL, Room, Job`. [probed]
- A shop script finds the wall as the first ancestor whose `DX` is at least the cabinet's and whose `DY > 0`. [shop]
- When no wall is found the cabinet is probably being edited on its own (Cabinet Edit Mode): leave it untouched. [shop]

### 5.2 Going down

- `GetChildren()` for a basic cabinet gives `[Case, Interior, Face]`. [help]
- `GetChildren('Face')`, `GetChildren('AS|FS')`, `GetDescendants('AS')`: filters take full names, `?`, `*`, and `|` separated alternatives. [help]
- `GetFirstChild()` then `GetNextSibling()` until `null` is the plain-JS alternative and was "confirmed working" on a cabinet (Case, Interior, Face, DOR_OPEN, DWR_OPEN, parts under Case/Interior). [shop]

```javascript
function findChild(parent, name) {       // first direct child with that NAME
    var c = parent.GetFirstChild();
    while (c != null) {
        if (c.NAME === name) return c;
        c = c.GetNextSibling();
    }
    return null;
}
```
[shop]

- Same-name siblings are addressed by `@n` in paths (`Cab.Face.DWR_OPEN@2`), 1-based, the first one carrying no suffix. [shop]
- Names such as `Face2` / `Interior2` for further sections are the tree's own naming; see `02-object-tree.md`. [open]

### 5.3 The returned collection is a .NET `List`, not an array

- The help says so: "this will return a .NET List object and not the native JavaScript array". [help]
- Size is `.Count`. [probed] [shop]
- Items: `.Item(i)` (used by shop code) and `[i]` (verified in the probe) both worked. [shop] [probed]
- `.length` is `undefined`, so `for (i = 0; i < r.length; i++)` runs zero times with no error; this wasted several iterations of a real script. [shop]
- `.forEach`, `.map` and similar array methods are not documented for it; copy to an array first. [open]

```javascript
function toArray(list) {                 // .NET List -> JS array   [shop]
    var out = [];
    if (list == null) return out;
    for (var i = 0; i < list.Count; i++) {
        var item = list.Item(i);         // .Item(i) is a .NET call; list[i] also worked in the probe
        if (item != null) out.push(item);
    }
    return out;
}
var shelves = toArray(_cab.GetDescendants('AS'));
```

### 5.4 Pitfall: operations are not reachable from their parent part

Operations are the machining records on a part (`LEFHBORE`, `_DGVBORE1..5`, `HOLEMASTER`, `LBORE`, `CABHOLE`, `ROUTE`, `Dado` ...). Evidence:

| Way to reach them | Result | Src |
|---|---|---|
| `part.GetChildren()` on a part that visibly has operations in the CV Manager tree | returned only true sub-assemblies such as `_BORECONN`; the operations never appeared | [shop] |
| `part.GetDescendants()` | 0 items | [shop] |
| `part.GetFirstChild()` / `GetNextSibling()` walk | 0 items | [shop] |
| `GetParameterValue('this.LEFHBORE.REPT')` / `Evaluate('this.LEFHBORE.X')` for a stored operation, from a JS script | a test script exists but its result was not recorded | [open] |
| the same dotted read in a UCS:M script (`this._DGVBORE1.S_CL`) | works | [shop] |
| a route this same JS script created itself with `CreateChild(OBJ_ROUTE, 'N')`, read back with `Evaluate('this.N.X')` | works; `FindAssembly('N')` often returned `null` for it | [shop] |

Why: an operation may be a stored child, a record projected from a neighbour or from hardware, or not an object at all until CV materialises it at load (`06-shapes-cad-ops.md` section 3). [measured] [analysis]
**Workaround:** attach the script to the operation itself and climb: in UCS:M an operation is a valid For Each target (`For Each _DGFRVBORE | LBOREMASTER | HOLEMASTER Operation`, `For Each * Operation`); in JS, name the operation code in the UCS dialog's apply condition, then read it as `_this` and reach its part with `_this.GetParent()`. [shop] [help]
Whether the JS dialog accepts an operation code as an apply target is expected from the wildcard rule but has no shop example. [open]
Creating `Hardware` from a script that runs on an operation is reported as failing; the same code attached to the owning part works. That report comes from earlier working notes and was not reproduced. [open]

---

## 6. Creating objects

### 6.1 `CreateChild`

```javascript
var dado = _this.CreateChild(OBJ_DADO, 'GROOVE1', 'Door groove');   // returns the NEW object
if (dado == null) return;               // null = refused (licence, wrong parent, wrong type)
dado.X = 0; dado.Y = Imperial(30);      // properties on the child
```
- `CreateChild(long type, string name[, string description])` creates a child of the object it is called on and returns that child. [help]
- The child is a normal assembly object: set `X Y Z DX DY DZ AX AY AZ VISIBLE` as properties and the rest with `SetParameter`. [shop]
- Always test the return for `null`: a probe call `CreateChild(1, ...)` on a cabinet returned `null`. [probed]
- Set position and size first, then the shape (for shaped routes), as the last step. [shop]
- Children created by a UCS are temporary on parts: they are removed and recreated at each build. [help] [analysis]

### 6.2 The `OBJ_*` table (29 constants, help order)

Values (where known) come from the probe; the help lists names only. [help] [probed]

| Constant | Value | What it makes (UCS:M name: `Dim` type, or For Each class where noted) | Src |
|---|---|---|---|
| `OBJ_ASSEMBLY` | 1 | assembly (`Assembly` is a For Each class, not a `Dim` type) | [help] [probed] |
| `OBJ_OPENING` | 2 | opening (`Opening`, For Each class) | [help] [probed] |
| `OBJ_PART` | 3 | board (`Part`) | [help] [probed] |
| `OBJ_DOOR` | 4 | door (`Door`) | [help] [probed] |
| `OBJ_DRWFRONT` | 5 | drawer front (`DrwFront`) | [help] [probed] |
| `OBJ_MOLDING` | 6 | molding (`Molding`) | [help] [probed] |
| `OBJ_NGACSRY` | - | non-graphic accessory (`NGAcsry`) | [help] |
| `OBJ_HARDWARE` | - | hardware (`Hardware`, "must be used with Connectors" in UCS:M) | [help] |
| `OBJ_PULL` | - | `Pull` | [help] |
| `OBJ_GUIDE` | - | `Guide` | [help] |
| `OBJ_HINGE` | - | `Hinge` | [help] |
| `OBJ_HINGEPLATE` | - | `HingePlate` | [help] |
| `OBJ_OPERATION` | - | `Operation` (For Each class) | [help] |
| `OBJ_HOLE` | 14 | `Hole` | [help] [probed] |
| `OBJ_HOLEMASTER` | - | master hole (`HoleMaster` For Each / `MHole` Dim, by name) | [help] [open] |
| `OBJ_DEPDADO` | - | dependent dado (`DadoEx`, by name) | [help] [open] |
| `OBJ_DEPDADOMASTER` | - | master dependent dado (`DadoExMaster` / `MDadoEx`, by name) | [help] [open] |
| `OBJ_DADO` | 18 | `Dado` | [help] [probed] |
| `OBJ_DADOMASTER` | - | master dado (`DadoMaster` / `MDado`, by name) | [help] [open] |
| `OBJ_LINEBORE` | 20 | `Linebore` | [help] [probed] |
| `OBJ_LBOREMASTER` | - | master line bore (`LBoreMaster` / `MLineBore`, by name) | [help] [open] |
| `OBJ_BLINDDADO` | - | blind dado (`BlindDado` / `MBlindDado`, by name) | [help] [open] |
| `OBJ_DOVETAIL` | - | `DoveTail` | [help] |
| `OBJ_IJOINT` | - | `IJoint` | [help] |
| `OBJ_CONNECTION` | 25 | `Connection` | [help] [probed] |
| `OBJ_ROUTE` | 26 | `Route` | [help] [probed] |
| `OBJ_ACAMDWG` | - | `ACAMDwg` | [help] |
| `OBJ_LINE` | 28 | `Line` | [help] [probed] |
| `OBJ_ARC` | 29 | `Arc` | [help] [probed] |

The UCS:M names are from the Functions and Operators page (the `Dim` list has 26 types; the For Each list adds `Assembly`, `Opening`, `Operation` and the `...Master` classes); pairing a JS constant with a UCS:M name by similar spelling is an inference, marked `[open]` where the names differ. [help] [open]
An unnumbered gap (7, 8, 9, 10-13, ...) in the probed values means the probe did not list that constant. [probed]
Shop scripts create dados as `OBJ_DADO` but name them `DADOEX1...`; whether CV makes a plain or an extended dado is not known. [shop] [open]

### 6.3 What may be created under what (evidence)

| Child | Parent | Result | Src |
|---|---|---|---|
| `OBJ_DADO` | a door or drawer part | works (several scripts, names `DADOEX<n>`, `BendDADO<n>`) | [shop] |
| `OBJ_ROUTE` | door, drawer front, roll-out front parts | works; shape added with `SetShape` | [shop] |
| `OBJ_PART` | the help's example `CreateChild(OBJ_PART, 'FS', 'JS Fixed Shelf')` | named in the help; parent not stated | [help] |
| `OBJ_ASSEMBLY` | a cabinet | returned `null` | [probed] |
| `OBJ_HOLE`, `OBJ_LINEBORE`, `OBJ_LINE`, `OBJ_ARC` | parts | exist as constants; no shop JS example (UCS:M shop scripts make `Hole`, `Linebore`, `Dado`, `Pull`) | [help] [shop] [open] |
| `OBJ_HARDWARE`, `OBJ_PULL`, `OBJ_HINGE` ... | part | no shop JS example; UCS:M creates hardware and says it "must be used with Connectors" | [help] [shop] [open] |
| anything | an operation | reported not to work for hardware; not reproduced | [open] |
| any object | a top-level object (cabinet, counter top) | modifications are more permanent than on parts | [help] |

### 6.4 Naming and rebuild stability

- Give every created child a deterministic name: a fixed prefix plus the loop counter (`'DADOEX' + n`, `'BendDADO' + n`). [shop]
- A shop script that must replace its own earlier child first looks it up by name and calls `.Remove()` on it, then creates it again. [shop]
- Whether CV matches or reuses children by name between builds is not documented. [open]
- The engine matches user-modified parts by PID, not by name, so a name is for you and for the user, not for CV's merge. [analysis]
- Never build a name from the date, a random number or the current child count of something your script itself keeps changing. [open]

---

## 7. Classification constants and lookups

### 7.1 `ASM_CLASS_*` (`_this.CLASS`, `_cab.CLASS`)

`ASM_CLASS_BASE`=1 `UPPER`=2 `TALL`=3 `VANITY`=4 `APPL`=5 `ACSRY`=6 `DECORATIVE`=7 `TOP`=8 `MOLDING`=9 `WALL`=10 `WALLFACE`=11 `FLOOR`=12 `CEILING`=13 `DOOR`=14 `CLOSET`=21 `CLOSETBASE`=22 `CLOSETUPPER`=23 (all prefixed `ASM_CLASS_`); `NG_ACSRY`, `SPLASH`, `USER_LIGHT`, `FIXTURE`, `BATH` are listed by the help without values. [help] [probed]

Values are from the probe; the help lists names. [help] [probed]
One shop script's comment states `BASE=0, UPPER=1`; that comment is stale (the script compares names, never numbers) and the probe's 1-based values are trusted. [shop] [probed]
Always compare against the constant, never against a literal number.

### 7.2 `ASM_TYPE_*` (`_this.TYPE`)

`STANDARD=1 BLINDR=2 BLINDL=3 CORNER45=4 CORNER90=5 FILLER=6 DESK=7 HOOD=8 REFER=9`, `SINK=17`, `MICRO=18` (probed values); the help additionally lists, without values: `VALANCE UCVALANCE APPLGARAGE DISHWASHER TRASHCOMP RANGE COOKTOP WINDOW EDOOR PICTURE TOEASSEMBLY MISC CLOSET PART OPENING TWALL CONTAINER ELECTRICAL PLUMBING OVEN WASHDRY TUB SHOWER TOILET BATHSINK SPLASH TOP CLOSET_VERT CLOSET_HORZ CLOSET_DOOR_DWR` (each prefixed `ASM_TYPE_`). [help] [probed]
Example from the help: `if (_cab.TYPE == ASM_TYPE_STANDARD)`. [help]

### 7.3 End types `ASM_END_*`

`FINISHED UNFINISHED EXTENDED RETURN APPL_FE APPL_DOOR PANELIZED CLIPPED RADIUSED ANGLED` (prefixed `ASM_END_`); the help gives names only, no values and no member that takes them. [help] [open]
End types are set on a cabinet through the `ETL` / `ETR` parameters (a Pre-Build case); look them up with `python tools/ucs.py param ETL`. [help]

### 7.4 `ID_*` query constants and their lookup functions

`QueryID(type, name)` returns the database ID of a named resource, `0` when nothing was found. [help]
The probe on a sandbox database returned `0` for everything it tried (check for `0` and handle it); shop scripts call it with real schedule names. [probed] [shop]
`ID_DOORSTYLE=7` and `ID_MATERIAL=14` are the only probed values. [probed]

Each `ID_*` constant pairs with a UCS:M moniker of the same name: `ID_ASSEMBLYCONSTRUCTION`/`AsmConstID(`, `ID_MATERIAL`/`MaterialID(`, `ID_DOORSTYLE`/`DoorStyleID(`, `ID_TOPCONSTRUCTION`/`TopConstID(`, `ID_DRAWERCONSTRUCTION`/`DrawerConstID(`, `ID_ROLLOUTCONSTRUCTION`/`RollOutConstID(`, `ID_IJOINT`/`IJointID(`, `ID_FINISH`/`FinishID(`, `ID_TEXTURE`/`TextureID(`, plus the schedule types `ID_ASEMBLYESCHEDULE` (spelled so in the help), `ID_CLOSETRODSCHEDULE`, `ID_COLORSCHEDULE`, `ID_DOORSCHEDULE`, `ID_DRAWERSCHEDULE`, `ID_GUIDESCHEDULE`, `ID_HINGESCHEDULE`, `ID_MOLDINGSCHEDULE`, `ID_PULLSCHEDULE`, `ID_ROLLOUTSCHEDULE`, `ID_ROOMSCHEDULE`, `ID_SLIDERAILSCHEDULE`, `ID_TOPSCHEDULE`, `ID_WIREBASKETSCHEDULE`, each with the moniker `<Name>ScheduleID(` (for example `PullScheduleID(`, `AsmScheduleID(`). `ID_CONNECTION` has no moniker. [help]

Monikers are listed on the UCS code editor page; the pairing is by name, and `AsmScheduleID` for the misspelt constant is an inference. [help] [open]
Two ways to get the same ID: `_this.QueryID(ID_PULLSCHEDULE, 'Name')`, or `_this.Evaluate("PullScheduleID('Name')")` (the `DoorStyleID` form is used in shop scripts). [help] [shop]
Compare an object's own ID with the queried one: `_this.GetParameterValue('this._STYLEID') == wantedID`. [shop]

### 7.5 Other constants (full tables in `06-shapes-cad-ops.md`)

`AXIS_XY=1 AXIS_XZ=2 AXIS_ZY=3`; `ASM_SIDE_*`, `DOOR_SIDE_*`, `TOP_SIDE_*` (shape edge types); `CAD_*` (line type, weight, text alignment, arrows, dimension text position). [help] [probed]

---

## 8. `_cvSystem`, `_cvMath`, `_cvString`, globals, libraries

### 8.1 Global functions

| Signature | Meaning | Src |
|---|---|---|
| `alert(string message)` | same as `_cvSystem.Alert` | [help] |
| `Imperial(double value)` | same as `_cvMath.Imperial` | [help] |
| `Metric(double value)` | same as `_cvMath.Metric` | [help] |

Also present as globals: `_this`, `_cab` (only when a job is open), `_cvSystem`, `_cvMath`, `_cvString`, `JsonConvert` (`SerializeObject`, `DeserializeObject`), `ExtendedHostFunctions` (.NET/COM object creation; reflection is blocked), and engine plumbing (`EngineInternal`, `hostArr`, `logMessage`, `ResultMessage`, `MessageType`). [probed]

### 8.2 `_cvSystem`

| Signature | Returns | Meaning | Example | Src |
|---|---|---|---|---|
| `Alert(string message)` | void | message box | `_cvSystem.Alert('Hello ' + name)` | [help] |
| `CopyToClipboard(string text)` | bool (true on success) | copy text to the clipboard | `_cvSystem.CopyToClipboard('Hello World!')` | [help] |
| `CreateObject(string class)` | object or `null` | create an object; `'cvShape'` needs xShaping and returns `null` if unlicensed | `_cvSystem.CreateObject('cvShape')` | [help] |

The help says "currently only one object type is supported" (`cvShape`), yet its CAD pages create `cvLine`, `cvArc`, `cvCircle`, `cvRect`, `cvText`, `cvTextBox`, `cvDimension`, `cvLeader`, `cvSymbol` the same way and shop scripts do too; the CAD pages are trusted. [help] [shop]

### 8.3 `_cvMath`

| Signature | Returns | Meaning | Src |
|---|---|---|---|
| `Degrees(double value)` | double | angle to degrees | [help] |
| `Radians(double value)` | double | angle to radians | [help] |
| `Epsilon()` | double (1.19e-04) | CV's floating point tolerance | [help] |
| `Imperial(double value)` | double | `value / 25.4` | [help] |
| `Metric(double value)` | double | `value * 25.4` | [help] |
| `isEQ(double value1, double value2)` | bool | equal within Epsilon | [help] |
| `isGT(double value1, double value2)` | bool | greater than within Epsilon | [help] |
| `isGTE(double value1, double value2)` | bool | greater or equal within Epsilon | [help] |
| `isLT(double value1, double value2)` | bool | less than within Epsilon | [help] |
| `isLTE(double value1, double value2)` | bool | less or equal within Epsilon | [help] |
| `isZero(double value)` | bool | zero within Epsilon | [help] |

The help misspells some parameter names (`vlaue1`); the signatures above are repaired. [help]

### 8.4 `_cvString`

| Signature | Returns | Meaning | Example | Src |
|---|---|---|---|---|
| `FieldString(string value, int field)` | string | the n-th field of a comma list (1-based) | `_cvString.FieldString('ab,cd,ef,gh', 3)` is `ef` | [help] |
| `isEQ(string value1, string value2[, bool case])` | bool | equal, case ignored unless `case` is true | `_cvString.isEQ('abc', 'ABC')` is true | [help] |
| `isEQN(string value1, string value2, int chars[, bool case])` | bool | first `chars` characters equal | `_cvString.isEQN('abc123', 'ABC', 3)` is true | [help] |
| `isEQWC(string value1, string value2[, bool case])` | bool | wildcard match, `*` many, `?` one | `_cvString.isEQWC('abcd', 'A*D')` is true | [help] |

For `isEQN` the help text marks `chars` optional in the signature line and required in the parameter table; treat it as required. [help] [open]

### 8.5 JavaScript libraries (shared code)

- A library is created in the UCS dialog's **Libraries** tab, and is available to every UCS:JS. [help]
- It is written as the body of a JavaScript class of methods (`area(width, length) { return width * length; }`). [help]
- The library's name, lower-cased and prefixed with an underscore, is the class name used to call it: a library named `Math` is `_math`. [help]
- Call it as `_math.area(w, l)`. [help]

```javascript
var width = _this.GetParameterValue('DX');
var length = _this.GetParameterValue('DY');
_this.SetParameter('MYAREA', _math.area(width, length));   // [help] library named Math
```
- The help calls the methods static. Whether a library method may use `_this` / `_cab` directly or must receive them as arguments is not stated, so pass them in. [help] [open]
- No shop script uses a library (they declare their helper functions in the script itself). [shop]
- Libraries are not CAD/shape specific; the lint tool does not know your library's names, so expect `hint`/`warning` lines for them.

---

## 9. Rebuild safety and a debugging recipe

### 9.1 What a build does to a UCS's output

- Before each UCS run, CV deletes every UCS-created parameter (engine flag 0x8000, "MacroGenerated") and every UCS-created child (flag 0x20000), then runs the UCS again. [analysis]
- Macro equations on other parameters are popped and re-applied by the UCS. [analysis]
- Only user edits, attributes and notes survive; parameters that carry the 0x0400 / 0x1000 / 0x2000 / 0x4000 flags are "MustPreserve" on a regenerated part. [analysis]
- Parts of a regenerated cabinet are deleted and recreated each build: size, position, banding, hardware and machining. [analysis]
- **Top-level objects (cabinet, counter top) are not rebuilt**; UCS changes on them are "more permanent", and that applies to shapes, added parameters and anything else. [help]
- Therefore a script on a top-level object must be idempotent, and "extreme care" is needed with CAD, because adding CAD every run duplicates it. [help]

### 9.2 Rules

1. **Repeatable:** run the script twice in a row and the result must be identical. Do not rely on a value that your own previous run wrote, unless you wrote it to a top-level object on purpose. [help] [analysis]
2. **Guard creation:** `if (!_this.HasParameter(n)) { SetParameter... }` for attributes, so the user's value is not overwritten each build. [shop]
3. **Put user-editable attributes where they survive.** A top-level object keeps them; whether a part-level attribute keeps a user's edit after the part is rebuilt depends on the preserve flags and was not tested for UCS-created attributes. [help] [open]
4. **Remove before redrawing:** `RemoveCAD(axis)` first (section 6 of `06`); `SetShape` replaces an existing shape atomically, so a script that is about to `SetShape` need not call `RemoveShape` first (and one shop script deliberately does not). [shop]
5. **Trigger flags for one-shot work on a top-level object:** create an attribute (e.g. `U_APPLY`, default 0), run the work only when it is on, then set it back to 0 so later rebuilds leave the user's edits alone. [shop]
6. **Name deterministically** (6.4); remove a same-named child before re-creating it where the parent is top-level. [shop]
7. **Order matters:** a UCS that changes construction (shape of a cabinet, end types, back type) must be Pre-Build; one that adds, modifies or deletes parts must not. [help]
8. **Never act in the wrong context:** guard with `CLASS`/`TYPE` (`return` early) so accessories, counters and walls are skipped; skip silently in Cabinet Edit Mode. [shop]
9. **Convert units at the boundary** (section 3).
10. **No clipboard or `alert` in normal operation.** [shop] [help]

### 9.3 Debugging recipe

1. Narrow the apply condition (with the OBJECT parameter if you use `*`), so that few objects run it. [help]
2. Add a collector at the top of the script: `var DBG = []; function dbg(m) { DBG.push(m); }`. [shop]
3. Log `_this.NAME`, `_this.TYPE`, `_this.DX/DY/DZ` (convert to mm with `* 25.4`), and each decision. [shop]
4. Wrap the body in `try { ... } catch (ex) { dbg('ERROR ' + ex); } finally { _cvSystem.CopyToClipboard(DBG.join('\n')); }`. [shop]
5. Trigger a rebuild, paste the clipboard into a text editor. [shop]
6. For a shape, copy `shape.ToXML()` the same way and check `shape.Check(true, false)` (0 means valid). [help] [shop]
7. To inspect an unknown part, dump all three traversals (`GetChildren`, `GetDescendants`, `GetFirstChild/GetNextSibling`) side by side; this is how the unreachable operations were found. [shop]
8. Remove the clipboard call once the script works. [shop]
9. For step-through debugging use VS Code (section 1.5). [help]
10. Do not "test" a mutating method by calling it with no arguments: a zero-argument probe of `RemoveShape()` executed it. [probed]

---

## 10. Annotated example

Applies to a door part (set the apply condition in the UCS dialog; type Add; not Pre-Build). It adds a user attribute pair and, when switched on, one horizontal groove near the top of the door. Assembled from `[help]` and `[shop]` idioms; **not run in CV**.

```javascript
// Door groove: adds one horizontal groove near the top of the door when GROOVE_ON = 1.
// UCS:JS, type Add, apply to the door part, not Pre-Build.   [shop pattern]

// 1. user attributes, created once, never overwritten            [shop]
if (!_this.HasParameter('GROOVE_ON')) {
    _this.SetParameter('GROOVE_ON', false, VAL_BOOL);
    _this.ModifyParameter('GROOVE_ON', PARMOD_DESC, 'Add groove');
    _this.ModifyParameter('GROOVE_ON', PARMOD_STYLE, PARSTYLE_ATTRIBUTE);
}
if (!_this.HasParameter('GROOVE_W')) {
    _this.SetParameter('GROOVE_W', Imperial(6), VAL_MEASUREMENT);   // 6 mm, stored in inches
    _this.ModifyParameter('GROOVE_W', PARMOD_DESC, 'Groove width');
    _this.ModifyParameter('GROOVE_W', PARMOD_STYLE, PARSTYLE_ATTRIBUTE);
}

// 2. read once, into vars                                         [help]
var on = _this.GetParameterValue('GROOVE_ON');
var isOn = (on == true || on == 1 || on === '1' || on === 'true');   // bool may arrive in 4 shapes [shop]
if (!isOn) return;

var width = _this.GetParameterValue('GROOVE_W');         // inches
var topGap = Imperial(30);                               // 30 mm below the top edge
var doorDX = _this.DX;                                   // inches
var doorDY = _this.DY;

// 3. create the groove with a deterministic name                  [shop]
var dado = _this.CreateChild(OBJ_DADO, 'GROOVE1', 'Door groove');
if (dado == null) return;                                // CreateChild can return null [probed]

dado.X = Imperial(-8);                                   // start 8 mm outside the door
dado.Y = doorDY - topGap - width;
dado.Z = 0;
dado.DX = doorDX + Imperial(16);                         // run through both edges
dado.DY = width;
dado.DZ = Imperial(5);                                   // 5 mm deep
dado.AX = 0;
dado.AY = 0;
dado.AZ = 0;
dado.VISIBLE = true;
dado.SetParameter('_FACEWP', 1, VAL_INTEGER);            // plane 1 = Face [help]
```
Line by line: steps 1 and 2 are the attribute recipe and the early-return idiom; step 3 repeats on every build because the old child is removed by CV before the next run, so no existence check is needed on a part. [analysis]
The dado orientation for a groove across the door width (a long side along X) is the simplest case; for a groove along the door height, the shop scripts use `AZ = -90` with the sizes swapped. [shop]

## 11. Cheat sheet

```text
Objects      _this (For Each object)  _cab (current assembly)  _cvSystem  _cvMath  _cvString
Units        inches in/out.  Imperial(mm) -> in.  Metric(in) -> mm.  Angles in degrees.
Properties   NAME DESC COMMENT CLASS TYPE X Y Z DX DY DZ AX AY AZ QTY VISIBLE BAND REPT SPCNG _EDGWP TOOLID IJNT IJLOCAL _CONNID
Read         GetParameterValue(n[,local])  HasParameter(n)  Evaluate(eq)  EvaluateCondition(c)  FormatText(f)
Write        SetParameter(n, v[, VAL_*])   SetParameter(n, 'equation'[, cond][, VAL_*])   RemoveParameter(n)
Attribute    SetParameter + ModifyParameter(n, PARMOD_DESC, 'text') + ModifyParameter(n, PARMOD_STYLE, PARSTYLE_ATTRIBUTE)
Tree         GetParent()  GetChildren([f])  GetDescendants([f])  GetFirstChild()  GetNextSibling()  FindAssembly(path)
List         .Count  .Item(i)  [i]   (NOT .length)
Create       CreateChild(OBJ_*, name[, desc]) -> new child or null
IDs          QueryID(ID_*, name) -> 0 if not found    Evaluate("DoorStyleID('x')")
Shape / CAD  GetShape  SetShape  RemoveShape  IsShaped  /  AddCAD  RemoveCAD   (06-shapes-cad-ops.md)
Rules        case sensitive; no For Each in code; no var in equations; guard creation; RemoveCAD first; Pre-Build only for construction
```

## 12. Not known

- Whether `GetParameterValue` / `Evaluate` with a dotted path reaches a stored operation from its parent part in UCS:JS. [open]
- Whether the UCS dialog accepts an operation code as a JS apply target, and whether `OBJ_HARDWARE` works from a part-level JS script. [open]
- How `SetParameter` tells an equation string from a text value; what `PARMOD_TYPE` accepts. [open]
- Whether `FormatText` output follows the display unit; whether `_this.QTY = 0` deletes an object. [open]
- Whether CV matches children by name across builds; whether a UCS-created part attribute keeps a user edit after rebuild. [open]
- Whether libraries may use `_this`/`_cab` directly. [open]
- Values of most `ASM_TYPE_*`, `ASM_END_*`, `ID_*` and the missing `OBJ_*` constants. [open]
- Whether `.forEach` / `for...of` work on a returned .NET list. [open]



