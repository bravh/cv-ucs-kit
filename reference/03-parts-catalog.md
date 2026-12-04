# 03 - Parts and their logic: the parts catalog

Which internal part name means what, where it sits in the Object Tree, and how a board is oriented. Read this before you write `For Each <code> Part`, because picking the wrong code or resizing the wrong axis gives a wrong part.

**Source tags** (every claim carries one): `[help]` official CV 2026 help; `[analysis]` worked out by studying real job files; `[cv-verified]` confirmed in Cabinet Vision according to those notes; `[measured]` counted in `data/tree.json` (118 nodes from 34 real jobs, names and counts only); `[shop]` seen only in one working shop's scripts; `[open]` not settled by anything read. In the tables one tag in the caption covers every row unless a cell carries its own tag. Language syntax is in `04-ucs-m-language.md` (section 3 is `For Each`); menus are in `08-menus.md`.

---

## 0. Read this first

1. A part code is the **internal name**. The display name can be changed in the Part Manager, the internal name never; `For Each` uses the internal one. [help]
2. Names are case-insensitive in UCS:M, and `*` / `?` work as wildcards inside them. [help]
3. Of the 155 codes in the help list, **73 occur in the 34 sample jobs and 82 do not**; 44 more tree nodes (and the room-level `Wall`) occur in the jobs but are not in the help list (Table B). [measured]
4. A door or drawer front is a **container** (`DOR`, `DWR`); the board Cabinet Vision cuts is its child `S_DSLAB`. Resize the slab, not the container. [analysis]
5. Openings (`CO`, `FO`, `DO`, `DOR_OPEN`, `DWR_OPEN`, `TRAY_OPEN`) are virtual boxes. Cabinet Vision draws nothing for them, but boards are sized from them. [analysis]
6. The help's group name (for example "Assembly > Case > Interior") is **not** the tree parent: `LU` is listed under Interior but sits under `Case` in 98% of real placements. [help] [measured]
7. Which of DX / DY / DZ is length, width or thickness differs by family (section 5). A cabinet bottom `BO` and a drawer-box bottom `BBT` have DX and DY the other way round. [analysis]
8. Confirm every path on a real cabinet: `python tools/ucs.py path Cab <code>`.

---

## 1. How to read a part code

Only what the sources show. The help states no naming rule; everything marked `[open]` is a pattern in the list, not a documented rule.

| Pattern | Examples | Reading | Source |
|---|---|---|---|
| Internal name in capitals, 2 to 10 characters | `LU`, `TO`, `DOR`, `PULLD` | The name that `For Each` takes. 93 of 155 help codes have no `S_` prefix; 59 of those occur in the jobs | [help] [measured] |
| `S_` prefix | `S_LSE`, `S_DSLAB`, `S_HNGPLT` | 62 of 155 help codes; only 14 of them occur in the jobs. What `S_` stands for is not stated (system? special?) | [help] [measured] [open] |
| Leading `_` | `_BORECONN`, `_HGCVBORE` | No help part code starts with `_`. The 11 tree nodes that do are all connections or operations, but not every operation or connection has one (`ROUTE`, `HOLE`, `IJOINT` do not). Parameters use the same style (`_FACEWP`) | [measured] [open] |
| `L` / `R` pair | `LU`/`RU`, `LF`/`RF`, `LS`/`RS`, `DLS`/`DRS`, `S_LSE`/`S_RSE` | Left / right twin, from the display names. Seen on the part, not a rule for every code (`RS` is Right Stile, `RT` is Rough Top) | [help] [open] |
| `U` in a panel code | `LU`, `RU`, `UB` | Display names say "Unfinished" | [help] |
| `F` | `LF`, `RF`, `FB` finished; `FS` fixed shelf; `FT` front toe | `F` means Finished, Fixed or Front depending on the code. Always read the display name | [help] |
| `T` / `B` / `M` | `TR`, `BR`, `MR`, `MS`; `DTR`, `DBR`, `DMR`, `DMS`; `TO`, `BO` | Top, bottom, mid (rail or stile; top, bottom) | [help] |
| `D` + frame/panel code | `DRS`, `DLS`, `DTR`, `DBR`, `DRP`, `DGP`, `DBAND` | Door versions of face-frame parts: display names start with "Door". Not every `D` code is a door: `DE` deck, `DS` drawer stretcher, `DG` drawer guide | [help] |
| `B` + letters, drawer box | `BS`, `BF`, `BBK`, `BBT` | Drawer box side, sub front, back, bottom. `BT` is Back Toe, `BO` is the cabinet bottom | [help] |
| `RO` + letters | `ROF`, `ROBK`, `ROS`, `ROBT`, `ROG` | Roll-out front, back, side, bottom, guide | [help] |
| `S` + two letters (no underscore) | `SLF`, `SRF`, `SFT`, `SST`, `SBT` | "Skin - ..." parts; do not confuse with `S_` codes | [help] |
| `_OPEN` suffix | `DOR_OPEN`, `DWR_OPEN`, `TRAY_OPEN` | An opening: a region that holds a door, drawer or tray | [measured] [analysis] |
| Trailing `A` | `S_VDIV` / `S_VDIVA`, `S_HDIV` / `S_HDIVA` | Two dividers with the same display name listed in two groups (Closet, Case); the difference is not stated | [help] [open] |
| `*BORE`, `*DADO` | `_HGCVBORE`, `DADOEX`, `DADO` | Machining operations (hole, line bore, dado). Name parts such as `V` (vertical), `CV` (cup), `AV` (anchor) are guesses | [measured] [open] |

---

## 2. The shape of a job tree

### 2.1 Where things sit

```
Job
  Room
    Wall
      Cab                                  cabinet root (CVCabinet; also counters, splashes)
        Case                               LU RU BO DE TO TS UB S_LSE S_RSE LF RF FB, legs S_LEGL
        Interior                           CO AS FS PT SH S_ASG, TRAY_OPEN
          TRAY_OPEN                        ROG, ROBOX   (ROBOX: DO ROF ROBT ROBK)
        Face                               DOR_OPEN DWR_OPEN FO MR MS, S_SHHRDW S_SHHRDWE
          DOR_OPEN                         S_HNGPLT, DOR, PANEL, BOARD
            DOR                            HNG S_DSLAB PULL, door bores, framed-door boards
          DWR_OPEN                         DG, DBOX
            DBOX                           DO DWR BBT BBK BF
              DWR                          S_DSLAB PULLD S_FPRAIL HOLEMASTER
```

Edges of this picture are the commonest parent links in the 34 jobs; each box also occurs elsewhere (section 6 gives the shares). `Case`, `Face` and `Interior` can appear as numbered variants such as `Face2` in real jobs. [measured]

### 2.2 What "kind" means in the tables

`kind` is the kit's own label, set by `authoring/aggregate_tree.py` from the object's class and parameters, not a Cabinet Vision word. [measured]

| Kind | Rule used | Typical codes |
|---|---|---|
| structure | Root of a tree level | `Job`, `Room`, `Wall`, `Cab` |
| container | Named `Case` / `Interior` / `Face`, or has children and no board parameters | `Case`, `DBOX`, `ROBOX` |
| opening | Carries `PARID` or `STYPE` | `CO`, `DOR_OPEN`, `MR` |
| door | Class `CVDoor` | `DOR`, `DWR`, `PANEL` |
| board | Carries `BAND`, `EDGE`, `_MATCH` or `_FIN` | `LU`, `TO`, `S_DSLAB` |
| hardware | Hinge, plate, connector, pull, guide, leg, shadowline classes | `HNG`, `DG`, `S_LEGL` |
| operation | Route, arc, dado, hole, line-bore, line classes | `ROUTE`, `HOLE`, `_HGCVBORE` |
| connection | Class `CVSmartFace`: a work plane on a board edge | `_BORECONN`, `_DADOCONN` |
| color-layer | Colour or material named body part of an imported 3D object | `WHITE`, `GLASS` |
| other | None of the above | `S_OBJ`, `LEG`, `S_WINDOW` |

