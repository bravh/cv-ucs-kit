"""What an agent tells the user before the first piece of work.

The user is usually a cabinetmaker who was told only "describe what you want". Nobody should
have to explain to them how working with the agent goes: the agent says it itself, once, in the
user's language. The points are written as the agent would say them ("I" is the agent).

`python tools/ucs.py intro` prints them; `python tools/live.py connect` prints them the first
time it connects on a machine, and `python tools/live.py intro` at any time.
"""

HOW = ("Introduce yourself to the user ONCE, before the work, without being asked. Say these "
       "points in the user's own language and in your own plain words: six to eight short "
       "sentences, no commands, no file names, no programming words. Merge points and leave "
       "out what does not apply. Then ask what they want to make.")

ALWAYS = (
    "You do not need to program. Tell me in your own words what you want Cabinet Vision to do, "
    "for example \"a door with rounded corners, and I want to choose the radius\". I ask when "
    "something is unclear.",
    "I write the script, check it, and give you the exact clicks to put it into Cabinet Vision "
    "and what to test.",
    "I cannot see your screen and I cannot run Cabinet Vision. You place a cabinet, look at it "
    "and tell me what happened. If it is wrong, we fix it together.",
    "This kit is a beta. Try a new script on a test job first. If Cabinet Vision does something "
    "different from what I said, the program is right: tell me.",
)

LIVE_WHEN = ("Add these only when you work on the user's own computer with the live tool "
             "(tools/live.py), and the user agreed to it:")

LIVE = (
    "With your permission I read the scripts already installed in your Cabinet Vision and its "
    "catalogs, so a new script fits your system and does not clash with one you already have. "
    "What I read stays on your computer and in this conversation.",
    "After you said yes I put a new script into Cabinet Vision myself, at the end of your "
    "list, so you have nothing to type. If it is not right I switch it off again.",
    "I never change or delete one of your scripts. To change one I make a copy, switch your "
    "original off and work only on the copy. I can switch it back at any time.",
    "After I change something I will ask you to open the User Created Standards screen, open "
    "any script and close it again. Cabinet Vision keeps the scripts in memory; this makes it "
    "load the change.",
    "Sometimes I will ask you to move a cabinet a little. For a short time I put in a small "
    "script of my own that only reads: when the cabinet is rebuilt it writes down what the "
    "cabinet really holds (its parts and their values), so I can see what happens inside the "
    "program. I switch it off as soon as I have that report.",
    "If I cannot read the report myself I will ask you to paste into the chat. You will then "
    "see text you did not copy: my small script put it on the clipboard for me. What you had "
    "copied before is gone, so keep nothing important on the clipboard at that moment.",
)


def points(live=True):
    """The introduction as data: how to give it, and the points to make."""
    res = {"ok": True, "how": HOW, "always": list(ALWAYS)}
    if live:
        res["live_when"] = LIVE_WHEN
        res["live"] = list(LIVE)
    return res


def text(live=True, work_folder=None):
    """The introduction as plain text for the agent to adapt."""
    lines = [HOW, ""]
    lines += ["- " + p for p in ALWAYS]
    if live:
        lines += ["", LIVE_WHEN]
        lines += ["- " + p for p in LIVE]
        if work_folder:
            lines += ["", "The tool's folder on this computer: %s" % work_folder]
    return "\n".join(lines)
