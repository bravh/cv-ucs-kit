"""One version for the whole kit, and the beta notice where an agent and a user will meet it."""
import contextlib
import io
import json
import re
import sys
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "tools"))

import cvucs  # noqa: E402
from cvucs import cli as ucs_cli  # noqa: E402
from cvlive import cli as live_cli  # noqa: E402


def _parser(build):
    made = build()          # the lookup tool returns (parser, subparsers)
    return made[0] if isinstance(made, tuple) else made


def _version_output(build_parser):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            _parser(build_parser).parse_args(["--version"])
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


class VersionTests(unittest.TestCase):
    def test_version_is_the_same_everywhere(self):
        version = cvucs.__version__
        self.assertRegex(version, r"^\d+\.\d+\.\d+(-[a-z]+\.\d+)?$")
        plugin = json.loads((KIT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin["version"], version)
        self.assertEqual(live_cli.kit_version(), version)
        readme = (KIT / "README.md").read_text(encoding="utf-8")
        named = set(re.findall(r"version (\d+\.\d+\.\d+(?:-[a-z]+\.\d+)?)", readme))
        self.assertEqual(named, {version}, "README.md names another version")

    def test_both_tools_print_the_version(self):
        for build in (ucs_cli.build_parser, live_cli.build_parser):
            code, text = _version_output(build)
            self.assertEqual(code, 0)
            self.assertIn(cvucs.__version__, text)

    def test_a_beta_says_so_where_agents_and_users_read(self):
        if cvucs.STAGE != "beta":
            self.skipTest("not a beta any more: remove the notices, then this test")
        self.assertIn("beta", cvucs.__version__)
        for name in ("SKILL.md", "AGENTS.md", "GEMINI.md", "README.md",
                     ".github/copilot-instructions.md", ".cursor/rules/cv-ucs.mdc",
                     "reference/11-live-system.md"):
            text = (KIT / name).read_text(encoding="utf-8").lower()
            self.assertIn("beta", text, name + " does not say that the kit is a beta")
        # the agent is told to pass it on to the user
        skill = (KIT / "SKILL.md").read_text(encoding="utf-8")
        self.assertRegex(skill, r"(?s)beta.{0,80}Tell the user")
        for build in (ucs_cli.build_parser, live_cli.build_parser):
            self.assertIn("beta", _parser(build).format_help().lower())
        self.assertIn("beta", live_cli.BETA_NOTE)


class IntroductionTests(unittest.TestCase):
    """The agent explains by itself how working with it goes; nobody else has to."""

    def test_lookup_tool_prints_the_introduction(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ucs_cli.main(["intro"])
        self.assertEqual(code, 0)
        text = out.getvalue()
        for words in ("ONCE", "without being asked", "in the user's own language", "do not need to program",
                      "open any script and close it", "move a cabinet", "text you did not copy", "beta"):
            self.assertIn(words, text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ucs_cli.main(["intro", "--json"])
        self.assertEqual(sorted(json.loads(out.getvalue())), ["always", "how", "live", "live_when", "ok"])

    def test_the_introduction_is_plain_and_short(self):
        from cvucs import intro
        points = list(intro.ALWAYS) + list(intro.LIVE)
        self.assertLessEqual(len(points), 10)
        for p in points:
            self.assertLessEqual(len(p), 330, p)
            self.assertTrue(p.isascii(), p)
            for word in ("python", ".py", "--", "UCS:", "SQL", "row", "ledger"):
                self.assertNotIn(word, p, "a user does not know %r" % word)

    def test_every_entry_file_tells_the_agent_to_introduce_itself(self):
        for name in ("SKILL.md", "AGENTS.md", "GEMINI.md", ".github/copilot-instructions.md",
                     ".cursor/rules/cv-ucs.mdc", "reference/11-live-system.md"):
            text = " ".join((KIT / name).read_text(encoding="utf-8").split())
            self.assertIn("ucs.py intro", text.replace('"', "").replace("KIT/", ""), name)
            self.assertRegex(text, r"user's (own )?language", name)
            self.assertRegex(text, r"[Uu]nasked|without being asked", name)


if __name__ == "__main__":
    unittest.main()
