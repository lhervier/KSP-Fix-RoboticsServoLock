"""Plays the protocol of "In the part action window": the hinge of Hinge-Rover raises its tank upright, then the
Locked switch of its part action window is clicked until it turns to Yes, at most ten times.

It drives KSP through KSP-Util-MCPServer, a mod that answers HTTP requests on 127.0.0.1, and needs nothing but
Python 3: no AI, no package to install. Start KSP with KSP-Util-MCPServer installed, copy Hinge-Rover.craft into
the Ships/SPH folder of a sandbox game with Advanced Tweakables on, wait for the main menu, then run:

    python run-hinge-rover.py --folder <your sandbox game> --out out

It launches Hinge-Rover on the runway, puts the brakes on, opens the part action window of the hinge, sets Target
angle to 90 and waits for the tank to stand still. It reads the Current angle and Electric charge lines, then
clicks Locked once a second until it turns to Yes, ten clicks at most, and counts the clicks.

The load does not push the hinge past 90 degrees on every launch: the script reverts to launch and plays it again,
ten launches by default. Without this mod, a hinge that stops at 90.0 draws no electric charge once there, and locks
at the first click: that launch does not show the problem. One that reads 89.9 or draws electric charge does (the
largest of six readings over two seconds: the line reads 0 now and then even when it does).

It takes a screenshot before the first click of the first launch that shows the problem (of the last launch when
none does), prints a line per launch and a list of checks, each PASS or FAIL, and exits with 0 when all pass, 1
otherwise. The check marked (fix) is what the mod promises: it fails without it, as soon as one launch shows the
problem. KSP is left running at the end.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request

URL = None
HINGE = "hinge.01.s"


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


def hinge_window(part):
    """The Locked switch, the Current angle and the electric charge drawn (units per second), read in the window."""
    locked = angle = charge = None
    for menu in call("read_part_menus"):
        if menu["part"] != part:
            continue
        for item in menu["items"]:
            text = item.get("text") or ""
            if item.get("name") == "servoIsLocked":
                locked = item["value"]
            elif item.get("name") == "currentAngle":
                # The line the window shows, such as "Current Angle: 89.9", in the language of the game.
                numbers = re.findall(r"-?\d+(?:[.,]\d+)?", text)
                angle = float(numbers[-1].replace(",", ".")) if numbers else None
            elif item.get("name") == "resourceConsumption":
                # "Power: 50.0kN m max / Electric Charge 1.17mu/s": the number before u/s, in mu/s or u/s.
                match = re.search(r"(-?\d+(?:[.,]\d+)?)\s*(m?)u/s", text)
                if match:
                    charge = float(match.group(1).replace(",", ".")) * (0.001 if match.group(2) else 1)
    return locked, angle, charge


def click_locked(part):
    """Clicks Locked once; False when the game does not let the player click it."""
    try:
        call("click_part_menu_field", part=part, field="servoIsLocked")
        return True
    except RuntimeError as e:
        if "does not let the player click" in str(e):
            return False
        raise


def main():
    global URL
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", required=True, help="the sandbox game under saves/ the craft was copied into")
    parser.add_argument("--craft", default="SPH/Hinge-Rover.craft", help="the craft, relative to Ships/")
    parser.add_argument("--launches", type=int, default=10, help="how many launches at most")
    parser.add_argument("--clicks", type=int, default=10, help="how many clicks on Locked at most")
    parser.add_argument("--settle", type=float, default=8.0, help="seconds to wait once Target angle is set to 90")
    parser.add_argument("--out", default="out", help="where the screenshot goes")
    parser.add_argument("--port", type=int, default=8770, help="the port of KSP-Util-MCPServer")
    options = parser.parse_args()
    URL = "http://127.0.0.1:%d/mcp/" % options.port
    os.makedirs(options.out, exist_ok=True)

    # Without the focus, the game ignores the clicks and stops updating its windows: keep its lock off, so that the
    # script plays as in a window with the focus while another window has it.
    call("set_focus_lock", ignore=True)
    scene = call("get_state")["scene"]
    if scene == "MAINMENU":
        call("open_game", folder=options.folder)
    elif scene == "FLIGHT":
        call("go_to_scene", scene="SPACECENTER")

    launches = []
    shot = False
    for number in range(1, options.launches + 1):
        if number == 1:
            call("launch_vessel", craft=options.craft, site="Runway")
        else:
            call("revert_to_launch")
        call("set_controls", brakes=True)
        time.sleep(3)
        hinge = next(p for p in call("list_parts") if p["name"] == HINGE)["id"]
        call("part_menu", action="open", part=hinge)
        time.sleep(1)
        call("set_part_menu_value", part=hinge, field="targetAngle", value=90)
        time.sleep(options.settle)
        # The Electric charge line changes from one moment to the next, 0 now and then even when the hinge draws
        # power: the largest of a few readings.
        angle, charge = None, 0.0
        for reading in range(6):
            _, angle, drawn = hinge_window(hinge)
            charge = max(charge, drawn or 0.0)
            time.sleep(0.4)
        shows = charge > 0 or (angle is not None and angle < 89.95)
        if not shot and (shows or number == options.launches):
            call("screenshot", path=os.path.join(os.path.abspath(options.out), "hinge-rover.png"),
                 return_image=False)
            shot = True
        clicks = None
        for click in range(1, options.clicks + 1):
            click_locked(hinge)
            time.sleep(0.2)
            if hinge_window(hinge)[0] is True:
                clicks = click
                break
            time.sleep(0.8)
        log("launch %d: Current angle %s, Electric charge %.3g u/s, %s"
            % (number, angle, charge, "Locked turned to Yes at click %d" % clicks if clicks
               else "Locked still No after %d clicks" % options.clicks))
        launches.append((angle, charge, clicks))

    drawing = [l for l in launches if l[1] > 0]
    low = [l for l in launches if l[0] is not None and l[0] < 89.95]
    checks = [
        (all(a is not None and 89.5 <= a <= 90.5 for a, _, _ in launches),
         "the hinge reaches 90 on every launch (Current angle %s)" % ", ".join(str(a) for a, _, _ in launches)),
        (True, "%d of %d launches reading 89.9 or less, %d drawing electric charge at 90 (information only)"
         % (len(low), len(launches), len(drawing))),
        (all(c == 1 for _, _, c in launches),
         "(fix) Locked turns to Yes at the first click on every launch (clicks: %s)"
         % ", ".join(str(c) if c else ">%d" % options.clicks for _, _, c in launches)),
    ]
    for ok, text in checks:
        print("PASS" if ok else "FAIL", text)
    passed = sum(1 for ok, _ in checks if ok)
    print("%d of %d checks passed" % (passed, len(checks)))
    sys.exit(0 if passed == len(checks) else 1)


main()
