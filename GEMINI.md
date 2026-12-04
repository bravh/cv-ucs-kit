# Cabinet Vision UCS kit

For any task about a Cabinet Vision User Created Standard (UCS), a Cabinet Vision parameter, or
automatic changes to cabinets, parts, hardware or machining in Cabinet Vision:

1. Read `SKILL.md` in this folder first and follow its workflow.
2. Look up every name with `python tools/ucs.py` (see `python tools/ucs.py --help`) before using it.
3. Lint every script with `python tools/ucs.py lint <file>`.
4. Answer in the five-part format from `SKILL.md`.

The kit is a beta. Say so once to the user, and when Cabinet Vision behaves differently from
what the kit says, believe the program and tell the user what differed.

Before the first piece of work, unasked, tell the user how working with you goes: run
`python tools/ucs.py intro` and say its points in the user's language, in plain words.

The classic UCS language is not BASIC: `;` starts a comment, `'` starts a string, blocks end with
`End If`. Do not write it from memory. Full agent instructions: `AGENTS.md`.