`~` after a kind in Table A means: the code does not occur in the jobs, the kind is guessed from the help group, `[open]`.

### 2.3 Colour-named parts

`WHITE`, `BLACK`, `WOOD`, `GLASS`, `BRASS`, `CHROME` and similar are children of `Cab` in the jobs (`WHITE` alone 1440 times). The study of real job files explains them as the material-named bodies of imported 3D objects such as windows and appliances: the part names a mesh stored in the job and its DX/DY/DZ is the box the mesh is scaled into. [analysis] [measured]

### 2.4 Hardware and operations are often not stored

Cabinet Vision builds part of the displayed tree from the material schedule when it opens a job: drawer pulls (`PULLD`), mount holes (`HOLEMASTER`) and door edge bands (`DBAND`) can appear in the tree with no object in the file. [analysis] Operations reach a part in three ways: stored as a child of the part (`ROUTE`, `HOLE`, `DADO`), as a connection face on a board edge (`_BORECONN`), or from the hardware's material at load. [analysis]

---

## 3. Table A - the help's 155 part codes

Columns: **code**, **help name** (display name), **kind** (section 2.2), **usual parent** (most common parent and its share of that code's placements), **seen** (objects in jobs, `[measured]`), **what it is for**. A `[tag]` inside the last cell overrides the caption tag. Where the cell says only "Name only." the sources give nothing beyond the display name.

### Assembly > Closet (9 codes, 0 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `S_CLOSETPANEL` | Closet Panel | board~ | - | not seen in the sample jobs | Name only. |
| `S_CLOSETSHELF` | Closet Shelf | board~ | - | not seen in the sample jobs | Name only. |
| `S_VBSHELF` | VB Shelf | board~ | - | not seen in the sample jobs | Name only. |
| `S_CLOSETCOUNTER` | Closet Counter | board~ | - | not seen in the sample jobs | Name only. |
| `S_HEELSTP` | Heel Stop | board~ | - | not seen in the sample jobs | Name only. |
| `S_SLFLIP` | Shelf Lip | board~ | - | not seen in the sample jobs | Name only. |
| `S_SSLF` | Shoe Shelf | board~ | - | not seen in the sample jobs | Name only. |
| `S_VDIV` | Vertical Divider | board~ | - | not seen in the sample jobs | Name only. |
| `S_HDIV` | Horizontal Divider | board~ | - | not seen in the sample jobs | Name only. |
### Assembly > Case > Interior (24 codes, 18 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `LU` | Unfinished Left End | board | Case 98% | 303 in 22 jobs | Left end panel, interior material (unfinished). DX = cabinet depth less back thickness, DY = case height, DZ = end thickness [analysis]. Carries hinge-plate bores and line-bore operations [measured]. |
| `RU` | Unfinished Right End | board | Case 92% | 272 in 20 jobs | Right twin of LU; same size rule [analysis]. |
| `BO` | Bottom | board | Case 88% | 279 in 22 jobs | Cabinet bottom (not the drawer-box bottom BBT). DX = depth less back, DY = width between the ends, DZ = thickness [analysis]. |
| `DE` | Deck | board | Case 94% | 296 in 27 jobs | Deck. Same size rule as BO [analysis]. With a toe it sits on top of it; rotation AX=90 AY=90 [analysis]. |
| `UB` | Unfinished Back | board | Case 95% | 261 in 22 jobs | Back panel. DX = cabinet width, DY = case height, DZ = back thickness [analysis]. |
| `AS` | Adjustable Shelf | board | Interior 88% | 512 in 21 jobs | Adjustable shelf. Fills one CO opening: DX = depth less back less a schedule setback, DY = opening width less 2 side clearances [analysis]. Help rotation AX=-90 then AY=-90 [help]. |
| `SH` | Shelf | board | Interior 100% | 16 in 4 jobs | Shelf. How it differs from AS and FS is not stated [open]. |
| `FS` | Fixed Shelf | board | Interior 89% | 116 in 17 jobs | Fixed shelf. Sized off its CO opening like AS; shallower only in cabinets that hold roll-out boxes [analysis]. |
| `TO` | Top | board | Case 86% | 585 in 27 jobs | Top panel. DX = depth less back (less a top shadowline channel's depth), DY = width between ends, DZ = thickness; AX=-90 AY=-90 [analysis]. |
| `TS` | Top Stretcher | board | Case 72% | 65 in 10 jobs | Top stretcher. DX = its width (a schedule value), DY = its length between the ends, DZ = thickness [analysis]. The help's tutorial also calls DY its length [help]. |
| `WF` | Web Frame | board~ | - | not seen in the sample jobs | Name only. |
| `GU` | Gusset | board~ | - | not seen in the sample jobs | Name only. |
| `DS` | Drawer Stretcher | board | Interior 62% | 13 in 3 jobs | Drawer stretcher. Name only. |
| `NA` | Nailer | board | Cab 73% | 22 in 7 jobs | Nailer. Name only. |
| `SN` | Shelf Nailer | board~ | - | not seen in the sample jobs | Name only. |
| `PT` | Partition | board | Interior 100% | 17 in 5 jobs | Partition. Receives hinge-plate boring like the ends [help, UCS sample 3]. |
| `S_CBS` | Clipped Back Support | board | Case 67% | 9 in 2 jobs | Clipped back support. Name only; carries connections [measured]. |
| `S_ASG` | Adjustable Glass Shelf | board | Interior 100% | 38 in 7 jobs | Adjustable glass shelf. Name only. |
| `S_LSE` | Left Sub End | board | Case 94% | 34 in 12 jobs | Left sub end. Same size rule as LU (DX depth less back, DY case height, DZ thickness); AY=-90, sits at x 0 [analysis]. |
| `S_RSE` | Right Sub End | board | Case 100% | 55 in 14 jobs | Right sub end. Same size rule as S_LSE [analysis]. |
| `S_SHBN` | Shelf Bull Nose | board~ | - | not seen in the sample jobs | Name only. |
| `S_DIV` | Divider | board | Cab 50% | 6 in 2 jobs | Divider. Name only. |
| `S_VDIVA` | Vertical Divider | board~ | - | not seen in the sample jobs | Vertical divider. Name only; Dado operations were seen on it [analysis]. |
| `S_HDIVA` | Horizontal Divider | board~ | - | not seen in the sample jobs | Horizontal divider. Name only; Dado operations were seen on it [analysis]. |
### Assembly > Case > Exposed (11 codes, 7 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `LF` | Finished Left End | board | Case 88% | 26 in 10 jobs | Finished left end. Name only; an applied finished end can also appear as Case, DOR_OPEN, DOR, S_DSLAB [analysis]. |
| `RF` | Finished Right End | board | Case 71% | 38 in 9 jobs | Finished right end. Name only. |
| `FB` | Finished Back | board | Case 53% | 76 in 10 jobs | Finished back. Name only. |
| `SLF` | Skin - Left Finished | board~ | - | not seen in the sample jobs | Name only. |
| `SRF` | Skin - Right Finished | board~ | - | not seen in the sample jobs | Name only. |
| `PANEL` | Panel | door | DOR_OPEN 63% | 115 in 18 jobs | Panel. Its tree class is a door class (CVDoor), so it is a container of S_DSLAB like DOR [measured]. |
| `FILLER` | Filler | board | Case 100% | 7 in 3 jobs | Filler. Name only. |
| `LAMV` | Vertical Laminate | board~ | - | not seen in the sample jobs | Name only. |
| `LAMH` | Horizontal Laminate | board~ | - | not seen in the sample jobs | Name only. |
| `S_SNKSKRT` | Sink Skirt | board | Cab 100% | 12 in 2 jobs | Sink skirt. Name only; it is on the cabinet root, not in Case [measured]. |
| `S_FRSKRT` | Front Skirt | board | Cab 88% | 17 in 8 jobs | Front skirt. Name only. |
### Assembly > Face (5 codes, 2 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `S_SHRAIL` | Shadowline Rail | hardware~ | - | not seen in the sample jobs | Name only. |
| `S_SHEDGE` | Shadowline Edge | hardware~ | - | not seen in the sample jobs | Name only. |
| `S_SHHRDW` | Mid Shadowline Channel | hardware | Face 100% | 36 in 7 jobs | Mid shadowline channel (hardware class). DY = cabinet width [analysis]. |
| `S_SHHRDWE` | Outer Shadowline Channel | hardware | Face 100% | 61 in 7 jobs | Outer shadowline channel (hardware class). On top it shortens TO by the channel depth [analysis]. |
| `S_SHHRDWRB` | Shadowline Bracket | hardware~ | - | not seen in the sample jobs | Name only. |
### Assembly > Face > Frame (7 codes, 7 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `RS` | Right Stile | board | Face 100% | 6 in 2 jobs | Right stile of the face frame. Name only. |
| `LS` | Left Stile | board | Face 100% | 6 in 2 jobs | Left stile of the face frame. Name only. |
| `TR` | Top Rail | board | Face 100% | 8 in 3 jobs | Top rail of the face frame. Name only. |
| `BR` | Bottom Rail | board | Face 100% | 6 in 2 jobs | Bottom rail of the face frame. Name only. |
| `MS` | Mid Stile | opening | Face 100% | 54 in 9 jobs | Mid stile of the face frame. The kit classes it an opening because it carries opening parameters [measured]. |
| `MR` | Mid Rail | opening | Face 94% | 285 in 20 jobs | Mid rail of the face frame. Part of the opening tree [analysis]. |
| `BOARD` | Board | board | Cab 94% | 68 in 15 jobs | Generic board. Also the name the help's sample 1 gives to a part a UCS adds [help]. |
### Assembly > Toe > Structural (4 codes, 1 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `FT` | Front Toe | board~ | - | not seen in the sample jobs | Name only. |
| `BT` | Back Toe | board~ | - | not seen in the sample jobs | Name only. |
| `ST` | Side Toe | container | Cab 94% | 17 in 3 jobs | Side toe. In the sample jobs a container with only connection children [measured]. |
| `SL` | Sleepers | board~ | - | not seen in the sample jobs | Sleepers. Name only. |
### Assembly > Toe > Finished (3 codes, 0 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `SFT` | Skin - Front Toe | board~ | - | not seen in the sample jobs | Name only. |
| `SST` | Skin - Side Toe | board~ | - | not seen in the sample jobs | Name only. |
| `SBT` | Skin - Back Toe | board~ | - | not seen in the sample jobs | Name only. |
### Assembly > Banding (2 codes, 1 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `BNDEX` | Exterior Banding | board | RU 20% | 107 in 2 jobs | Exterior banding. Help sample 1 adds a BNDEX part for Euro cabinets [help]. |
| `BNBIN` | Interior Banding | board~ | - | not seen in the sample jobs | Name only. |
### Counter Top > Structural Top (4 codes, 0 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `RT` | Rough Top | board~ | - | not seen in the sample jobs | Name only. |
| `S_BU` | Build Up | board~ | - | not seen in the sample jobs | Name only. |
| `S_BUJE` | Joint Edge Build Up | board~ | - | not seen in the sample jobs | Name only. |
| `S_RSP` | Rough Splash | board~ | - | not seen in the sample jobs | Name only. |
### Counter Top > Finished Top (5 codes, 3 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `CT` | Counter Top Surface | board | Cab 100% | 8 in 3 jobs | Countertop surface board. Frame: AX=AY=-90, so its DX is depth, DY length, DZ thickness [analysis]. |
| `SP` | Splash | board | Cab 50% | 8 in 3 jobs | Splash. Name only. |
| `BN` | Bull Nose | board | Cab 100% | 6 in 2 jobs | Bull nose. Name only. |
| `S_TOPIN` | Inlay | board~ | - | not seen in the sample jobs | Name only. |
| `S_ENDCAP` | End Cap | board~ | - | not seen in the sample jobs | Name only. |
### Drawer Box (6 codes, 3 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `BS` | Drawer Box Side | board~ | - | not seen in the sample jobs | Drawer box side. Name only; no board BS in the sample jobs [measured]. |
| `BF` | Drawer Box Sub Front | board | Cab 58% | 65 in 6 jobs | Drawer box sub front. Name only. |
| `BBK` | Drawer Box Back | board | DBOX 74% | 183 in 13 jobs | Drawer box back. DX = box height, DY = box width, DZ = thickness [analysis]. |
| `BBT` | Drawer Box Bottom | board | DBOX 81% | 193 in 14 jobs | Drawer box bottom. DX = box width less joint allowances, DY = box depth less thickness and back scribe [analysis]. Not the cabinet bottom BO. |
| `S_BPT` | Drawer Box Partition | board~ | - | not seen in the sample jobs | Name only. |
| `S_BDI` | Drawer Box Divider | board~ | - | not seen in the sample jobs | Name only. |
### Roll Out (7 codes, 3 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `ROF` | Roll Out Front | board | ROBOX 91% | 111 in 11 jobs | Roll-out front. Name only. |
| `ROBK` | Roll Out Back | board | ROBOX 100% | 21 in 3 jobs | Roll-out back. Name only. |
| `ROS` | Roll Out Side | board~ | - | not seen in the sample jobs | Name only. |
| `ROBT` | Roll Out Bottom | board | ROBOX 100% | 59 in 7 jobs | Roll-out bottom. Name only. |
| `ROLAM` | Roll Out Laminate | board~ | - | not seen in the sample jobs | Name only. |
| `S_ROPT` | Roll Out Partition | board~ | - | not seen in the sample jobs | Name only. |
| `S_RODI` | Roll Out Divider | board~ | - | not seen in the sample jobs | Name only. |
### Colors (7 codes, 5 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `RED` | Red | color-layer | Cab 100% | 2 in 2 jobs | Colour-named body part of an imported 3D object (see section 2.3) [analysis]. |
| `BLUE` | Blue | color-layer | Cab 100% | 2 in 2 jobs | Same as RED. |
| `YELLOW` | Yellow | color-layer~ | - | not seen in the sample jobs | Same as RED. |
| `BLACK` | Black | color-layer | Cab 100% | 826 in 16 jobs | Same as RED. |
| `GREEN` | Green | color-layer~ | - | not seen in the sample jobs | Same as RED. |
| `GRAY` | Gray | color-layer | Cab 100% | 13 in 7 jobs | Same as RED. |
| `WHITE` | White | color-layer | Cab 100% | 1440 in 13 jobs | Same as RED. The most frequent node in the sample jobs [measured]. |
### Room (16 codes, 8 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `WALL` | Wall | board | Cab 100% | 21 in 5 jobs | A part under Cab (not the room-level Wall in Table B). A dado on it was seen, a soffit detail [analysis]. |
| `FLOOR` | Floor | color-layer~ | - | not seen in the sample jobs | Name only. |
| `CEIL` | Ceiling | color-layer~ | - | not seen in the sample jobs | Name only. |
| `WOOD` | Wood | color-layer | Cab 100% | 39 in 12 jobs | Material-named body part of an imported 3D object, e.g. a window frame [analysis]. |
| `CHROME` | Chrome | color-layer | Cab 58% | 19 in 6 jobs | Same as WOOD (fridge body, hardware layers) [analysis]. |
| `GLASS` | Glass | color-layer | Cab 100% | 42 in 13 jobs | Same as WOOD (window glass) [analysis]. |
| `BRASS` | Brass | color-layer | Cab 100% | 39 in 13 jobs | Same as WOOD [analysis]. |
| `PLANT` | Plant | color-layer~ | - | not seen in the sample jobs | Name only. |
| `CLOTH` | Cloth | color-layer~ | - | not seen in the sample jobs | Name only. |
| `PORC` | Porcelain | color-layer | Cab 100% | 4 in 3 jobs | Same as WOOD (porcelain body). |
| `LOCK` | Lock | color-layer~ | - | not seen in the sample jobs | Name only. |
| `S_APANEL` | Appliance Panel | color-layer~ | - | not seen in the sample jobs | Name only. |
| `S_COMPUTER` | Computer | board | Cab 100% | 2 in 2 jobs | Computer. Name only; a body part of an imported object [measured]. |
| `S_APPLIANCE` | Appliance | color-layer~ | - | not seen in the sample jobs | Appliance body part (fridge example) [analysis]. |
| `S_STAINLESS` | Stainless Steel | color-layer | Cab 33% | 6 in 4 jobs | Stainless steel; the kit classes it a colour layer, mostly under Cab [measured]. |
| `S_MIR` | Mirror | color-layer~ | - | not seen in the sample jobs | Name only. |
### Door > Frame (6 codes, 4 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `DRS` | Door Right Stile | board | DOR 100% | 8 in 3 jobs | Door right stile. Framed doors are containers of stiles, rails and a centre panel [analysis]. |
| `DLS` | Door Left Stile | board | DOR 100% | 8 in 3 jobs | Door left stile. See DRS. |
| `DTR` | Door Top Rail | board | DOR 100% | 8 in 3 jobs | Door top rail. See DRS. |
| `DBR` | Door Bottom Rail | board | DOR 100% | 8 in 3 jobs | Door bottom rail. See DRS. |
| `DMS` | Door Mid Stile | board~ | - | not seen in the sample jobs | Name only. |
| `DMR` | Door Mid Rail | board~ | - | not seen in the sample jobs | Name only. |
### Door > Panel (6 codes, 3 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `DRP` | Door Raised Panel | board | Cab 100% | 11 in 2 jobs | Door raised panel. Name only. |
| `DFP` | Door Flat Panel | board~ | - | not seen in the sample jobs | Name only. |
| `DGP` | Door Glass Panel | board | DOR 100% | 8 in 3 jobs | Door glass panel. Name only. |
| `DVS` | Door Vertical Slats | board~ | - | not seen in the sample jobs | Name only. |
| `DHS` | Door Horizontal Slats | board~ | - | not seen in the sample jobs | Name only. |
| `S_DSLAB` | Door Slab | board | DOR 50% | 878 in 25 jobs | The board Cabinet Vision cuts for a door or drawer front; DOR or DWR above it is only the container. Own DZ is the front thickness [analysis]. |
### Door > Banding (1 code, 1 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `DBAND` | Door Edge Banding | board | S_DSLAB 100% | 94 in 2 jobs | Door edge-band line under a slab: one per banded edge (BAND letters), materialised from the schedule, no stored board [analysis]. |
### Door > Molding (2 codes, 0 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `S_APPLIE` | Applied Inside Edge Molding | board~ | - | not seen in the sample jobs | Name only. |
| `S_APPLOE` | Applied Outside Edge Molding | board~ | - | not seen in the sample jobs | Name only. |
### Pull (3 codes, 3 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `PULL` | Door Pull | hardware | DOR 100% | 69 in 3 jobs | Door pull. Often a schedule line with no model (nothing drawn) [analysis]. |
| `PULLD` | Drawer Pull | hardware | DWR 59% | 61 in 3 jobs | Drawer pull. Same mechanism as PULL; child of DWR or BBT [measured]. |
| `S_FPRAIL` | Finger Pull | hardware | DWR 73% | 45 in 2 jobs | Finger-pull rail: a C-profile hooked over the top edge of the front (_EDGWP=3), made shorter than DWR by the profile [analysis]. |
### Hinge (8 codes, 2 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `HNG` | Hinge | hardware | DOR 100% | 1018 in 22 jobs | Hinge, on the door. Carries cup and anchor bores for the door [analysis]. |
| `HNG45` | 45 Corner Hinge | hardware~ | - | not seen in the sample jobs | Name only. |
| `HNG90` | 90 Corner Hinge | hardware~ | - | not seen in the sample jobs | Name only. |
| `S_HNGDD` | Double Door Hinge | hardware~ | - | not seen in the sample jobs | Name only. |
| `S_HNGPLT` | Hinge Plate | hardware | DOR_OPEN 100% | 1018 in 22 jobs | Hinge plate, on the opening (DOR_OPEN), not on the door [measured]. |
| `S_HNGPLT45` | Hinge Plate 45 | hardware~ | - | not seen in the sample jobs | Name only. |
| `S_HNGPLT90` | Hinge Plate 90 | hardware~ | - | not seen in the sample jobs | Name only. |
| `S_HNGPLTDD` | Hinge Plate Double Door | hardware~ | - | not seen in the sample jobs | Name only. |
### Drawer Guide (3 codes, 2 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `DG` | Drawer Guide | hardware | DWR_OPEN 99% | 635 in 21 jobs | Drawer guide (runner), handed: AY=+90 left, -90 right with _MIRROR=3; chosen by the opening's BOXD and BOXH [analysis]. |
| `ROG` | Roll Out Guide | hardware | TRAY_OPEN 100% | 250 in 15 jobs | Roll-out guide, same handing and sizing rule as DG; child of TRAY_OPEN [analysis]. |
| `ROSG` | Roll Out Shelf Guide | hardware~ | - | not seen in the sample jobs | Name only. |
### Molding (9 codes, 0 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `CROWN` | Crown | board~ | - | not seen in the sample jobs | Name only. |
| `S_LIGHTRL` | Light Rail | board~ | - | not seen in the sample jobs | Name only. |
| `S_SCRIBE` | Scribe | board~ | - | not seen in the sample jobs | Name only. |
| `S_BABOARD` | Base Board | board~ | - | not seen in the sample jobs | Name only. |
| `S_CHRAIL` | Chair Rail | board~ | - | not seen in the sample jobs | Name only. |
| `S_CASING` | Casing | board~ | - | not seen in the sample jobs | Name only. |
| `S_APPLM` | Applied | board~ | - | not seen in the sample jobs | Name only. |
| `S_BEAD` | Bead | board~ | - | not seen in the sample jobs | Name only. |
| `S_CEILING` | Ceiling | board~ | - | not seen in the sample jobs | Name only. |
### Wire Baskets (1 code, 0 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `S_WB` | Wire Basket | hardware~ | - | not seen in the sample jobs | Name only. |
### Closet Rod (2 codes, 0 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `S_CLOSETPOLE` | Closet Pole | hardware~ | - | not seen in the sample jobs | Name only. |
| `S_CLOSETROD` | Closet Rod | hardware~ | - | not seen in the sample jobs | Closet rod. The help lists a LEN parameter for rod length [help]. |
### Sliding Door Rail (4 codes, 0 seen) [help] [measured]
| Code | Help name | Kind | Usual parent | Seen | What it is for |
|---|---|---|---|---|---|
| `S_SLDR` | Sliding Door Rail | hardware~ | - | not seen in the sample jobs | Name only. |
| `S_SLDRRLRT` | Sliding Door Roller (top) | hardware~ | - | not seen in the sample jobs | Name only. |
| `S_SLDRB` | Sliding Door Rail (bottom) | hardware~ | - | not seen in the sample jobs | Sliding door rail (bottom). The help lists LEN for rail length [help]. |
| `S_SLDRRLRB` | Sliding Door Roller (bottom) | hardware~ | - | not seen in the sample jobs | Name only. |

---

## 4. Table B - tree objects the help's part list does not name

These occur in the jobs, are not in the 155-code list, and many are the objects a script most often touches. [measured] "Seen" is objects in jobs.

### B.Structure [measured]
| Code | Kind | Usual parent | Seen | What it is |
|---|---|---|---|---|
| `Job` | structure | - | 34 in 34 jobs | Top of the tree. Job-level parameters live here and every object below can read them [help]. |
| `Room` | structure | Job 100% | 63 in 34 jobs | Room level (class CVFloorLevel). Room parameters override job ones for everything below [help]. |
| `Wall` | structure | Room 100% | 313 in 34 jobs | A wall of the room. Parent of every cabinet root in the sample jobs [measured]. Not the same object as the part WALL. |
| `Cab` | structure | Wall 100% | 1039 in 32 jobs | Cabinet root; the `Cab` prefix in UCS:M means this object. Classes CVCabinet, CVCounter, CVSplash, CVFloorAsm [measured]. DX = width, DY = height, DZ = depth [help]. |
### B.Containers [measured]
| Code | Kind | Usual parent | Seen | What it is |
|---|---|---|---|---|
| `Case` | container | Cab 99% | 671 in 28 jobs | Container of the carcass: ends, bottom, deck, top, back, legs [measured]. Special object that holds parts and has its own parameters [help]. |
| `Interior` | container | Cab 99% | 693 in 28 jobs | Container of the inner parts: CO openings, shelves, partitions, tray openings [measured]. Special container [help]. |
| `Face` | container | Cab 99% | 693 in 28 jobs | Container of the face: door and drawer openings, face-frame mid parts, shadowline channels [measured]. Holds face frame, doors and drawers [help]. |
| `DBOX` | container | DWR_OPEN 90% | 349 in 21 jobs | Drawer-box container under DWR_OPEN: holds DO, DWR, BBT, BBK, BF [measured]. Its DX/DY/DZ are the drawer box width, height, depth [analysis]. |
| `ROBOX` | container | TRAY_OPEN 100% | 125 in 15 jobs | Roll-out box container under TRAY_OPEN: holds DO, ROF, ROBT, ROBK [measured]. |
### B.Openings [measured]
| Code | Kind | Usual parent | Seen | What it is |
|---|---|---|---|---|
| `CO` | opening | Interior 94% | 2333 in 28 jobs | Case opening: the free region between ends, bottom and top. Shelves are sized from the CO they fill, not from the cabinet [analysis]. A virtual box, drawn nowhere [analysis]. |
| `FO` | opening | Face 90% | 563 in 27 jobs | Opening under Face (the name suggests Face Opening) [open]. A virtual box [analysis]. |
| `DO` | opening | DBOX 66% | 474 in 21 jobs | Interior opening of a drawer or roll-out box, under DBOX or ROBOX [measured]. A virtual box; its DY does not follow the part placement rule [analysis]. |
| `DOR_OPEN` | opening | Face 86% | 615 in 24 jobs | Door opening: the region a door fills. Children: S_HNGPLT, DOR, PANEL, BOARD [measured]. Also seen under Case for applied end panels [analysis]. |
| `DWR_OPEN` | opening | Face 90% | 357 in 21 jobs | Drawer opening: children DG, DBOX, DWR [measured]. Carries the drawer box depth and side height parameters BOXD and BOXH [analysis]. |
| `TRAY_OPEN` | opening | Interior 100% | 125 in 15 jobs | Tray or roll-out opening under Interior: children ROG, ROBOX [measured]. Also carries BOXD and BOXH [analysis]. |
### B.Doors and drawer fronts [measured]
| Code | Kind | Usual parent | Seen | What it is |
|---|---|---|---|---|
| `DOR` | door | DOR_OPEN 100% | 530 in 23 jobs | Door container (class CVDoor). Children: HNG, S_DSLAB, PULL, door bores, framed-door boards [measured]. Its DX/DY/DZ is the front it fills, not a board [analysis]. |
| `DWR` | door | DBOX 97% | 239 in 18 jobs | Drawer-front container (class CVDoor), child of DBOX in 232 of 239 cases [measured]. Children: S_DSLAB, PULLD, S_FPRAIL, HOLEMASTER [measured]. |
### B.Hardware [measured]
| Code | Kind | Usual parent | Seen | What it is |
|---|---|---|---|---|
| `S_HDWCON` | hardware | TO 30% | 2758 in 19 jobs | Cam connector (class CVConnector). Sits on a board edge: X = board DZ, Y along the edge, AZ=-90, _EDGWP 1 or 3 [analysis]. |
| `S_LEGL` | hardware | Case 100% | 1030 in 22 jobs | Leg leveler (class CVLegLeveler), child of Case. AX=90 points its local +z down. DX=DY=DZ=0, the shape comes from the catalog [analysis]. |
### B.Operations [measured]
| Code | Kind | Usual parent | Seen | What it is |
|---|---|---|---|---|
| `HOLEMASTER` | operation | DE 65% | 456 in 3 jobs | Hole operation (class CVHoleOp), label Back/Front Primary Hole. Seen on DE, DWR, TO, BO [measured]; it is hardware-projected onto the part [analysis]. |
| `_HGAVBORE` | operation | DOR 100% | 178 in 3 jobs | Hinge anchor hole, on the door (DOR) [measured]. Anchor holes are 3 to 8 mm wide [analysis]. |
| `_HGCVBORE` | operation | DOR 100% | 89 in 3 jobs | Hinge cup hole, on the door; about 35 mm wide [analysis]. |
| `_HPVBORE` | operation | RU 37% | 166 in 3 jobs | Mount hole for a hinge plate, on the end panels and partitions [measured]. Not a shelf pin [analysis]. |
| `_CNRFVBORE` | operation | RU 26% | 132 in 3 jobs | Bolt hole of a cam joint, 5 mm by 13 mm deep [analysis]. |
| `_CNRFCVBORE` | operation | TO 24% | 132 in 3 jobs | Cam hole of a cam joint, 18 mm wide [analysis]. Pairs with _CNRFVBORE on the mating part [analysis]. |
| `DADOEX` | operation | AS 51% | 95 in 11 jobs | Front dado operation (class CVDadoExOp) [analysis]. |
| `ROUTE` | operation | LU 25% | 81 in 16 jobs | Route operation (class CVRouteOp), a child of the board it cuts. A route whose depth equals the part's DZ is a cut-out, a shallower one a pocket [cv-verified]. |
| `HOLE` | operation | BO 27% | 44 in 4 jobs | Hole operation (class CVHoleOp) on ends and bottoms [measured]. How it relates to the dowel-hole master CABHOLE seen in job files is [open]. |
| `ARC` | operation | DE 47% | 36 in 7 jobs | Arc or circle operation (class CVArcOp): DX = diameter for a circle [analysis]. |
| `LINE` | operation | FS 38% | 32 in 4 jobs | Line operation (class CVLineOp). Name and class only. |
| `LBORE` | operation | LU 50% | 24 in 2 jobs | Line-bore operation (class CVLineboreOp). Name and class only. |
| `DADO` | operation | BO 100% | 12 in 2 jobs | Dado operation (class CVDadoOp) [measured]; job files also spell it Dado on dividers [analysis]. |
### B.Connections [measured]
| Code | Kind | Usual parent | Seen | What it is |
|---|---|---|---|---|
| `_BORECONN` | connection | TO 30% | 2099 in 22 jobs | Screw-boring connection face on a board edge (connection id 40, assembly boring). Not a cut, a work plane that names the mating part [analysis]. |
| `_HRDWCONN` | connection | TO 31% | 983 in 17 jobs | Cam-hardware connection face (connection id 36) [analysis]. Same record type as _BORECONN. |
| `_LBORECONN` | connection | AS 79% | 737 in 15 jobs | Line-bore connection face, adjustable shelves only (connection id 33, search limit -0.5 mm) [analysis]. |
| `_DADOCONN` | connection | Cab 25% | 293 in 14 jobs | Dado connection face (connection ids 16 to 23); its _NORM is the dado depth [analysis]. |
| `_IJCONN` | connection | TO 47% | 139 in 2 jobs | Connection face; class CVSmartFace [measured]. Relation to IntelliJoints is unknown [open]. |
| `IJOINT` | connection | FB 60% | 50 in 2 jobs | Connection face; class CVSmartFace [measured]. An IntelliJoint is a connector with no 3D model, operations only [analysis]; whether this node is one is [open]. |
| `IJNT8` | connection | S_DIV 100% | 9 in 2 jobs | Connection face, class CVSmartFace; meaning of the 8 unknown [open]. |
| `IJNT9` | connection | BO 100% | 8 in 2 jobs | Connection face, class CVSmartFace; meaning of the 9 unknown [open]. |
| `_SETCONN` | connection | FS 100% | 14 in 2 jobs | Connection face on fixed shelves, class CVSmartFace; meaning unknown [open]. |
### B.Other objects [measured]
| Code | Kind | Usual parent | Seen | What it is |
|---|---|---|---|---|
| `SPLASH` | board | Cab 100% | 4 in 2 jobs | Counter splash object (class CVSplash), child of Cab in 4 cases [measured]. A counter or splash root stores DX = depth, DY = length, DZ = thickness [analysis]. |
| `S_OBJ` | other | Cab 100% | 45 in 13 jobs | Furnishing sub-part of an imported 3D object (oven, sink); wears a mesh from the job [analysis]. |
| `LEG` | other | Case 100% | 32 in 2 jobs | Leg (class CVLeg), child of Case. Name and class only. |
| `S_WINDOW` | other | Cab 100% | 16 in 2 jobs | Window object under Cab; its bodies are WOOD, GLASS, BRASS parts [analysis]. |

`Wall` is named in the help only as the Room-group part `WALL`; the structure node `Wall` and the board `WALL` are different objects with names that differ only in case. Whether `For Each WALL Part` also reaches the room level is [open].

---

## 5. Orientation

### 5.1 The nine parameters

Almost every object has these nine; they say where it sits. [help]

| Parameter | Meaning | Source |
|---|---|---|
| `X` `Y` `Z` | Position of the object's origin, **in the parent's frame**: X right (+) and left (-), Y up (+), Z forward (+) | [help] |
| `DX` | Width of a part (the board's own width, not the cabinet's: section 5.3); width of an assembly or wall | [help] |
| `DY` | Length of a part (along the board: section 5.3); height of an assembly or wall | [help] |
| `DZ` | Thickness of a part; depth of an assembly or wall | [help] |
| `AX` `AY` `AZ` | Rotation about the X, Y, Z axis, in degrees; the axis does not move with the part | [help] |

- Rotation order is X, then Y, then Z; positive is counter-clockwise looking toward the origin of the axis. [help] In matrix form: `local = T(X,Y,Z) * Rz(AZ) * Ry(AY) * Rx(AX)`, checked against Cabinet Vision's own front view with all three angles at 45 degrees. [cv-verified]
- Angles are degrees even where the file stores them with a length tag. [analysis]
- "Every part is built the same way ... then moved into place": the same building orientation for rail, stile, end, door, drawer bottom. [help]
- A part's origin is its bottom, back, left corner (the help's reference-point dot; the job-file study says "left-bottom-inner"). [help] [cv-verified] That is why a stretcher's `Y` is `Cab.DY - DZ` once it is rotated flat. [help]
- World directions in a cabinet: x along the wall, y up, z out of the wall into the room. [analysis] Every object is placed through its parent's frame, no level skipped (work planes, openings and geometry-less assemblies included). [cv-verified]
- The help says only the nine are stored on each part and everything else is found up the tree; real parts also store `BAND`, `EDGE`, `PID` and more (section 7). [help] [measured]

### 5.2 Rotations seen on real parts

| Part | Rotation | What it does | Source |
|---|---|---|---|
| `TO` | `AX=-90 AY=-90` | Lies flat, between the ends, back to front | [analysis] |
| `DE` | `AX=90 AY=90` | Flat on the toe | [analysis] |
| `S_LSE` | `AY=-90` | Stands as the left side panel at x 0 | [analysis] |
| `AS` | `AX=-90`, then `AY=-90` | The help's worked example; "angled shelf" is `AY=-75`, `AZ=-90` | [help] |
| `CT` (counter) | `AX=AY=-90` | x = depth, y = length along the wall, z = thickness up | [analysis] |
| `S_LEGL` | `AX=90` | Local +z points down | [analysis] |
| `DG` / `ROG` | `AY=+90` left, `AY=-90` right plus `_MIRROR=3` | Handed runner; a rotation alone cannot make the mirror twin | [analysis] |
| `S_HDWCON` | `AX=0 AY=0 AZ=-90`, `_EDGWP` 1 or 3 | Cam connector on a board edge | [analysis] |
| `_BORECONN` etc. | all six placement values 0 | A work plane, not a placed part | [analysis] |

### 5.3 Which board dimension is which

Sizes as rules derived from the cabinet box reproduce them: `W` `H` `D` = cabinet DX, DY, DZ; `t` = board thickness; `Hc` = case height; `Wi` = `W` less the two end thicknesses. They match 1,922 of 1,963 boards in 184 files; the rest are hand-resized or special builds. [analysis]

| Family | Codes | DX | DY | DZ | Source |
|---|---|---|---|---|---|
| Ends | `LU` `RU` `S_LSE` `S_RSE` | depth, `D` less back thickness | `Hc` (up) | end thickness | [analysis] |
| Back | `UB` | `W` | `Hc` | back thickness | [analysis] |
| Bottom, deck | `BO` `DE` | depth, `D` less back | `Wi` (across) | `t` | [analysis] |
| Top | `TO` | depth, `D` less back (less a top shadowline channel) | `Wi` | `t` | [analysis] |
| Stretcher | `TS` | its width (schedule value) | `Wi` (its length) | `t` | [analysis] [help] |
| Shelves | `FS` `AS` | depth, `D` less back less a setback | the `CO` opening width (`AS`: less 2 clearances) | `t` | [analysis] |
| Door, drawer front | `DOR` `DWR` | width | height | front thickness | [analysis] |
| Door slab | `S_DSLAB` | width | height (shorter than `DWR` by a finger-pull profile) | front thickness | [analysis] |
| Drawer box bottom | `BBT` | box width less joint allowances | box depth less `t` and back scribe | `t` | [analysis] |
| Drawer box back | `BBK` | box height | box width | `t` | [analysis] |
| Counter, splash roots | `Cab` of class CVCounter / CVSplash | depth | length along the wall | thickness | [analysis] |
| Toe, face frame, door frame, drawer-box side, roll-out parts | `FT` `BT` `ST` `SL` `RS` `LS` `TR` `BR` `MS` `MR` `DLS` `DRS` `DTR` `DBR` `BS` `ROF` `ROBT` `ROBK` | not known | not known | not known | [open] |

Read the pattern: for a flat carcass board `DX` is front-to-back, `DY` is across, `DZ` is thickness; for an end `DY` is height; for a drawer-box bottom the roles of `DX` and `DY` swap. Thickness comes from the material, so a board's `DZ` needs no equation. [help]

**The help's words "width" and "length" (section 5.1) describe the board, not the cabinet.** A shelf's "width" (`DX`) is its front-to-back depth and its "length" (`DY`) runs across the cabinet. Before you change a size, read the row above for that board.

**Where things sit on a flat board.** A shelf (`AS`) and a top (`TO`) are rotated `AX=-90`, `AY=-90` (section 5.2). Putting that rotation through the matrix in section 5.1 gives: the board's own X axis points forward, its Y axis points right, its Z axis points up. So on such a board `X = 0` is the back edge and `X = DX` the front edge; `Y = 0` is the left edge and `Y = DY` the right edge; `Z = 0` is the underside and `Z = DZ` the top face. [help] for the rotation and its direction, [cv-verified] for the matrix; the result agrees with the sizes above. A fixed shelf (`FS`) and a bottom (`BO`) have the same sizes as these; that they carry the same rotation is [open]. A deck (`DE`) is rotated the other way (`AX=90`, `AY=90`) and is not covered by this paragraph.

**A child is placed in its parent's frame** (section 5.1). A hole, route or piece of hardware you add to a shelf is therefore positioned along the shelf's own axes: "30 mm back from the front edge" is `X = :DX - 30mm`, and "evenly across" is spread along `Y` from 0 to `:DY`. Check the first result on one shelf.

### 5.4 Edge numbers

Edges of a board are numbered counter-clockwise looking at the front of the part: 1 bottom (y = 0), 2 right (x = DX), 3 top (y = DY), 4 left (x = 0), in the **board's own** axes, not the cabinet's. The same index is used by `BAND` letters (one per edge), by connection faces (`_EDGWP`) and by connectors. [cv-verified] Values 5 to 9 occur on shaped panels and are not decoded. [open]

A connection face stores `DX` = the board's thickness, `DY` = the edge length, `DZ` = 0 or the thickness; placement values all 0. A connector on it uses X = board thickness, Y along the edge. [analysis]

### 5.5 Resizing without mistakes

```
;U_ShelfDepth example: make adjustable shelves 3 mm shallower on base cabinets
For Each AS Part
If Cab.CLASS == 1 Then
DX -= 3mm
End If
```

This script changes `DX` because an adjustable shelf's DX is its front-to-back depth. [analysis] The same line on `BBT` would change the box width. [analysis]

A part you add by script is placed by its own nine values. Help sample 1 adds a board to a shelf with `X = 0`, `Y = :DZ` (the shelf's thickness), `Z = :DX` (the shelf board's own width, which is its front-to-back depth) and `DY = :DY` (the shelf board's length, across the opening). [help] This agrees with section 5.3.

---

## 6. Picking the target

In `For Each` join codes with a vertical bar: `For Each LU|RU Part`. [help] "Path" is the usual route from the cabinet root, with its share of real placements, from `python tools/ucs.py path Cab <code>`. [measured] Classes are the words in `04-ucs-m-language.md` section 3.1.

| Request | Codes | Class word | Usual path | Watch out |
|---|---|---|---|---|
| The left end | `LU` unfinished; `LF` finished; `S_LSE` sub end | `Part` [help] | `Cab.Case.LU` (98%) | One cabinet has one kind per end: test `Cab.LEnd`; with `LEnd = ASM_END_UNFINISHED` the sample reads `CAB.CASE.LU.DZ` [help]. Pairing `LF` with finished end is by name [open] |
| The right end | `RU`, `RF`, `S_RSE` | `Part` | `Cab.Case.RU` (92%) | Same as left; use `REnd` |
| Both ends, any finish | `LU` `RU` `LF` `RF` | `Part` | as above | Sub ends and applied end panels (`Case` > `DOR_OPEN` > `DOR` > `S_DSLAB`) are separate targets [analysis] |
| All shelves | `AS` `FS` `SH` `S_ASG` | `Part` | `Cab.Interior.AS` (88%) | Counts: `AS` 512, `FS` 116, `SH` 16, `S_ASG` 38 [measured]. The help's sample 1 uses `AS` and `FS` only [help] |
| Adjustable shelves only | `AS` | `Part` | `Cab.Interior.AS` (88%) | `S_ASG` is a separate glass adjustable shelf. Many shelves share a name: reach the n-th with `@n` [help] |
| The top, bottom, deck | `TO` `BO` `DE`; `TS` stretcher | `Part` | `Cab.Case.TO` (86%) | `BO` is not the drawer-box bottom `BBT` |
| Every door | `DOR` container; `S_DSLAB` slab; `PANEL` | `Part` or `Door` | `Cab.Face.DOR_OPEN.DOR` (86%) | Both classes occur for `DOR` [shop]; whether they differ is [open]. `S_DSLAB` is also under `DWR`: test `:Name` (the parent's name) `== 'DWR'` [help] |
| The door slab / drawer-front slab | `S_DSLAB` | `Part` | `Cab.Face.DOR_OPEN.DOR.S_DSLAB` (43%) | 442 under `DOR`, 233 under `DWR`, 138 directly under `Cab` [measured] |
| The drawer front | `DWR` container, then `S_DSLAB` | `Part` | `Cab.Face.DWR_OPEN.DBOX.DWR` (78%) | `DrwFront` is a valid class in the help; which codes it matches is [open] |
| Drawer box bottom, back, sub front | `BBT`, `BBK`, `BF` | `Part` | `Cab.Face.DWR_OPEN.DBOX.BBT` (66%) | Box sides `BS` do not occur in the sample jobs [measured] |
| Drawer box sides | `BS` | `Part` | not seen | Name only; no path known [open] |
| The back | `UB` unfinished; `FB` finished | `Part` | `Cab.Case.UB` (95%) | Back thickness is the thin dimension `DZ` [analysis] |
| The toe kick | `FT` `BT` `ST` `SL`; skins `SFT` `SST` `SBT`; legs `S_LEGL` | `Part` | `Cab.ST` (94%) | Sample jobs mostly use legs under `Case` and the cabinet's `TOEH` parameter (toe height); the toe boards are rare [measured] |
| The countertop | `CT` board; `SP` splash; `BN` bull nose | `Part` | `Cab.CT` | The counter root is a `Cab` with class CVCounter [measured]; its `Class` word is [open] |
| Hinges | `HNG` hinge, on the door; `S_HNGPLT` plate, on the opening | `Hinge` or `Part` (both occur) [shop]; `HingePlate` [help] | `Cab.Face.DOR_OPEN.DOR.HNG` (86%) and `Cab.Face.DOR_OPEN.S_HNGPLT` (86%) | `HNG` is under `DOR`, the plate under `DOR_OPEN` [measured]. Hinge bores: `_HGCVBORE` cup, `_HGAVBORE` anchor, `_HPVBORE` plate; class word `Operation` [help] |
| Pulls | `PULL` door; `PULLD` drawer; `S_FPRAIL` finger rail | `Pull` or `Part` (both occur) [shop] | `Cab.Face.DOR_OPEN.DOR.PULL` (86%) | `PULLD` is under `DWR` or `BBT` [measured]; its class is [open] |
| Drawer guides | `DG`, `ROG` | `Guide` [help] | `Cab.Face.DWR_OPEN.DG` (89%) | Guides are handed (section 5.2) |
| Door or drawer opening | `DOR_OPEN` `DWR_OPEN` `TRAY_OPEN` | `Opening` [shop] | `Cab.Face.DOR_OPEN` (86%) | Virtual box; also under `Case` for applied panels [measured] |
| The cabinet | `Cab` | `Assembly` [help] | `Cab` | Test `Cab.Class` first (`ASM_CLASS_BASE` ...) [help] |

Operation names the help lists for `For Each ... Operation` or `Linebore`, beyond the codes above: line bore `LFVBORE` `LRVBORE`; guide bore `GFVBORE` `GMVBORE` `GRVBORE`; hinge bore `HPBORE` plate, `HCBORE` cup, `HCABORE` cup anchor; construction boring `LEFHBORE` ... `RERHBORE`; dados `TODADO` `BODADO` `UBDADO` `PTDADO` and others. [help] Look one up with `python tools/ucs.py part HCBORE` (the full list is in `data/ucs_m.json` under `operation_names`). Whether `HPBORE` / `HCBORE` / `HCABORE` are the same operations as the job-side `_HPVBORE` / `_HGCVBORE` / `_HGAVBORE` is [open].

---

## 7. Parameters commonly present

Share = objects with the parameter, of that code's objects in the jobs. The help text is the first sentence of the help entry; `[not in the help]` is the flag `tree <code> --all` prints. [measured] [help]

### 7.1 Cab, the cabinet root (the nine placement values are on 97% to 99%) [measured] [help]
| Parameter | Cab share | Help says |
|---|---|---|
| `PRICE` | 99% | Specifies the price for the cabinet |
| `WEIGHT` | 99% | Specifies a Weight |
| `CUBES` | 99% | Specifies a Cubic dimension |
| `LEND` | 69% | Returns the left end type of cabinet |
| `REND` | 69% | Returns the Right End Type for Cabinet |
| `LADJ` | 69% | Returns the object or condition to the left of the cabinet |
| `RADJ` | 69% | Returns the object or condition to the right of the cabinet |
| `EURO` | 70% | Returns the construction style of cabinet |
| `CABNO` | 59% | Specifies the unique Assembly number of an Assembly |
| `TOEH` | 32% | Specifies the Cabinet toe height |
| `FINBK` | 56% | Specifies the whether the Cabinet Back is finished or not |
| `_NOCNC` | 46% | Specifies whether the Library Part will be Output to CNC or not |
| `_MATCH` | 55% | Specifies a Local vs Global Primary Operation |
| `DELALL` | 35% | Specifies the deletion of all parts |
| `REVL` | 20% | Specifies the door and/or drawer face reveal for left side of cabinet face... |
| `REVR` | 20% | Specifies the door and/or drawer face reveal for right side of cabinet face... |
| `REVT` | 20% | Specifies the door and/or drawer face reveal for top of cabinet face... |
| `REVB` | 23% | Specifies the Door and/or Drawer Front Reveal for bottom of Cabinet face... |
| `ETL` | 33% | Specifies the left end type of cabinet |
| `ETR` | 32% | Specifies the right end type of cabinet |
| `HTOP` | 8% | Specifies the type oftop in cabinet (case top) |
| `HBOT` | 6% | Specifies the Assembly Bottom condition |
| `BKTYPE` | 10% | Specifies the type of back in an Assembly Note: If BKTYPE is not present... |
| `_MS6011` | 9% | [not in the help] |
| `_DP6011` | 9% | [not in the help] |
| `_CS1` | 5% | [not in the help] |
| `_x` | 5% | [not in the help] |
### 7.2 A typical board, LU (the nine placement values are on 100%) [measured] [help]
| Parameter | LU share | Help says |
|---|---|---|
| `EDGE` | 100% | Specifies the edge that will go against the back pins on a P2P machine.... |
| `ETL` | 100% | Specifies the left end type of cabinet |
| `PID` | 99% | Returns the Part Identification Number |
| `BAND` | 97% | Specifies the type of banding on a parts edge |
| `NCID` | 53% | Specifies the Parts ID number in the NC database |
| `_MATCH` | 13% | Specifies a Local vs Global Primary Operation |
| `BANDTR` | 2% | Specifies the Banding Applied would need to Trim the Part. |
| `QTY` | 1% | Specifies the Quantity of an Object, Part, or Operation |
| `MITT` | <1% | Specifies the Miter Top of Part |
| `MITB` | <1% | Specifies the Miter Bottom of Part |
| `_MS1` | 2% | [not in the help] |
### 7.3 DOR, DWR and DBOX (the nine placement values are on 100%) [measured] [help]
| Parameter | DOR share | DWR share | DBOX share | Help says |
|---|---|---|---|---|
| `PID` | 100% | 100% | 100% | Returns the Part Identification Number |
| `_LABEL` | 100% | 100% | - | Specifies the Door/Drawer Fronts position within the Assembly. |
| `_NOCNC` | 40% | 43% | - | Specifies whether the Library Part will be Output to CNC or not |
| `_MATCH` | 31% | 31% | 33% | Specifies a Local vs Global Primary Operation |
| `COMMENT` | 11% | - | - | Specifies the Comment for the Object |
| `BUYOUT` | 6% | - | - | Specifies whether the Door is a buyout Door. |
| `BAND` | 3% | - | - | Specifies the type of banding on a parts edge |
| `BANDTR` | 4% | - | - | Specifies the Banding Applied would need to Trim the Part. |
| `HNG` | - | - | 100% | Specifies the hinging on a door/drawer Remarks: Any DWR_OPEN that has a HNG... |
### 7.4 S_DSLAB (the nine placement values are on 99% to 100%) [measured] [help]
| Parameter | S_DSLAB share | Help says |
|---|---|---|
| `_SMTHSRF` | 88% | Activates surface smoothing on an object |
| `PID` | 88% | Returns the Part Identification Number |
| `ID` | 88% | Returns the ID number of the sections created within an assembly, including... |
| `TYPE` | 88% | Specifies the Assembly Type and the general Part Type: Note: Valid at... |
| `BAND` | 53% | Specifies the type of banding on a parts edge |
| `BANDTR` | 51% | Specifies the Banding Applied would need to Trim the Part. |
| `NCID` | 51% | Specifies the Parts ID number in the NC database |
| `_NOCNC` | 38% | Specifies whether the Library Part will be Output to CNC or not |
| `COMMENT` | 35% | Specifies the Comment for the Object |
| `_MATCH` | 31% | Specifies a Local vs Global Primary Operation |
| `UCSMOD` | 11% | Specifies the User added Part Can be modified via UCS |
| `_MS11` | <1% | [not in the help] |
### 7.5 HNG, PULL and ROUTE (the nine placement values are on 100%) [measured] [help]
| Parameter | HNG share | PULL share | ROUTE share | Help says |
|---|---|---|---|---|
| `PID` | 100% | 100% | - | Returns the Part Identification Number |
| `!CUPDIA` | 100% | - | - | [not in the help] |
| `_COLOR` | 70% | 78% | - | Specifies the RGB Color value of the Object. |
| `_MS14` | 5% | - | - | [not in the help] |
| `UCSMOD` | 3% | - | - | Specifies the User added Part Can be modified via UCS |
| `_MIRROR` | <1% | - | - | Specifies the Hardware is the mirrored version (right) of a left defined... |
| `_SMTHSRF` | - | 100% | - | Activates surface smoothing on an object |
| `_FACEWP` | - | - | 100% | Specifies the Face Work Plane to place the Object (Typically an Operation or... |
| `TOOLID` | - | - | 90% | Specifies the Tool Selected for Operation |
| `_RCUT` | - | - | 85% | Specifies the type of path to use on a Route Operation |
| `_POCKET` | - | - | 10% | Specifies whether or not the Route Operation is pocket cut |
| `qty` | - | - | 15% | Specifies the Quantity of an Object, Part, or Operation |

Origin counts per parameter (system, catalog, attribute, user, ucs, other) are in `python tools/ucs.py tree <code> --all`. Parameters with a digit pattern such as `_MS<n>011`, `_DP<n>011` and `_MS<n>`, on `Cab`, are material-schedule and door-type slots, none in the help; the meaning of the digits is [open] (the decoding notes tie `_MS<n>` to a material schedule per slot, nearest level wins [analysis]).

---

## 8. Look it up

```
python tools/ucs.py part "left end"        part by code or words (falls back to tree nodes)
python tools/ucs.py tree LU --all          kind, parents, children, every parameter with origin
python tools/ucs.py path Cab LU            usual route from the cabinet, with shares
python tools/ucs.py param TOEH             system parameter text
python tools/ucs.py lint my_script.ucs     must show 0 error(s)
```

Raw data: `data/part_names.json` (155 codes, 25 groups), `data/tree.json`, `data/ucs_m.json` (`for_each_classes`), `data/system_parameters.json`. Counts in this guide come from the 34 sample jobs and are a guide to what is common, not a promise about your jobs.

---

## 9. Not known

- What `S_` stands for, and whether `_` marks generated objects. [open]
- Which `For Each` class word matches each code: `DOR` (`Part` or `Door`), `DWR` (`Part` or `DrwFront`), `PULLD`, `FO`, the counter root, connection faces (`Connection`, `IJoint`) and operations such as `HOLEMASTER`. Only the shop headers listed in guide 04 are known to work. [open]
- Orientation and dimensions of toe boards, face-frame stiles and rails, door frame parts, drawer-box sides and roll-out parts. This is the likeliest cause of a wrong-axis resize. [open]
- Whether `LF` / `RF` is the end for `LEnd = ASM_END_FINISHED`, and whether `SH`, `AS`, `FS` differ beyond their names. [open]
- What `FO` stands for, and how `MR` / `MS` split a face into openings. [open]
- `IJOINT`, `IJNT8`, `IJNT9`, `_IJCONN`, `_SETCONN`: the meaning of each. [open]
- Why `BO` / `DE` and `LU` / `S_LSE` both exist with the same size rule, and how the help group "Case > Interior" relates to the real parent `Case`. [open]
- Whether `For Each WALL Part` reaches the room-level `Wall`. [open]
- Door-type digits in `_MS<n>011`. [open]
- How a scripted resize interacts with the next build of connections (`QTY`, `UCSMOD` rules in guide 04). [open]
