# 08 - Menus: install a script, create its parameters, test it (Cabinet Vision 2026)

Audience: AI agents that answer a cabinetmaker's request with a UCS script **plus** the steps a person follows in the program. This guide is the source for those steps.

Tags: `[help]` = stated in the official help (page named in each section's "Sources"). `[shop]` = seen only in one working shop's exported files, not in the help. `[open]` = not stated in anything read; said plainly, not guessed. Where the help shows a screenshot that this guide's author could not see, only what the surrounding text establishes is written, and the rest is `[open]`.

Conventions: UI labels are in **bold**, spelled as the help spells them. "System Level" = the Welcome screen that appears when the program starts. [help]

Hard rule for agents: the help names few buttons. Where a step says "the control that does X", the help does not name it; tell the user what it should do and ask them to report what the button is called on their screen. Never invent a button name.

---

## 1. Where things live

### 1.1 The levels

1. The core of the program is set up in levels: System, Job, Room, Assembly (cabinet), Part, Operation. [help]
2. When a Job is started, the System files are copied into the Job Level and become part of the Job file. [help]
3. A change at one level affects only that level: one Job does not affect another, one Room not another Room, one Assembly not another Assembly, one Part not another Part. [help]
4. When the program looks for an instruction it starts at the lowest level and moves up, and stops at the first place it finds it. [help]
5. Parameters are stored as high in the tree as possible, so one parameter can affect many objects and an override can be stored at a lower level. [help]
6. When an equation uses a parameter, the program looks on that object, then on its parent, and so on to the top of the tree; the first one found wins. If none is found the result is 0. [help]
7. The help names four places where overrides are made without the Object Tree: Job Level, Room Level, Assembly Level, Part Level. [help]
8. User Created Standards (UCS) are for all jobs: they are edited at System Level (or from inside a job) but are stored with the system data, not in one job. [help]
9. `CVData.mdf` is where Construction Methods, Materials, Material Schedules, UCSs, Intelli-Joints, Object Catalogs and other setup data are stored. [help]

### 1.2 Menus that matter for UCS work

| Where | Item | What it is for |
|---|---|---|
| System Level, **Utilities** tab | **Parameters** | Define custom Attributes / Notes, or default values of System Parameters (section 2). [help] |
| System Level, **Utilities** tab | **User Created Standards** | List, create, order, enable, edit UCSs (section 6). [help] |
| System Level, **Utilities** tab | **Debug User Created Standards** | Debug UCS:JS with Visual Studio Code (section 8). [help] |
| System Level, **Utilities** tab | **Setup Package** | Export / import packages that can contain Parameters and User Created Standards. [help] |
| System Level, **Utilities** tab | **Backup Utility**, **Briefcase** | Backup of settings; network disconnect. Not needed for UCS authoring. [help] |
| System Level, **File** > **New** | **Job Properties** window | First window of a new job; carries the Job and Room Attributes / Notes tabs. [help] |
| System Level, **File** > **Preferences** (also **Preferences** on the Welcome screen) | **UCS Options** | Four UCS switches (section 8). [help] |
| Room Level, **Properties** tab | **Job Properties**, **Room Properties** | Edit job- and room-level values, including Attributes and Notes. [help] |
| Room Level, **Utilities** tab | **User Created Standards** | Same UCS window as at System Level. [help] |
| Room Level, **Utilities** tab | **Update Job** | Pull System Level changes (including System Parameters) into the open job. [help] |
| Room Level sidebar | **Object Tree** tab (hot key Alt+O) | View and edit parameters of Room, Assembly, Part. [help] |
| Room Level, right-click an Assembly | **Edit** (or double-click) | Go to the Assembly Level. [help] |
| Room Level, right-click an Assembly | **Properties** | Assembly Properties: **General**, **Comment**, **Finishes**, **Legs**, **Overrides**, **Notes**, **Parameters** tabs. [help] |
| Assembly Level, **Utilities** > **User Created Standards** | UCS window from inside a job | Reached after double-click / right-click **Edit** on the Assembly, then one of the three orthographic views. [help] |

The exact name of the ribbon group that holds **Parameters** is not shown in text; the help files for it live in a folder called "Tools Group" and the Setup Package page says "Utilities Tab | Setup Package". [help] The on-screen group label is `[open]`.

### 1.3 "I want to... -> go to..."

| I want to | Go to |
|---|---|
| Add a question that every new job asks once | **Parameters**, Class **Job**, Style **Attribute** (2.3) [help] |
| Add a question per room | **Parameters**, Class **Room**, Style **Attribute** (2.4) [help] |
| Add a question on every cabinet (or only base / wall / tall...) | **Parameters**, Class **Cabinets** or a per-type class (2.5) [help] |
| Add free text that can print in CAD tables | **Parameters**, Style **Note** (2.6) [help] |
| Make the script create its own question | `<style>` / `<desc>` inside the UCS (section 4) [help] |
| Give a drop-down instead of a typed value | Choice list (section 3) [help] |
| Look at or hand-edit one parameter on one object | Object Tree (section 5) [help] |
| Make a script run on many cabinets | **User Created Standards** (section 6) [help] |
| Change how the cabinet is built (back type, end type) from a script | Tick **Pre-Build** (section 7) [help] |
| Change a System-Level setting inside a job that already exists | **Update Job** (3.5) [help] |
| Carry a UCS or parameter to another computer | **Setup Package** (6.9) [help] |
| See which UCS changed a parameter on a cabinet | Assembly **Properties** > **Parameters** tab (8.4) [help] |

Sources: `Introduction\Getting_Started\how_it_all_comes_together.htm`, `Tips_Tricks_FAQs\UCS\A_Breakdown_on_UCSs.htm`, `System_Level\Ribbonbar\Utilities_Tab\SL_Utilities_Tab.htm`, `System_Level\Ribbonbar\Utilities_Tab\Tools_Group\SL_Setup_Package.htm`, `Room_Level\Ribbonbar\RL_Properties_Tab.htm`, `Room_Level\Ribbonbar\Utilities_Tab\RL_Update_Job.htm`, `Room_Level\Right_Click_Options\RLRC_On_One_Assembly.htm`, `Introduction\File_Menu\Preferences.htm`, `Job_Level\JL_Creating_Jobs.htm`, `Tips_Tricks_FAQs\The_Databases\CVData_mdf.htm`, `Tips_Tricks_FAQs\Computer_Specific\Transfer_Standards.htm`.

---

## 2. Create a parameter by menu

### 2.1 The Parameters dialog

Purpose: establish your own Custom Parameters (Attributes or Notes) or the default values of System Parameters (Attributes); they can trigger UCSs, Object Intelligence, or add Notes. There are six values to set. [help]

| Field | Meaning | Allowed values | Advice |
|---|---|---|---|
| **Prompt** | A user-friendly name for other users. It is the text the user sees on the Attributes tab for the Class (Job / Room / Cabinet) or in the sidebar. [help] | Free text. | Write it as a question or label a cabinetmaker understands. [help: "user friendly prompt"] |
| **Parameter** | The name. It is shown in the Object Tree and is what UCSs use to check or set the value. [help] | Free text; `U_` prefix recommended, "only a recommendation". [help] | Always use `U_` plus a short upper-case name. Names in UCS:M are case-insensitive. [help] |
| **Value** | The default value. A choice list can be defined here too. [help] | A value of the chosen Type, or `<lst>Prompt=value\|Prompt=value...` (section 3). [help] | Measurements: type units explicitly (`12in`, `300mm`) as the Object Tree accepts them; whether this dialog accepts the same is `[open]`; real exported parameter files contain `200mm`, `0mm`. [shop] |
| **Type** | The type of the value. [help] | **Measurement**, **Degrees**, **Integer**, **Boolean** (True/False), **Decimal**, **Text**. [help] | Boolean for yes/no questions; Integer for list codes; Text for words. |
| **Class** | Which level the parameter is placed in. [help] | **Job**, **Room**, **Cabinets**, **Base Cabinet**, **Wall Cabinet**, **Tall Cabinet**, **Vanity**, **Closets**, **Closet Standard**, **Closet Shelf (Horizontal)**, **Closet Panel (Vertical)**. [help] | Whether **Cabinets** covers every cabinet type, or only types without their own class, is not stated. `[open]` |
| **Style** | Whether the parameter defines an Attribute or a Note. [help] | **Attribute**, **Note**. [help] | A parameter defined as a Note adds a **Notes** tab to its Class level. [help] |

Not stated by the help: the name of the button that adds a new row, how a row is saved, how a row is deleted, and the dialog's exact ribbon labels. `[open]`

### 2.2 Where a parameter shows up (by Class and Style)

| Class + Style | Where the user sees and edits it | Source |
|---|---|---|
| **Job** + **Attribute** | Job Level **Attributes** tab (documented as "Job Attributes", in Job Properties); also the Job/Room Parameter sidebar. | [help] |
| **Room** + **Attribute** | Room Level **Attributes** tab (documented as "Room Attributes", in Room Properties); also the Job/Room Parameter sidebar. | [help] |
| **Job** + **Note** | "Job Notes" page of Job Properties. | [help] |
| **Room** + **Note** | "Room Notes" page of Room Properties. | [help] |
| Cabinet classes + **Attribute** | Cabinet **Parameters** tab; also the Cabinet Parameter sidebar. | [help] |
| Cabinet classes + **Note** | **Notes** tab in the object's properties; the tab appears only when Assembly-level Notes exist (made by System Parameters or UCS). | [help] |

Open items for this table: the exact on-screen tab labels (the help gives page titles "Job Attributes" / "Room Attributes" and the text "Job Level Attributes Tab" / "Room Level Attributes Tab"); which sidebar tab is the "Job/Room Parameter Sidebar" and the "Cabinet Parameter Sidebar" (the help shows only icons); where the "Cabinet Parameters Tab" sits inside the cabinet dialogs (Job Properties has no Parameters page for cabinets in the help). `[open]`

Attributes act as triggers that the user can be prompted for, from the sidebar of the object or from the Job/Room Parameters tabs. [help] Notes are text shown on Notes pages and available as CAD text look-ups; their text is a default that can be edited. [help]

### 2.3 Worked procedure (a): a Job-class Attribute

Example: Prompt "Plinth style", Parameter `U_PLINTH`, Type Integer, Class Job, Style Attribute, Value `<lst>Standard=1|Raised=2|None=0`. (The names are examples, not part of the program.)

1. Close any open job so you are at the System Level (Welcome screen). [help] (System Level changes reach an already-open job only through **Update Job**, 3.5.)
2. Click the **Utilities** tab, then **Parameters**. [help]
3. Create a new entry using the dialog's own "new" control (name not given in the help). `[open]`
4. **Prompt**: `Plinth style`. **Parameter**: `U_PLINTH`. [help]
5. **Type**: **Integer**. **Class**: **Job**. **Style**: **Attribute**. [help]
6. **Value**: `<lst>Standard=1|Raised=2|None=0` (first choice, `Standard`, is the default). [help]
7. Save and close using the dialog's own control. `[open]`
8. Where it appears: start a job with **File** > **New**; the **Job Properties** window opens first, and the Job Attributes tab shows the Job-class Attributes with their values. [help] That **Plinth style** appears there as a drop-down is `[open]`: the help states "list offered in place of the standard edit field" only for the sidebar.
9. For a job that already exists: open the job, then at Room Level click the **Utilities** tab, then **Update Job**. [help]

How a UCS reads it (UCS:M):

```
;Reads a Job attribute on every shelf
For Each AS|FS Part
   If U_PLINTH == 2 Then
      DY += 10
   End If
```

- The syntax is the help's own (`If DX > 15 Then`, `DY += 10`). [help]
- In a For Each, a name that is not preceded by `.` or `:` refers to the For Each object. [help]
- Whether such a bare name falls through to the Job level when the cabinet or part does not carry it: the help states this fall-through only for equations in the Object Tree (1.1 item 6). For UCS code it is `[open]`. If the script must be safe, create the attribute on the cabinet too, or test it first (8.5).
- Reading a Job-level parameter with an explicit prefix (a "Job." qualifier in parameter reads) is not documented. `[open]` The help shows `{job.name}` only inside a Text value (`COMMENT = {name} ({job.name})`). [help]
- UCS:JS: `_cab.GetParameterValue('U_PLINTH')` and `_this.GetParameterValue('NAME')` are the documented reads. [help] Whether they reach Job level is `[open]`.

### 2.4 Worked procedure (b): a Room-class Attribute with a choice list

Example: Prompt "Plinth height", Parameter `U_PLINTH_H`, Type Measurement, Class Room, Style Attribute, Value `<lst>100mm=100mm|120mm=120mm|150mm=150mm`.

1. At System Level click **Utilities**, then **Parameters**. [help]
2. Create a new entry (control unnamed in the help). `[open]`
3. **Prompt**: `Plinth height`. **Parameter**: `U_PLINTH_H`. [help]
4. **Type**: **Measurement**. **Class**: **Room**. **Style**: **Attribute**. [help]
5. **Value**: `<lst>100mm=100mm|120mm=120mm|150mm=150mm`. Format and default rule are in section 3. [help]
6. Save and close (control unnamed). `[open]`
7. Where it appears: **Room Properties** (Room Level, **Properties** tab, **Room Properties**), Room **Attributes** tab; also the Job/Room Parameter sidebar. [help]
8. Whether list values such as `120mm` are accepted as measurement values in a list: real exported parameter files use expressions such as `imp(120)` as list values. [shop] Both are `[open]` as to exact acceptance; the `imp(...)` form is the one known to work in a metric shop.
9. To change the default for rooms that already exist: **Update Job** (3.5). [help]

UCS read: same pattern as 2.3, for example `If U_PLINTH_H > 0 Then`. Cabinet-level reading of a Room-level name is `[open]`, as in 2.3.

Room-level parameters in a real export (all Class 2 in the export, see 2.8) include an on/off switch, a measurement with default `0mm`, a measurement with a `<lst>` of plinth heights, and text parameters. [shop]

### 2.5 Worked procedure (c): a Cabinet-class Attribute (and per-type classes)

Example: Prompt "Add dishwasher strip", Parameter `U_DWSTRIP`, Type Boolean, Class **Cabinets**, Style Attribute, Value `0`.

1. At System Level click **Utilities**, then **Parameters**. [help]
2. Create a new entry (control unnamed). `[open]`
3. **Prompt**: `Add dishwasher strip`. **Parameter**: `U_DWSTRIP`. **Type**: **Boolean**. [help]
4. **Class**: **Cabinets** to target cabinets generally, or one of **Base Cabinet**, **Wall Cabinet**, **Tall Cabinet**, **Vanity**, **Closets**, **Closet Standard**, **Closet Shelf (Horizontal)**, **Closet Panel (Vertical)** to target that class only. [help]
5. **Style**: **Attribute**. **Value**: `0` (False default). [help]
6. Save and close. `[open]`
7. Where it appears: the Cabinet **Parameters** tab and the Cabinet Parameter sidebar. [help] Via the Room Level: right-click the cabinet, **Properties**, **Parameters** tab ("view and/or modify any Assembly Parameters"). [help]
8. For parameters on a cabinet already in the job: the help does not say whether **Update Job** adds a new class-level parameter to existing cabinets. `[open]` Place a new cabinet to test.
9. If the cabinet is saved to the catalog and the parameter must travel with it: right-click the cabinet, **Save**, tick **Preserve Attributes** ("any Attributes you have added to your Assembly either via UCS or Manually"). [help]

How a UCS reads it (this one is fully documented, because the cabinet is the For Each object):

```
;Reads a cabinet attribute
For Each CAB Assembly
   If Cab . U_DWSTRIP == 1 Then
      ;add the dishwasher strip here
   End If
```

The pattern `If Cab . U_DWStrip == 1 Then` follows the help's example. [help] For UCS:JS use `_cab.GetParameterValue('U_DWSTRIP')`. [help]

### 2.6 Worked procedure (d): a Note-style parameter

Example: Prompt "Install note", Parameter `U_INSTNOTE`, Type Text, Class Room (or a cabinet class), Style **Note**, Value `Check wall before install`.

1. At System Level click **Utilities**, then **Parameters**. [help]
2. Create a new entry (control unnamed). `[open]`
3. **Prompt**: `Install note`. **Parameter**: `U_INSTNOTE`. **Type**: **Text**. [help]
4. **Class**: the level the note belongs to. **Style**: **Note**. **Value**: the default text. [help]
5. Save and close. `[open]`
6. Where it appears: a **Notes** tab is added to the Class level the parameter is defined for: Job (Job Notes), Room (Room Notes), Assembly (**Notes** tab in Properties). [help]
7. Where it is used: Notes "can be called up and utilized in CAD Tables and CAD Text Lookups". [help]
8. If a Note parameter has a choice list, the list is offered on the Notes tab in the object properties. [help]
9. How a UCS reads it: the help gives no read example specific to Notes. Reading by name is the same as for any parameter. `[open]`

A UCS can also set the Note style itself: `NOTE<style> = 2` (section 4). [help]

### 2.7 Parameters by ORD file

An ORD file can carry a `[Parameters]` section just before a cabinet record; it applies only to the next cabinet. Format `Type=Description, Name, ValueType, Value`; Type is `Attribute` or `Note`; ValueType is `meas`, `deg`, `int`, `bool`, `dec`, `text`. [help]

```
[Parameters]
Attribute="My Dimension","MYDIM","meas",26.75
```

### 2.8 What exported parameters look like

A **Setup Package** that contains parameters is a ZIP of `.prm` files, each UTF-16 text starting with the line `Parameters Unicode Import/Export File - Version 2`, then one line `Prompt|Name|n|Value|n|n`. [shop] The lines below keep the real format; the names are examples:

```
Parameters Unicode Import/Export File - Version 2
Plinth height|U_PLINTH_H|1|"<lst> 100=imp(100)|120=imp(120)|150=imp(150)|80=imp(80)|70=imp(70)|60=imp(60)|50=imp(50)"|2|1
Add dishwasher strip|U_DWSTRIP|4|0|2|1
Handle offset|U_PULL_OFF|1|200mm|2|1
```

- Fields 1, 2, 4 read as Prompt, Parameter, Value. [shop]
- The three numbers are not explained by the help. In these files: field 3 is `1` where values look like measurements, `4` where values are `0` / `1`, `6` where values are text; field 5 is `2` in every file; field 6 is `1` on plain attributes and `2` on text parameters. This matches the dialog's order of Types (Measurement first, Text last), Classes (Job, Room...) and the UCS `<style>` codes (1 = Attribute, 2 = Note), but that mapping is inference. `[open]`
- Do not hand-write `.prm` files for users; use the dialog or **Setup Package**, which lists **Parameters** among exportable items. [help]

Sources: `System_Level\Ribbonbar\Utilities_Tab\Tools_Group\SL_Parameters.htm`, `Job_Level\Job_Properties\Job\JL_Job_Attributes.htm`, `...\JL_Job_Notes.htm`, `...\Room\JL_Room_Attributes.htm`, `...\JL_Room_Notes.htm`, `Room_Level\Right_Click_Options\RLRC_On_One_Assembly.htm`, `Tips_Tricks_FAQs\UCS\Functions_and_Operators.htm`, `Room_Level\Ribbonbar\Utilities_Tab\Import_Order\ORD_File_Format.htm`, `Tips_Tricks_FAQs\UCS\JavaScript_User_Created_Standards\JavaScript_UCS.htm`, `Room_Level\Ribbonbar\Utilities_Tab\RL_Update_Job.htm`; `[shop]` from one shop's exported Setup Package.

---

## 3. Choice lists

### 3.1 Exact format

1. A choice list is a string that starts with the designator `<lst>`, followed by choices separated by `|`. [help]
2. Each choice is a prompt and a value separated by `=`. [help]
3. Help's example: `<lst>Opt 2=2|Opt 1=1|Opt 3=3`: three choices, option 2 is the default. [help]
4. The first choice is the default. [help]
5. When displayed, the list is sorted, so the order after the first choice is not significant. [help]
6. In the Parameters dialog the list is typed in **Value**. [help]
7. Real `.prm` exports wrap the list in double quotes, put a space after `<lst>`, and use expressions as values (`100=imp(100)`). [shop]
8. Working UCSs also put lists on Text and Integer types: `U_EDGE<int> = '<lst>A=1|B=2|C=3'` and `U_INNER<text> = '<lst> A = 1 | B = 2'` (names are examples; the spacing is as found). [shop]

### 3.2 What the user sees

- An Attribute with a choice list: the list is offered in the sidebar in place of the standard edit field. [help]
- A Note with a choice list: the list is offered in the Notes tab in the object properties. [help]

### 3.3 All the places a list can be defined

| Where | How | Source |
|---|---|---|
| System Parameters (**Utilities** > **Parameters**) | Type the list in **Value**. | [help] |
| Catalog Parameters | Type the list as the value. The help does not say where Catalog Parameters are edited. `[open]` | [help] |
| ORD files | Choice lists are imported / exported in ORD files. | [help] |
| ORD `[Parameters]` section | `Attribute="Stock","_CATCH","int",2,"<lst>Choice 1=1\|Choice 2=2\|Choice 3=3"` | [help] |
| UCS | Assign the list text to the parameter (3.4). | [help] |
| Parameter Editor | Add manually; the top item is the default. Where this editor is opened is not described on the Parameters page. `[open]` | [help] |

Pages that mention a "Parameter Editor" exist in the Material Manager, Material Schedule Manager and Assembly Manager topics; the one on the Parameters page is not explained. `[open]`

### 3.4 List made by a UCS (the help's example)

```
;Add a choice list through a UCS
For Each LF|RF Part
   If _UCSLST = null Then
      _UCSLST<int> = '<lst>Val 2=2|Val 1=1|Val 3=3'
      _UCSLST<style> = 1
      _UCSLST<desc> = 'UCS'
   End If
```

- `If ... = null Then` guards against re-creating the parameter on every run. [help]
- `<style> = 1` makes it an Attribute, so the list appears as a drop-down. [help]
- `<desc>` is the prompt text the user sees. [help]

### 3.5 "Update Job" behaviour

1. If a System Parameter choice list is modified, the list is updated in Job objects when the **Update Job** utility is run. [help]
2. **Update Job** applies System Level changes to the current Job: close the job, change Materials, Construction Methods, Doors, Intelli-Joints, Connections or System Parameters at System Level, then open the job and use **Update Job** for them to show. [help]
3. Location: Room Level, **Utilities** tab, **Update Job**. [help]
4. The help does not say if a brand-new parameter definition (not a modified one) is added to existing jobs by **Update Job**. `[open]`
5. The help does not list User Created Standards in the **Update Job** sentence. How UCS edits reach an open job: 8.1. `[open]`

Sources: `SL_Parameters.htm`, `RL_Update_Job.htm`, `ORD_File_Format.htm`; `[shop]` from one shop's exported parameters and UCS packages.

---

## 4. Parameters created by a UCS instead of by menu

### 4.1 When to prefer which

| Situation | Prefer | Source |
|---|---|---|
| A modification for one part or one assembly | No UCS: edit it by hand (Object Tree or Properties). | [help] |
| The same modification for two or more assemblies (e.g. all sink cabinets) | Write a UCS. | [help] |
| The question must exist before any script runs, or on jobs, rooms or walls | A parameter made through the **Parameters** menu (section 2). | [help for the levels; the preference itself is `[open]`] |
| The question belongs to one script and must travel with the script | `<style>` / `<desc>` inside the UCS, so it ships with the package. | `[open]` as advice; both mechanisms are [help] |
| The value must travel with a catalog cabinet | Either; save with **Preserve Attributes** / **Preserve Notes**. | [help] |

The help's rule of thumb is "faster to modify one item without a UCS; faster to modify two or more with a UCS". [help] Part Intelligence (Object Tree equations on a Part) affects only that Assembly; a UCS can apply to all Assemblies or to those that meet conditions. [help]

### 4.2 Syntax of type, style and description

- Types by tag: `<crncy>` currency, `<meas>` measurement (default when no type is given), `<deg>`, `<int>`, `<bool>`, `<dec>`, `<text>`. [help] The **Parameters** dialog lists no Currency type; a UCS can. [help]
- `<style>`: `0` = Value (shown only in the Object Tree, hard set by the UCS), `1` = Attribute (user can be prompted from the sidebar of the object or Job/Room Parameters tabs), `2` = Note (shown on the Notes pages; text is an editable default; available as CAD text look-ups). [help]
- `<desc>` is the prompt text for Attribute and Note. [help]
- The tags can be applied only on the cabinet in the For Each, or on a new part (`BOARD.QTY<int> = 3`). [help]

### 4.3 The help's example (adapted: comments kept short)

```
;Assigning Value Types in a UCS
For Each CAB Assembly
   If U_DWStrip == null Then
      U_DWStrip<bool> = 0
      U_DWStrip<style> = 1
      U_DWStrip<desc> = 'Add Dishwasher Strip'
   End If
   If Cab.U_DWStrip == 1 Then
      Dim BOARD as New Part
      BOARD.X<meas> = 0
      BOARD.Y<meas> = Cab.DY
      BOARD.DX<meas> = 1.75
      NOTE<text> = 'Extra Board for Mounting Dishwasher Included'
      NOTE<style> = 2
   End If
```

- The first `If` creates the question once per cabinet: Boolean, default False, Attribute, with the prompt **Add Dishwasher Strip** "at the sidebar for the Cabinet". [help]
- The second `If` acts only when the user answered Yes. [help]
- `NOTE<style> = 2` sets the parameter as a Note on the cabinet in the For Each. [help]

### 4.4 What the user sees

1. The attribute appears in the cabinet sidebar with the `<desc>` text as its label. [help]
2. The same parameter appears in the Object Tree under that name. [help]
3. It appears on the cabinet **Parameters** tab with the name of the UCS that modifies it. [help]
4. The attribute only exists after the UCS has run on that cabinet (the `If ... == null` block creates it). Until then the user sees no question. [help for the mechanism; the timing of first run is `[open]`]
5. UCS:JS: `_this.ModifyParameter('MYPARM', PARMOD_STYLE, PARSTYLE_ATTRIBUTE)` changes the style; `PARMOD_DESC` sets the description text. [help]

Sources: `Tips_Tricks_FAQs\UCS\Functions_and_Operators.htm`, `...\JavaScript_Object_Model\JavaScript_Object_Model.htm`, `Tips_Tricks_FAQs\FAQs\HDI-Advanced_Features\Know_When_to_Use_a_UCS_Parameter_or_Preserves.htm`, `...\Know_the_Difference_Between_a_UCS_and_Part_Intelligence.htm`, `SL_Parameters.htm`, `RLRC_On_One_Assembly.htm`.

---

## 5. View and edit a parameter in the Object Tree

The Object Tree shows objects, parameters, and the values or equations for those parameters. [help] It lets you view and edit the parameters of any object in the current Room, Assembly or Part. [help]

### 5.1 Open it

At Room level:

1. Open the job and stay at the Room Level (Layout). [help]
2. Click the **Object Tree** tab at the bottom of the sidebar, or press Alt+O. (Alt+H returns to the sidebar Home tab.) [help]
3. Expand with the plus signs, or with the arrow keys: Up/Down move, Left/Right collapse/expand. [help]

At assembly level:

1. Right-click the cabinet and click **Edit**, or double-click it. [help]
2. Click the **Object Tree** tab at the bottom of the sidebar. [help]
3. The same tree appears, but only for that one assembly. [help]
4. In formulas the top of this tree is always called `CAB`, whatever the assembly is named. [help]

### 5.2 Select a node and edit a value

1. Click an object in the upper tree. Its parameters appear in the lower pane (the Breakdown page says "at the right"; the screen layout is `[open]`). [help]
2. Click the parameter, for example `DY`. The **Edit** button becomes available after the parameter is highlighted. [help]
3. Click **Edit**. [help]
4. With **Value** selected, type the new value. [help]
5. Units: values can be entered as inches (`12in`) or metric (`300mm`). [help]
6. Click **OK**; the change shows in the Layout view (the help's example: the Top Stretcher length changes). [help]
7. Every object carries the nine basic parameters X, Y, Z, DX, DY, DZ, AX, AY, AZ; positions are relative to the parent. [help]

### 5.3 Switch to an equation (IF / THEN)

1. In the **Edit** dialog, change from a **Value** to an **Equation** (the help also says: select the **Equation** option, then select **Add**). [help]
2. Enter the **IF** condition and the **THEN** equation. The program uses THEN when the IF value is not 0, so a condition of `1` always applies. [help]
3. Click **Test Equation** and read the value. [help]
4. A misspelled equation tests as `ERROR`; correct it and test again. [help]
5. Click **OK**. The part updates at once. [help]
6. Several equations can be added with **Add**; they are evaluated one by one until one has a condition that is not 0. [help]
7. Example from the help (width = a parameter if present, else 4):
   - Equation 1: IF `TS_WIDTH` THEN `TS_WIDTH`
   - Equation 2: IF `1` THEN `4` [help]
8. Testing equation 1 before the parameter exists gives `Syntax Error`; the help says this is normal. [help]
9. In an Object Tree IF statement, equality is `==`. [help]
10. Navigation inside equations: `:` = up one level, `.` = down one level, no operator for a sibling, `@` for same-named siblings, `Cab.DY` or `:DY` for the assembly height, `Case.DE.DY` for the deck length in the case. [help]
11. A construction-method value can be read with `_CV:238` (standard number from the Assembly Manager wizard title). [help]
12. A parameter that is not found anywhere up the tree reads as 0 (the help's `TOEH` example makes the stretcher vanish). [help]

### 5.4 Add a parameter on an object

1. In the Object Tree, select the object (the help's example selects **Wall 2**, then a wall face). [help]
2. Click **New Parameter**. [help]
3. Change **Style** to **Attribute**. [help]
4. Enter a name (example `TS_WIDTH`), a description (example `Top Stretcher Width:`), and a value (example `2`). Click **OK**. [help]
5. Result: any assembly below that object finds the parameter by the search in 1.1 item 6. [help]
6. Whether this works the same on a Room node, and how it relates to a Room-class parameter from **Parameters**, is not described. `[open]`

### 5.5 Right-click on an Operation

Right-click an Operation in the Object Tree and it highlights all Operations related to that Operation. [help]

Sources: `Room_Level\Side_Bar\RL_Object_Tree.htm`, `Tips_Tricks_FAQs\Parametric_Editing\Intelligence_Workshop\The_Basics\The_Object_Tree.htm`, `...\Tracing_Through_The_Tree.htm`, `Tips_Tricks_FAQs\UCS\A_Breakdown_on_UCSs.htm`, `Tips_Tricks_FAQs\UCS\Functions_and_Operators.htm`, `Room_Level\Side_Bar\RL_Sidebar.htm`.

---

## 6. Create and manage a UCS

### 6.1 Open the UCS window

1. At System Level click the **Utilities** tab, then **User Created Standards**. [help]
2. Or from inside a job: double-click (or right-click, **Edit**) an Assembly, choose an orthographic view, then **Utilities** > **User Created Standards**; the same list opens. [help]
3. Or at Room Level click the **Utilities** tab, then **User Created Standards**. [help]
4. UCSs are for all jobs, wherever you open them. [help]

### 6.2 The list: columns

| Column | Meaning | Source |
|---|---|---|
| Type | Icon: classic UCS Macro (UCS:M) or JavaScript UCS (UCS:JS). | [help] |
| Order | Priority of processing; use **Up** and **Down** on the highlighted UCS. | [help] |
| Name | Name of the UCS; a second click in the field renames it. | [help] |
| Description | Pulled from the first remark line in the UCS. | [help] |
| Part | The Primary Part selected when the UCS was created. | [help] |
| Pre-Build | Whether the UCS is set to Apply Pre-Build (section 7). | [help] |
| Enabled | Determines whether the UCS is enabled. | [help] |

**Set Columns** chooses which columns show; names can be dragged to re-order the columns. [help]

### 6.3 Ribbon and buttons

| Control | Does | Source |
|---|---|---|
| **Return** | Closes the User Created Standards window. | [help] |
| **New** | Starts the UCS Wizard (6.4). | [help] |
| **Copy** | Exact copy of the selected UCS. | [help] |
| **Delete** | Deletes the selected UCS. | [help] |
| **Set Columns** | Choose columns. | [help] |
| **Wizard** | Re-opens the selected UCS in the Wizard. Edits made through **Code** are lost; a warning appears. | [help] |
| **Code** | Opens the selected UCS in the UCS Editor for manual changes. | [help] |
| **Convert to JS** | Converts the selected UCS:M to UCS:JS; a copy of the UCS:M is kept for **Restore UCS**. | [help] |
| **Restore UCS** | Restores a UCS:M previously converted; the existing UCS:JS is lost. | [help] |
| **Add Apply Conditions** | For a UCS:JS: defines the objects it acts on (no `For Each` in JS). Wildcards `*` and `?`; with `*` use the OBJECT parameter to limit the number of objects. | [help] |
| **Up** / **Down** | Move selected UCS(s) in priority. | [help] |
| Units button | Toggle Inches / MM. | [help] |
| Precision button | Set measurement precision for the unit. | [help] |
| **Close** | Exits User Created Standards. | [help] |
| Right-click: **Open**, **Edit**, **Copy**, **Delete**, **Add Divider** | **Open** = Wizard; **Edit** = UCS Editor; **Add Divider** adds a section divider to group UCSs. | [help] |

### 6.4 New: the Wizard (Add, Modify, Delete)

1. Click **New**. The Wizard is "a quick way to make most UCS's". [help]
2. **General** tab: enter the **Name**, choose the **Type** (**Add**, **Modify**, **Delete**; the default is Add), and choose the part category and part from the list on the right. [help]
3. **Macro Type** (General tab): standard UCS Macro (UCS:M, "the native macro language") or JavaScript (UCS:JS); the Wizard writes the macro in the chosen language. [help]
4. **Add (Link) A Part**: adds a Part / Operation linked to another Assembly, Opening, Part or Operation. Tabs in order: **General**, **Link To** ("Link To Each" Part/Assembly/Operation and the target), **Assembly Class** (Assembly Class and Object Type), **Assembly Properties** (Assembly Name, wildcards `*` `?`, parameter filters), **End Type**, **Construction Methods**, **Conditions For** the linked-to part (six comparators), values tab (**Fixed Value** or based on the parent), parameters tab (**Parameter Name** drop-down, value, **Add** button), then **Finish**. [help]
5. **Modify A Part**: tabs **General**, **Assembly Class**, **Assembly Properties**, **End Type**, **Construction Methods**, the part's Conditions tab, **Part Properties** (choose parameter, **How To Modify** e.g. "Is Equal To", value), **Finish**. [help]
6. **Delete A Part**: tabs **General**, **Assembly Class**, **Assembly Properties**, **End Type**, **Construction Methods**, the part's Conditions tab, **Finish**. [help]
7. For each tab where no filter is wanted, click **Next**; nothing marked means no restriction. [help]
8. The part must exist in the Parts Manager; for the shelf-clip example the help also says to create its Material in the Material Manager and attach it to the Pulls Material Schedule. [help]
9. Re-open with **Wizard** to change filters; use **Code** only to change or add to the logic the Wizard produced. [help]

### 6.5 Filters the Wizard builds (what they mean in code)

| Filter | Code form in the help | Source |
|---|---|---|
| Assembly Class | `Cab.Class = ASM_CLASS_BASE` | [help] |
| Assembly Type | `Cab.Type = ASM_TYPE_CORNER45` | [help] |
| Assembly Name | `Cab.Name = 'BD*'` | [help] |
| Assembly parameter | `Cab.DX = 0` | [help] |
| End types | `Cab.REnd = ASM_END_CLIPPED and RClip > 0` | [help] |
| Construction ID | `Cab.ConstID = 15` | [help] |
| Object parameter | `DX > 15` | [help] |

If the first filter `If` is False, flow drops to its `End If`. [help]

### 6.6 The Code page (UCS Editor)

1. Select the UCS in the list and click **Code**, or right-click it and choose **Edit**. [help]
2. The first line of every UCS must be a comment (a line starting with `;`); that line becomes the Description column. [help]
3. Toolbar: **Save**, Cut, Copy, Paste, Find (Ctrl+F; options **Match case**, Direction Up/Down), Find Next (F3), Replace (Ctrl+H, **Replace with**, **Replace All**), Undo (Ctrl+Z), Redo, Toggle Bookmark (F4), Next Bookmark (F8), Previous Bookmark (F9), Clear All Bookmarks (F5), Line Numbers. [help]
4. Go to line: Ctrl+G; start of UCS Ctrl+Home; end Ctrl+End. [help]
5. IntelliSense lists available parameters while typing; Esc dismisses it; Ctrl+Space forces it. [help]
6. IntelliSense monikers (type the name, open the parenthesis): `MaterialID(`, `TopConstID(`, `DoorStyleID(`, `AsmConstID(`, `DrawerConstID(`, `RollOutConstID(`, `IJointID(`, `AsmScheduleID(`, `PullScheduleID(`, `HingeScheduleID(`, `FinishID(`, `TextureID(` and other `...ScheduleID(` names. [help]
7. Nodes are collapsible in the gutter (click - / +). [help]
8. Save with the **Save** tool. [help]
9. To create a UCS by pasting code without going through the Wizard: the help describes no such route. `[open]` See 9.1 for the route the template uses (Wizard first, then **Code**).

### 6.7 JavaScript or classic

| Point | UCS:M | UCS:JS | Source |
|---|---|---|---|
| Choose it | **Macro Type** = standard UCS | **Macro Type** = JavaScript; or **Convert to JS** | [help] |
| Which objects | `For Each` line in code | A property of the UCS: **Add Apply Conditions** | [help] |
| Current objects | implicit; `Cab` is the assembly | `_this` (current for-each object), `_cab` (assembly) | [help] |
| Public variables | declared in code | defined in the UI (**Add Public Variable** icon) | [help] |
| Case | insensitive | case sensitive | [help] |
| Debug | no debugger described | Visual Studio Code | [help] |
| Libraries | n/a | **Libraries** tab; class name = `_` + library name in lower case (library `Math` -> `_math`) | [help] |

### 6.8 Public variables prompts

1. In UCS:M, declare on one line: `Public VariableName[<type>] [:]= DefaultValue [;Variable Description]`. [help]
2. Examples: `Public BSpacing = imp(32) ;Bore spacing` and `Public Oversized<bool> := DX > 40 ;When is the cabinet oversized?`. [help]
3. The variables appear in the public variables property list on the left (sidebar) when that UCS is selected; edit them in the code or there. [help]
4. Once changed in the property list, the modified flag is set and the variable always takes the value from the property list; to escape that, rename the variable in the Code editor. [help]
5. In UCS:JS, select the UCS, click **Add Public Variable**, define it; it is a JS `var` in the code. [help]

### 6.9 Order, enable, import / export

1. Order matters: UCSs are evaluated in list order (UCS 1 for the current assembly, then UCS 2...). [help]
2. Within one UCS, the assembly is processed in Object Tree order. [help]
3. To move: click the UCS, click **Up** or **Down**. [help]
4. The **Enabled** column switches a UCS on or off. How it is toggled (checkbox or other) is not described. `[open]`
5. Dividers group related UCSs: right-click, **Add Divider**. [help]
6. Export / import between computers: **Setup Package** (**Utilities** tab). Select items, **Add Items To Package**, **Save Current Package**; fill the Create License screen; choose a file name. [help] Selecting a UCS pulls in the Intelli-Joints, Materials, Finishes, Material Schedules it calls. [help]
7. To import: **Utilities** > **Setup Package**, **Open An Existing Package**, **Import** tab, **Import Package**; overwrite options **All Matches - Overwrite**, **All Matches - Use Existing**, **Child Matches - Overwrite**, **Child Matches - Use Existing**, **Toggle Overwrite**; optional **Add Prefix**. [help]
8. To uninstall: **Show History of Imports**, select the package, **Delete**. [help]
9. A standalone single-UCS file export is not described in the pages read. `[open]`
10. After a version change, existing UCSs must be reviewed; some no longer work. [help]

Sources: `UCS_UCS.htm`, `Pre-Build.htm`, `slucs_right_click_options.htm`, `Ribbonbar\Code.htm`, `Ribbonbar\Set_Columns.htm`, `Ribbonbar\Wizard.htm`, `Ribbonbar\New\sl_ucs_wizard.htm`, `Ribbonbar\New\UCS_Add_(link)_A_Part.htm`, `UCS_Modify_A_Part.htm`, `UCS_Delete_A_Part.htm` (all under `System_Level\Ribbonbar\Utilities_Tab\Tools_Group\User_Created_Standards\`), `Tips_Tricks_FAQs\UCS\A_Breakdown_on_UCSs.htm`, `...\UCS_Evaluation_Order.htm`, `...\Public_Variables.htm`, `...\JavaScript_User_Created_Standards\JavaScript_UCS.htm`, `SL_Setup_Package.htm`, `Tips_Tricks_FAQs\The_Databases\CVData_mdf.htm` (UCS table: order, disabled flag, pre-build flag), `Room_Level\Ribbonbar\Utilities_Tab\RL_User_Created_Standards.htm`.

---

## 7. Pre-Build

### 7.1 What it does

1. When active, **Pre-Build** makes the selected UCS apply before the Assembly is built instead of after. [help]
2. Reason: the Assembly is built first from the Construction Method's parameters, and the UCS is applied second; a UCS that changes a construction-generated parameter changed it in the Object Tree but the result was not shown, until a Room rebuild. [help]
3. Intended only for parameters that affect how the Assembly Generator builds Parts, e.g. `BKTYPE`, `ESHAPL`, `ESHAPR`, `ETL`, `ETR`. [help]
4. Not for `DX`, `DY`, `DZ`, `AX`, `AY`, `AZ`, `X`, `Y`, `Z` of a Part: those change size, position and angle immediately. [help]

### 7.2 Warning

**Do not use this option if the UCS Adds, Modifies, or Deletes Parts.** [help]

### 7.3 How to tick it

1. Open **User Created Standards** (6.1). [help]
2. Find the UCS row; the **Pre-Build** column sets whether it applies Pre-Build. [help]
3. Toggle it for that row. How exactly (checkbox in the cell, or other) is not described. `[open]`

### 7.4 The help's test procedure

1. Leave **Pre-Build** OFF and try the UCS. [help]
2. Expected results appear without a Room rebuild: Pre-Build is not needed. [help]
3. Expected results appear only after a Room rebuild: turn Pre-Build ON; it will most likely save the rebuild. [help]
4. Expected results do not appear even after a Room rebuild: Pre-Build makes no difference. [help]
5. The menu item that performs a "Room rebuild" is not named in the pages read. `[open]`

### 7.5 The help's examples

```
;Deletes Finished Back on Cabinets @ Peninsula Walls
For Each Cab Assembly
   If :: DZ < Imp(.5) Then
      BKTYPE = 0
   End If
```

```
;Links Finished Left End to Cabinet
For Each CAB Assembly
   ESHAPL = 2
```

Both are listed as UCSs for which Pre-Build ON saves the user a Room rebuild. [help] (The second example is shown without `End`/closing lines in the help page.)

Sources: `System_Level\Ribbonbar\Utilities_Tab\Tools_Group\User_Created_Standards\Pre-Build.htm`, `UCS_UCS.htm`, `Tips_Tricks_FAQs\UCS\UCS_Evaluation_Order.htm`.

---

## 8. Apply, rebuild, debug

### 8.1 What makes a UCS take effect

1. UCSs are processed while an Assembly is generated: build from the Construction Method and Connections, then UCSs for that Assembly, its Parts and Connections, then parts are generated and relocated, then Connector operations, then UCSs for connection-generated objects. [help]
2. The help says the program rebuilds an Assembly "at certain times when you make certain modifications". [help] Which actions those are is not listed. `[open]`
3. A Room rebuild is referred to in the Pre-Build page; its menu path is not given. `[open]`
4. Whether a UCS saved after a job was opened re-applies to existing cabinets without a rebuild or **Update Job**: not stated. `[open]` Tell the user to test on a newly placed cabinet and on an existing one.
5. **Update Job** is documented for System Level data listed in 3.5, not for UCS. [help]
6. System Parameters (**Parameters**) changes: **Update Job**. [help]
7. Suspend switch: with **Suspend UCS while Sectioning Assemblies** (Preferences) on, UCSs do not run in the Section Editor until you move to another view or level. [help]

### 8.2 UCS Options in Preferences

Open **File** > **Preferences** (or **Preferences** on the Welcome screen). [help]

| Option | Effect | Source |
|---|---|---|
| **Suspend UCS while Sectioning Assemblies** | Suspend UCSs in the Section Editor (speed). | [help] |
| **Disable UCS IntelliSense** | Turns IntelliSense off in the UCS Editor. | [help] |
| **Enable UCS modification on all parts** | UCSs also act on manually added parts. Add `UCSMOD` = 0 on a part to exclude it. | [help] |
| **Allow JavaScript UCS Debug** | Lets VS Code debug UCS:JS; VS Code is downloaded separately. | [help] |

### 8.3 The debugger

1. Only UCS:JS has a documented debugger. [help]
2. Install Visual Studio Code, enable **Allow JavaScript UCS Debug** in Preferences, then use **Debug User Created Standards** (System Level, **Utilities** tab). [help]
3. Further steps (attach, breakpoints) are not described; the page is a screenshot and one sentence. `[open]`
4. For UCS:M the help describes no debugger. The only built-in aids are the Object Tree (5), the cabinet **Parameters** tab and Find/bookmarks in the Code page. [help]

### 8.4 Check what a UCS did

1. Right-click the cabinet, **Properties**, **Parameters** tab: shows the Assembly Parameters and the name of the UCS modifying a parameter. [help]
2. Open the cabinet's **Object Tree** and read the parameter. [help]
3. For a Part you added with a UCS: parameter `UCSMOD = 1` is only for manually added parts; UCS-added parts should simply be sized in the UCS. [help]
4. Part's **Overrides** tab lists overrides that may block a UCS value on a Part. [help]

### 8.5 "Nothing happened" checks

| Check | Why | Source |
|---|---|---|
| **Enabled** column is on | Disabled UCS does not run. | [help] |
| Position in the list | Earlier UCSs run first; a later one may overwrite. | [help] |
| First line is a comment | Required in every UCS. | [help] |
| `For Each` names a real object type, and filters (class, type, name wildcard, end types, construction method) match the cabinet | A False filter skips the UCS. | [help] |
| Name wildcards: `*` many characters, `?` one | `B??D` matches `B24D` not `B9D`. | [help] |
| Parameter spelling | Misspelled name gives `ERROR` in Test Equation; an unknown name reads as 0. | [help] |
| **Pre-Build** wrongly on or off | Section 7. | [help] |
| Target is a manually added part | Ignored unless Preferences option or `UCSMOD = 1`. | [help] |
| Attribute invisible | Created only when the UCS runs; and for catalog items must be saved with **Preserve Attributes**. | [help] |
| System Parameter default differs in an old job | Run **Update Job**. | [help] |
| UCS:JS case | Property names are case sensitive (`_this.DX`, not `_this.dx`). | [help] |
| UCS:JS applies to nothing | **Add Apply Conditions** not set. | [help] |
| Edited via Code, then reopened in Wizard | Code edits are lost. | [help] |
| Section Editor open | **Suspend UCS while Sectioning Assemblies** may be on. | [help] |
| Message dialogs for tracing | `ShowMessage(1)` appears in the help's UCS:M sample, `alert(...)` in the JS sample; neither is defined on those pages. | `[open]` |

Sources: `Tips_Tricks_FAQs\UCS\UCS_Evaluation_Order.htm`, `Introduction\File_Menu\Preferences.htm`, `System_Level\Ribbonbar\Utilities_Tab\Tools_Group\Debug_User_Created_Standards.htm`, `Room_Level\Right_Click_Options\RLRC_On_One_Assembly.htm`, `Tips_Tricks_FAQs\Overrides.htm`, `A_Breakdown_on_UCSs.htm`, `JavaScript_UCS.htm`.

---

## 9. Install-steps template (agents: copy and fill in)

Rules for the agent: keep the three headings; delete blocks that do not apply; replace each `<...>`. If the script uses no parameters beyond what the cabinet already has, write "No parameters needed" under step 2. Mark anything from the `[open]` list as "if your screen differs, tell me the button name".

### 9.1 Install this script

````
## Install this script

Script name: <name>        Language: <classic UCS (UCS:M) | JavaScript (UCS:JS)>
Applies to: <For Each ... line, or class / name filters>

1. Start Cabinet Vision 2026. On the Welcome screen click the Utilities tab, then User Created Standards.
2. Click New. In the General tab type the name "<name>". For Type choose <Add | Modify | Delete>
   and pick any part in the list (the script's own For Each overrides it). For Macro Type choose
   <UCS | JavaScript>. Click Next through the remaining tabs, then Finish.
3. Select the new row in the list and click Code.
4. Select all the text in the editor, delete it, and paste the script below. Click Save.
   (If the paste is refused, tell me what the editor shows.)
5. <UCS:JS only> Back in the list, select the row and click Add Apply Conditions. Set the objects
   to: <objects / wildcard>. 
6. Order: select the row and click Up or Down until it is <after | before> the scripts named <...>.
7. Enabled column: make sure it is on for this script.
8. Pre-Build: <leave off | turn on for this script; the script only changes <BKTYPE...>>.
9. Close the window (Return / Close).

<script here>
````

Notes for the agent: step 4 (replace the Wizard's code) and the Wizard-first route are `[open]` (6.6 item 9); the Wizard's Type and part choice may show in the **Part** column only. [help]

### 9.2 Create these parameters

````
## Create these parameters (one time, on the computer where you install the script)

1. Close any open job, so you are on the Welcome screen.
2. Click the Utilities tab, then Parameters.
3. For each row below, create a new entry (use the dialog's New / Add button) and fill the fields:

   | Prompt | Parameter | Type | Class | Style | Value |
   |---|---|---|---|---|---|
   | <text the user sees> | U_<NAME> | <Measurement|Degrees|Integer|Boolean|Decimal|Text> | <Job|Room|Cabinets|Base Cabinet|...> | <Attribute|Note> | <default, or <lst>Prompt=value|Prompt=value> |

4. Save and close the Parameters dialog.
5. Jobs you already have: open the job, click the Utilities tab, then Update Job.
6. Where you will find it afterwards:
   - Job class: in Job Properties, the Attributes tab.
   - Room class: Properties tab, Room Properties, the Attributes tab.
   - Cabinet classes: select the cabinet; look in its Parameters tab / the sidebar.
   - Note style: a Notes tab appears at that level.
````

Agent: for choice lists, give the exact `<lst>` text from section 3. If the script itself creates the question (section 4), replace this block with: "No menu steps: the script creates the question 'X' the first time it runs on a cabinet; you will see it in the cabinet sidebar".

### 9.3 Test it

````
## Test it

1. Open a job (or start a new one with File > New) and place <cabinet type, size>.
2. <If parameters:> Set <Prompt> to <value> where described above.
3. Look for: <what should change: part added / size / hardware / new question>.
4. If nothing changed: right-click the cabinet, Properties, Parameters tab: is <U_NAME> there, and does it name this UCS?
5. If it only works after a room rebuild, tell me: that means the Pre-Build box (User Created Standards list, Pre-Build column) must be turned on.
6. Try the same on a cabinet that was already in the job, and on a newly placed one, and tell me if they differ.
7. Report: what you saw, and the names of any buttons that were different from the steps.
````

Sources: assembled from sections 2, 6, 7, 8; each step's evidence is cited there.

---

## Not known (`[open]` items collected)

1. The ribbon-group label that contains **Parameters**, **User Created Standards**, **Debug User Created Standards**.
2. The button that adds / saves / deletes a parameter row in the **Parameters** dialog.
3. Whether unit text (`12in`, `300mm`) is accepted in the **Value** field of the Parameters dialog; whether list values may be `120mm` rather than `imp(120)`.
4. Exact on-screen labels of the Job / Room Attributes tabs, and which sidebar tab is the Job/Room and the Cabinet Parameter sidebar; where the Cabinet Parameters tab sits.
5. Whether **Cabinets** class covers every cabinet type or only those without their own class.
6. Whether **Update Job** adds a brand-new parameter definition to an existing job / existing cabinets.
7. Whether a bare name in a UCS (`U_X`) or `_cab.GetParameterValue('U_X')` falls through to Room / Job level; any explicit Job / Room qualifier for reads in UCS code.
8. How a UCS reads a Note-style parameter (no help example).
9. Where Catalog Parameters and the Parameter Editor are opened.
10. Which user actions force an Assembly rebuild; the menu item for a "Room rebuild"; whether a changed UCS re-applies to existing cabinets without it.
11. How **Pre-Build** and **Enabled** are toggled in the list (cell control).
12. Whether a UCS can be created by pasting code without running the Wizard; the effect of replacing all Wizard code.
13. Single-UCS file export (outside **Setup Package**).
14. VS Code debug steps for UCS:JS beyond enabling the options; any debugger for UCS:M.
15. Meaning of the numeric fields 3, 5, 6 in `.prm` exports (inferred only).
16. Whether `ShowMessage` / `alert` are supported tracing functions.
17. Screen layout of the Object Tree panes ("lower pane" vs "at the right").
18. Whether **New Parameter** works on a Room node and how it relates to a Room-class parameter from **Parameters**.

## Look it up

```
python tools/ucs.py param <name>     finds a system parameter and its class / visibility
python tools/ucs.py tree Job         which parameters real jobs carry at Job level
python tools/ucs.py tree Room        ... at Room level
python tools/ucs.py tree Cab         ... at cabinet level
```

Use `param` before inventing a name: if the name already exists as a System Parameter, do not recreate it with the **Parameters** dialog; set its default there instead. [help: the dialog also "establishes the default values of System Parameters"]
