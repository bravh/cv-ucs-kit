// Runs a generated probe against a mock Cabinet Vision object tree.
// usage: node live_probe_harness.js <probe.js> [mode]
//   mode "normal" (default) or "nowrite" (File.WriteAllText throws, to test the fallback).
// Prints one JSON line: {"clip": [texts handed to the clipboard mock], "errors": [...]}.
var fs = require("fs");
var os = require("os");
var path = require("path");

var code = fs.readFileSync(process.argv[2], "utf8");
var mode = process.argv[3] || "normal";

function Obj(params, parent) {
    this.p = params;
    this.parent = parent || null;
    this.kids = [];
    if (parent) { parent.kids.push(this); }
}
Obj.prototype.lookup = function (n) {
    var o = this;
    while (o) {
        if (Object.prototype.hasOwnProperty.call(o.p, n)) { return o.p[n]; }
        o = o.parent;
    }
    return undefined;
};
Obj.prototype.GetParent = function () { return this.parent; };
Obj.prototype.GetChildren = function () {
    var k = this.kids;
    return { Count: k.length, Item: function (i) { return k[i]; } };
};
Obj.prototype.HasParameter = function (n) { return this.lookup(n) !== undefined; };
Obj.prototype.GetParameterValue = function (n, local) {
    var v = local ? (Object.prototype.hasOwnProperty.call(this.p, n) ? this.p[n] : undefined) : this.lookup(n);
    return v === undefined ? null : v;
};
Obj.prototype.Evaluate = function (n) { return this.GetParameterValue(n, false); };
Obj.prototype.FormatText = function (f) {
    var self = this;
    return String(f).replace(/\{([^}]*)\}/g, function (m, n) {
        var v = self.lookup(n);
        return v === undefined || v === null ? "" : String(v);
    });
};

var job = new Obj({ OBJID: 1, OBJECT: 1, NAME: "JOB", JOB_P: "j1" });
var room = new Obj({ OBJID: 2, OBJECT: 2, NAME: "ROOM", ROOM_P: "r1" }, job);
var wall = new Obj({ OBJID: 3, OBJECT: 4, NAME: "WALL", WALL_P: "w1", DX: 3000 }, room);
var face = new Obj({ OBJID: 4, OBJECT: 5, NAME: "Front Face" }, wall);

function makeCab(id, no, note) {
    var c = new Obj({ OBJID: id, OBJECT: 10, NAME: "B" + no, CLASS: "BASE", TYPE: "Basic", DESC: "Base cabinet " + no,
                      CABNO: no, X: 100 * no, Y: 0, Z: 0, DX: 600, DY: 560, DZ: 720, MY_PARAM: "p" + no,
                      NOTE_TXT: note || "" }, face);
    var cs = new Obj({ OBJID: id + 100, OBJECT: 20, NAME: "Case", DX: 600, DZ: 720 }, c);
    new Obj({ OBJID: id + 200, OBJECT: 21, NAME: "Left Side", DX: 18, DZ: 720 }, cs);
    new Obj({ OBJID: id + 300, OBJECT: 21, NAME: "Right Side", DX: 18, DZ: 720, EDGE: "special" }, cs);
    new Obj({ OBJID: id + 400, OBJECT: 20, NAME: "Face", DX: 600, DZ: 720 }, c);
    return c;
}
var cabs = [makeCab(1001, 1, "a|b שלום \\ end"), makeCab(1002, 2, "")];

var clip = [];
var errors = [];
var cvSystem = { CopyToClipboard: function (t) { clip.push(String(t)); return true; } };
var FileMock = {
    Exists: function (p) { return fs.existsSync(p); },
    ReadAllText: function (p) { return fs.readFileSync(p, "utf8"); },
    WriteAllText: function (p, t) {
        if (mode === "nowrite") { throw new Error("mock: WriteAllText refused"); }
        fs.writeFileSync(p, t, "utf8");
    },
    AppendAllText: function (p, t) { fs.appendFileSync(p, t, "utf8"); },
    Delete: function (p) { if (fs.existsSync(p)) { fs.unlinkSync(p); } }
};
var PathMock = { GetTempPath: function () { return os.tmpdir() + path.sep; } };
var host = {
    type: function (n) {
        if (n === "System.IO.File") { return FileMock; }
        if (n === "System.IO.Path") { return PathMock; }
        throw new Error("mock: unknown type " + n);
    }
};

for (var i = 0; i < cabs.length; i++) {
    try {
        var fn = new Function("_this", "_cab", "_cvSystem", "ExtendedHostFunctions", code);
        fn(cabs[i], cabs[i], cvSystem, host);
    } catch (e) {
        errors.push(String(e));
    }
}
console.log(JSON.stringify({ clip: clip, errors: errors }));
