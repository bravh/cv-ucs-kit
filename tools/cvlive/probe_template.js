// cv-ucs-kit probe. It only reads the job and writes a report file. It changes nothing in the job.
// It does work only while the switch file named below exists and has not expired.
// When you are done, switch it off (the live tool does this) or delete this script.
// It also stops by itself at the time written into it below, whatever happens to that file.
var __cvkExp = @@EXPIRY@@;
if (__cvkExp > 0 && Date.now() > __cvkExp) {
    return;
}
var __cvkT = function (s) { };
var __cvkStage = "start";
@@TRACE@@
var __cvkSwitch = null;
try {
    var __cvkSwPath = @@SWITCH@@;
    __cvkT("switch path " + __cvkSwPath);
    var __cvkFile = ExtendedHostFunctions.type("System.IO.File");
    var __cvkHas = __cvkFile.Exists(__cvkSwPath) ? true : false;
    __cvkT("switch exists " + __cvkHas);
    if (__cvkHas) {
        var __cvkRaw = String(__cvkFile.ReadAllText(__cvkSwPath));
        var __cvkNum = /\d+/.exec(__cvkRaw);
        __cvkT("switch holds " + __cvkRaw.replace(/\s+/g, " ") + " now " + Date.now());
        if (__cvkNum !== null && Date.now() < parseInt(__cvkNum[0], 10)) {
            __cvkSwitch = __cvkRaw.replace(/^\s+|\s+$/g, "");
        }
    }
} catch (__cvkE) {
    __cvkT("switch error " + __cvkE);
    __cvkSwitch = null;
}
if (__cvkSwitch === null) {
    __cvkT("not armed, nothing done");
    return;
}
try { __cvkRun(__cvkSwitch); } catch (__cvkE2) { __cvkT("run error at " + __cvkStage + ": " + __cvkE2); }
return;

