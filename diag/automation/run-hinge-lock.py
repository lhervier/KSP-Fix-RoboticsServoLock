"""Plays the protocol of "With an action group": action group 2 sends the hinge of Hinge-Lock to 90 degrees, then
action group 1 locks it, again and again, the part action window of the hinge staying closed.

It drives KSP through KSP-Util-MCPServer, a mod that answers HTTP requests on 127.0.0.1, and needs nothing but
Python 3: no AI, no package to install. Start KSP with KSP-Util-MCPServer installed, copy Hinge-Lock.craft into
the Ships/VAB folder of a sandbox game with Advanced Tweakables on, wait for the main menu, then run:

    python run-hinge-lock.py --folder <your sandbox game> --out out

It launches Hinge-Lock on the launch pad, waits, presses 2 and waits again. Then, for each attempt, it presses 1
once a second until the hinge locks, ten presses at most, and counts them: a press is refused when the game puts a
message on the screen, the one saying that the servo is moving. Once locked, it presses 1 again to unlock the
hinge, and waits three seconds before the next attempt: the game judges the motion of the hinge on its last 20
physics steps.

Where the hinge stops depends on the launch: past 90 degrees by half a degree, it locks every time, with this mod
or without. The script reverts to launch and plays it again, ten launches by default. After the last attempt of the
last launch the hinge stays locked, and the script opens its part action window.

It takes a screenshot at the end, prints a line per attempt and a list of checks, each PASS or FAIL, and exits with
0 when all pass, 1 otherwise. The check marked (fix) is what the mod promises: it fails without it, as soon as one
launch shows the problem. KSP is left running at the end.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request

URL = None
HINGE = "hinge.01"


def call(tool, **args):
    """Calls one tool of KSP-Util-MCPServer and returns its answer, decoded from JSON when it is JSON."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": tool, "arguments": args}}).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=900) as response:
        result = json.loads(response.read())["result"]
    text = result["content"][0].get("text", "") if result["content"] else ""
    if result.get("isError"):
        raise RuntimeError(tool + ": " + text)
    try:
        return json.loads(text)
    except ValueError:
        return text


def log(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def press(group):
    """Presses the number key of an action group; returns the messages the game put on the screen meanwhile."""
    deadline = time.time() + 30
    while True:
        try:
            answer = call("action_group", group=group)
            break
        except RuntimeError as e:
            # Right after a launch, the game locks the action groups for a moment.
            if time.time() > deadline:
                raise
            log("press refused, again in a second:", e)
            time.sleep(1)
    return list(answer.get("messages") or [])


def play_launch(number, options):
    """Presses 2, then locks the hinge with 1 for each attempt; returns the presses each attempt took (None: never)."""
    time.sleep(5)
    press(2)
    time.sleep(5)
    attempts = []
    for attempt in range(1, options.attempts + 1):
        presses = None
        refusal = ""
        for count in range(1, options.presses + 1):
            messages = press(1)
            if not messages:
                presses = count
                break
            refusal = messages[-1]
            time.sleep(1)
        log("launch %d, attempt %d: %s" % (number, attempt, "locked at press %d" % presses if presses
                                            else "still refused after %d presses" % options.presses)
            + (" (refused: %s)" % refusal if refusal else ""))
        attempts.append(presses)
        if presses and attempt < options.attempts:
            time.sleep(1)
            press(1)
            time.sleep(3)
    return attempts


def main():
    global URL
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True, help="the sandbox game under saves/ the craft was copied into")
    parser.add_argument("--craft", default="VAB/Hinge-Lock.craft", help="the craft, relative to Ships/")
    parser.add_argument("--launches", type=int, default=10, help="how many launches at most")
    parser.add_argument("--attempts", type=int, default=5, help="how many times to lock the hinge per launch")
    parser.add_argument("--presses", type=int, default=10, help="how many presses on 1 at most per attempt")
    parser.add_argument("--out", default="out", help="where the screenshot goes")
    parser.add_argument("--port", type=int, default=8770, help="the port of KSP-Util-MCPServer")
    options = parser.parse_args()
    URL = "http://127.0.0.1:%d/mcp/" % options.port
    os.makedirs(options.out, exist_ok=True)

    # Without the focus, the game ignores the keys and stops updating its windows: keep its lock off, so that the
    # script plays as in a window with the focus while another window has it.
    call("set_focus_lock", ignore=True)
    scene = call("get_state")["scene"]
    if scene == "MAINMENU":
        call("open_game", folder=options.folder)
    elif scene == "FLIGHT":
        call("go_to_scene", scene="SPACECENTER")

    launches = []
    for number in range(1, options.launches + 1):
        if number == 1:
            call("launch_vessel", craft=options.craft, site="LaunchPad")
        else:
            call("revert_to_launch")
        launches.append(play_launch(number, options))

    hinge = next(p for p in call("list_parts") if p["name"] == HINGE)["id"]
    call("part_menu", action="open", part=hinge)
    time.sleep(1)
    locked = angle = None
    for menu in call("read_part_menus"):
        if menu["part"] != hinge:
            continue
        for item in menu["items"]:
            if item.get("name") == "servoIsLocked":
                locked = item["value"]
            elif item.get("name") == "currentAngle":
                # The line the window shows, such as "Current Angle: 90.0", in the language of the game.
                numbers = re.findall(r"-?\d+(?:[.,]\d+)?", item.get("text") or "")
                angle = float(numbers[-1].replace(",", ".")) if numbers else None
    call("screenshot", path=os.path.join(os.path.abspath(options.out), "hinge-lock.png"), return_image=False)
    log("part action window of the hinge: Locked %s, Current angle %s" % (locked, angle))

    every = [p for attempts in launches for p in attempts]
    checks = [
        (angle is not None and 89 <= angle <= 91,
         "the hinge stands at 90, its window opened at the end (Current angle %s)" % angle),
        (all(p == 1 for p in every),
         "(fix) every attempt locks the hinge at the first press (%s)"
         % "; ".join("launch %d: %s" % (n + 1, ", ".join(str(p) if p else ">%d" % options.presses for p in a))
                     for n, a in enumerate(launches))),
    ]
    for ok, text in checks:
        print("PASS" if ok else "FAIL", text)
    passed = sum(1 for ok, _ in checks if ok)
    print("%d of %d checks passed" % (passed, len(checks)))
    sys.exit(0 if passed == len(checks) else 1)


main()