function __cvkRun(key) {
    var T0 = Date.now();
    var BUDGET = 2500;
    var DEEP = @@DEEP@@;
    var OUT = @@DUMP@@;
    var NAMES = [];
    // Short lines on purpose: the program's script editor breaks any line longer than 2047 characters.
    var rawNames = [
@@NAMES@@
        ""
    ].join("|").split("|");
    for (var ni = 0; ni < rawNames.length; ni++) {
        if (rawNames[ni] !== "") { NAMES.push(rawNames[ni]); }
    }
    var NCORE = 16;
    var SEP = "~|~";
    var CORE_FMT = "{OBJID}~|~{OBJECT}~|~{NAME}~|~{CLASS}~|~{TYPE}~|~{DESC}~|~{X}~|~{Y}~|~{Z}~|~{DX}~|~{DY}~|~{DZ}~|~{AX}~|~{AY}~|~{AZ}~|~{QTY}";

    function S(f, d) { try { return f(); } catch (e) { return d; } }
    function over() { return (Date.now() - T0) > BUDGET; }
    function trim(s) { return String(s).replace(/^\s+|\s+$/g, ""); }

    // Field escaping: backslash, the field separator and everything outside printable ASCII.
    function esc(v) {
        var s = (v === null || v === undefined) ? "" : String(v);
        return s.replace(/\\/g, "\\\\").replace(/\|/g, "\\p").replace(/[^\x20-\x7e]/g, function (c) {
            return "\\u" + ("0000" + c.charCodeAt(0).toString(16)).slice(-4);
        });
    }
    function joinEsc(arr) {
        var o = [];
        for (var i = 0; i < arr.length; i++) { o.push(esc(arr[i])); }
        return o.join("|");
    }
    function toArr(c) {
        var out = [];
        if (c === null || c === undefined || typeof c === "string") { return out; }
        var n = null;
        try { n = c.Count; } catch (e) { n = null; }
        if (typeof n === "number") {
            for (var i = 0; i < n; i++) {
                var it = null;
                try { it = c.Item(i); } catch (e1) { try { it = c[i]; } catch (e2) { it = null; } }
                if (it !== null && it !== undefined) { out.push(it); }
            }
        }
        return out;
    }
    // One FormatText call for the core values of one object.
    function coreOf(o) {
        var r = S(function () { return String(o.FormatText(CORE_FMT)); }, "");
        var a = r.split(SEP);
        while (a.length < NCORE) { a.push(""); }
        if (a.length > NCORE) { a = a.slice(0, NCORE); }
        return a;
    }
    function childrenOf(o) {
        return toArr(S(function () { return o.GetChildren(); }, null));
    }
    // Names this object answers to (HasParameter also finds names that live higher up).
    function scan(o, known) {
        var found = [];
        for (var i = 0; i < NAMES.length; i++) {
            var n = NAMES[i];
            if (known && known[n]) { found.push(n); continue; }
            var has = false;
            try { has = o.HasParameter(n) ? true : false; } catch (e) { has = false; }
            if (has) { found.push(n); }
            if ((i & 63) === 63 && over()) { return { names: found, cut: true }; }
        }
        return { names: found, cut: false };
    }
    // Values through FormatText in chunks of 30 names; one by one when a chunk does not split cleanly.
    function values(o, names) {
        var out = {};
        for (var i = 0; i < names.length; i += 30) {
            var part = names.slice(i, i + 30);
            var f = "";
            for (var j = 0; j < part.length; j++) { f += (j ? SEP : "") + "{" + part[j] + "}"; }
            var res = S(function () { return String(o.FormatText(f)); }, null);
            var arr = (res === null) ? null : res.split(SEP);
            if (arr === null || arr.length !== part.length) {
                arr = [];
                for (var j2 = 0; j2 < part.length; j2++) {
                    arr.push(S((function (nm) { return function () { return String(o.FormatText("{" + nm + "}")); }; })(part[j2]), ""));
                }
            }
            for (var q = 0; q < part.length; q++) { out[part[q]] = arr[q]; }
        }
        return out;
    }
    // "1" = the parameter is stored on this object, "0" = it is inherited, "?" = could not tell.
    function localFlag(o, n) {
        try {
            var v = o.GetParameterValue(n, true);
            return (v !== null && v !== undefined) ? "1" : "0";
        } catch (e) { return "?"; }
    }

    // ---- memory that survives from one run to the next (reset by a new arming)
    var g = (typeof globalThis !== "undefined") ? globalThis : (function () { return this; })();
    var mem = g.__cvkProbeMem;
    if (!mem || mem.key !== key) {
        mem = { key: key, runs: 0, order: [], cabs: {}, chain: null, chainDone: false, chainTries: 0, chainCut: false,
                overview: null, ovDone: false, ovTries: 0, ovCut: false };
        g.__cvkProbeMem = mem;
    }
    mem.runs++;

    // ---- the cabinet of this run
    __cvkStage = "cabinet";
    var cab = _this;
    var cabCore = coreOf(cab);
    var objid = trim(cabCore[0]);
    if (objid === "") { objid = trim(S(function () { return String(cab.Evaluate("OBJID")); }, "")); }
    if (objid === "") { objid = "run" + mem.runs; }
    var cabno = trim(S(function () { return String(cab.FormatText("{CABNO}")); }, ""));
    var cuts = [];

    // tree below the cabinet, depth first
    var objs = [];
    var treeCut = false;
    function walk(o, depth, parent, a) {
        objs.push({ o: o, depth: depth, parent: parent, a: a });
        var me = objs.length - 1;
        if (depth >= 30) { return; }
        var k = childrenOf(o);
        for (var i = 0; i < k.length; i++) {
            if (objs.length >= 4000 || over()) { treeCut = true; return; }
            walk(k[i], depth + 1, me, coreOf(k[i]));
        }
    }
    walk(cab, 0, -1, cabCore);
    if (treeCut) { cuts.push("tree cut after " + objs.length + " objects"); }

    var lines = [];
    for (var t = 0; t < objs.length; t++) {
        lines.push("T|" + esc(objid) + "|" + objs[t].depth + "|" + joinEsc(objs[t].a));
    }

    // parameters of the cabinet
    __cvkStage = "parameters";
    var cabScan = scan(cab, null);
    if (cabScan.cut) { cuts.push("parameter scan cut"); }
    var cabVals = values(cab, cabScan.names);
    for (var p = 0; p < cabScan.names.length; p++) {
        var pn = cabScan.names[p];
        lines.push("P|" + esc(objid) + "|" + esc(pn) + "|" + localFlag(cab, pn) + "|" + esc(cabVals[pn]));
    }

    // deep: what is special about each object below the cabinet (value differs from its parent's)
    if (DEEP && objs.length > 1) {
        objs[0].names = cabScan.names;
        objs[0].vals = cabVals;
        var done = 1;
        for (var d = 1; d < objs.length; d++) {
            if (over()) { break; }
            var par = objs[objs[d].parent];
            if (!par.names) { break; }
            var known = {};
            for (var kk = 0; kk < par.names.length; kk++) { known[par.names[kk]] = true; }
            var sc = scan(objs[d].o, known);
            var vals = values(objs[d].o, sc.names);
            objs[d].names = sc.names;
            objs[d].vals = vals;
            for (var q = 0; q < sc.names.length; q++) {
                var qn = sc.names[q];
                if (vals[qn] !== par.vals[qn]) {
                    lines.push("Q|" + esc(objid) + "|" + d + "|" + esc(qn) + "|" + esc(vals[qn]));
                }
            }
            done = d + 1;
            if (sc.cut) { break; }
        }
        if (done < objs.length) { cuts.push("deep detail cut after " + done + " of " + objs.length + " objects"); }
    }

    var head = "K|" + esc(objid) + "|" + esc(cabno) + "|" + (Date.now() - T0) + "|" + mem.runs + "|" + esc(cuts.join("; "));
    if (!mem.cabs[objid]) { mem.order.push(objid); }
    mem.cabs[objid] = head + "\r\n" + lines.join("\r\n");

    // ---- once per arming: the chain above the cabinet
    __cvkStage = "chain";
    if (!mem.chainDone && !over()) {
        mem.chainTries++;
        var chainObjs = [];
        var cur = S(function () { return cab.GetParent(); }, null);
        while (cur !== null && cur !== undefined && typeof cur !== "string" && chainObjs.length < 20) {
            chainObjs.push(cur);
            cur = S((function (x) { return function () { return x.GetParent(); }; })(cur), null);
        }
        var cl = [];
        var ccut = false;
        for (var c = 0; c < chainObjs.length; c++) {
            if (over()) { ccut = true; break; }
            var co = chainObjs[c];
            cl.push("H|" + (c + 1) + "|" + joinEsc(coreOf(co)));
            var cs = scan(co, null);
            if (cs.cut) { ccut = true; }
            var cv = values(co, cs.names);
            for (var cn = 0; cn < cs.names.length; cn++) {
                var nm = cs.names[cn];
                cl.push("HP|" + (c + 1) + "|" + esc(nm) + "|" + localFlag(co, nm) + "|" + esc(cv[nm]));
            }
        }
        mem.chain = cl;
        mem.chainCut = ccut;
        mem.chainDone = !ccut || mem.chainTries >= 3;
        mem.root = chainObjs.length ? chainObjs[chainObjs.length - 1] : cab;
    }

    // ---- once per arming: overview of the whole job (not entering cabinets)
    __cvkStage = "overview";
    if (!mem.ovDone && !over()) {
        mem.ovTries++;
        var ol = [];
        var ocut = false;
        var walkOv = function (o, depth) {
            if (ol.length >= 3000 || over()) { ocut = true; return; }
            var a = coreOf(o);
            ol.push("O|" + depth + "|" + joinEsc(a));
            if (parseInt(a[1], 10) === 10 || depth >= 12) { return; }
            var k = childrenOf(o);
            for (var i = 0; i < k.length; i++) {
                walkOv(k[i], depth + 1);
                if (ocut) { return; }
            }
        };
        walkOv(mem.root ? mem.root : cab, 0);
        mem.overview = ol;
        mem.ovCut = ocut;
        mem.ovDone = !ocut || mem.ovTries >= 3;
    }

    // ---- the whole report, written after every run
    __cvkStage = "report";
    var notes = [];
    if (mem.chainCut) { notes.push("chain section cut by the time budget"); }
    if (mem.ovCut) { notes.push("overview cut by the time budget or size limit"); }
    var stamp = S(function () { return new Date().toISOString(); }, "");
    var rep = ["#cvk-dump 1|written=" + esc(stamp) + "|armed=" + esc(key) + "|runs=" + mem.runs +
               "|cabinets=" + mem.order.length + "|cut=" + esc(notes.join("; "))];
    if (mem.chain) { rep.push(mem.chain.join("\r\n")); }
    if (mem.overview) { rep.push(mem.overview.join("\r\n")); }
    for (var z = 0; z < mem.order.length; z++) { rep.push(mem.cabs[mem.order[z]]); }
    var txt = rep.join("\r\n") + "\r\n";
    var F = ExtendedHostFunctions.type("System.IO.File");
    try {
        F.WriteAllText(OUT, txt);
        __cvkT("report written, " + txt.length + " characters, " + (Date.now() - T0) + " ms");
    } catch (w1) {
        __cvkT("write error " + w1);
        try {
            try { F.Delete(OUT); } catch (w2) { }
            F.AppendAllText(OUT, txt);
            __cvkT("report written by append");
        } catch (w3) { __cvkT("append error " + w3); }
    }
    @@CLIP@@
}
