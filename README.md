# Robotics Servo Lock Fix

> [!IMPORTANT]
> **This mod is no longer maintained here.** It has been merged into **[No More Workarounds](https://github.com/lhervier/KSP-Fix-NoMoreWorkarounds)**,
> a single pack of fixes for KSP 1.12: this fix now lives in [its documentation](https://github.com/lhervier/KSP-Fix-NoMoreWorkarounds/tree/main/docs/robotics/robotics-servo-lock).
>
> If you installed it, remove its `GameData/KSPFixRoboticsServoLock` folder before installing No More Workarounds,
> or its patches would be applied twice.

**⚠️ Not finished yet.** This is a new fix, not a finished mod. The code and the conclusions on this page can still change.

A fix for stock KSP 1.12, kept as small as possible: one Harmony prefix, in one source file. It is a mod of its own,
checked on top of [KSP Community Fixes](https://github.com/KSPModdingLibs/KSPCommunityFixes), the base most players run,
and it does not need it. Here is what it fixes:

> **A hinge that stands still can refuse to lock.** Near 90°, a G-00 or G-11 hinge that does not move at all, as far
> as the eye can tell, is still taken for a moving one: the *Locked* switch of its part action window does nothing, the
> action group that locks it says the servo is moving, and it keeps drawing electric charge.

<img src="imgs/robotics-servo-lock.gif" width="640" alt="A small rover on the runway, the part action window of the G-00 hinge on the front of its cabin open; the target angle is raised from 0 to 90 and the hinge raises a tank upright; current angle 89.9; the Locked switch is clicked several times and stays at No, while the electric charge drawn by the hinge changes from one moment to the next">

*KSP 1.12 with KSP Community Fixes, without this mod, the protocol of [In the part action window](#in-the-part-action-window).
The game is in French in these GIFs: in the part action window, "Angle cible" reads "Target angle", "Angle actuel"
"Current angle", "Verrouillé : Non" "Locked: No" and "Charge électrique" "Electric charge".*

KSP reads the angle of these two hinges from Euler angles, and near 90° that reading jumps back and forth by a few
hundredths of a degree while the hinge stands still. See [The culprit](#the-culprit). This mod reads the same angle
from the hinge's rotation instead.

**How this was made.** The investigation and the code were written with Claude, Anthropic's AI
assistant. Everything here was reviewed and validated by a human — me. I am saying so up front, because
contributions made with an AI deserve a closer look than others, and because some people would rather
stop reading here. That look should be quick: the stock code involved is named and quoted on this page, and the fix
is one prefix, in one source file you can read in a few minutes.

## Why it matters

A robotic part is locked when it should hold still: locked, it holds its position and no longer draws power. KSP only
locks a part that does not move, and says nothing in the part action window when it refuses: the switch stays as it
was. Unlocked, a motor draws electric charge only while KSP takes it for a moving one, in proportion to the speed it
measures: a hinge taken for a moving one keeps drawing it while it stands still.

90° is where a hinge often stands: a folded arm, a leg or a panel deployed square to its base. A G-00 or G-11 hinge
there, still, can then be refused its lock for as long as it stays there, or only now and then, depending on how it
holds its load. A hinge that its load pushes a little past 90° is the worst case: its lock is refused click after
click.

Only the G-00 and G-11 hinges are concerned among the stock parts: the alligator hinges, the G-32W hinge, the rotation
servos, the rotors and the pistons read their position another way.

## The culprit

A robotic part is locked only if it is not moving. `BaseServo.EngageServoLock`, called by the lock actions, refuses
when `IsMoving()` is true, and `BaseServo.UpdatePAWUI` makes the *Locked* switch inert the same way:

```csharp
// BaseServo.UpdatePAWUI (KSP 1.12)
base.Fields["servoIsLocked"].guiInteractable = (servoIsLocked || !IsMoving()) && GameSettings.ADVANCED_TWEAKABLES;
```

`IsMoving()` compares a rate with a fixed threshold, `transformRateOfMotion > 0.049` for a hinge. That rate is worked
out at each physics step: the change of the part's reading since the step before, as an absolute value, divided by
the step's length, and averaged over the last 20 steps (`BaseServo.CalculateAverageRateOfMovement`). At the usual 50
steps per second, the threshold is about 0.001° per step: 0.02° in a single step of the last 20 is enough.

For a hinge, the reading is an Euler angle, taken on the part's main axis:

```csharp
// BaseServo.currentTransformAngle (KSP 1.12)
if (text == "X")
{
    num = movingPartObject.transform.localEulerAngles.x;
}
```

The G-00 and G-11 hinges turn about their X axis. Unity's Euler angle on X is an arcsine: near ±90°, the
smallest rounding of a `float` in the rotation of the hinge reads as a jump of the angle, and the closer to 90°, the
larger the jump. At 90° exactly, the reading goes from 90 to 89.98 and back as the last bit of the rotation changes:
one such jump is worth a rate of 0.0495, just above the threshold. Past 90°, the reading folds back: 90.07° reads as
89.93°.

KSP knows that hinges jump at their limits, and `ModuleRoboticServoHinge.GetFrameDisplacement` ignores the jumps of
less than 0.025° when both the target and the angle are within 0.025° of a limit. That does not cover these cases:

- **A hinge just short of 90°**, between about 89.8° and 89.975°: the jumps there are large enough to pass the
  threshold, and the angle is not close enough to the limit for the filter.
- **A hinge past 90°.** Its reading is folded back below 90°, out of the 0.025° the filter leaves.
- **A hinge locked by an action group.** The filter tests `currentAngle`, which only `UpdatePAWUI` updates, while the
  part action window of the hinge is open. Closed, the filter compares an old value, often far from 90°, and lets
  every jump through.

## Checking the culprit

KSP 1.12.5 with the Breaking Ground expansion and [KSP Community Fixes](https://github.com/KSPModdingLibs/KSPCommunityFixes)
1.41.1. Two vessels, made of stock parts, one for each way of locking a hinge. Use a sandbox game, and turn on
**Advanced Tweakables** in the game's settings: robotic parts are locked from there.

### In the part action window

The vessel is [Hinge-Rover.craft](diag/Hinge-Rover.craft), built in the SPH by hand, nothing edited in the file: a
small rover with a G-00 hinge on the front of its cabin, which carries a full FL-T400 tank. The hinge was turned upside
down, so that at its maximum angle, 90°, it raises the tank upright, and it was turned a little on its mount, so that
the tank, upright, leans. Its weight can push the hinge a little past 90°: about 90.08°, which KSP reads as 89.92°,
where the reading jumps and the filter does not reach (see [The culprit](#the-culprit)). It does not every time: the
hinge may also stop at 90.0° exactly, or just short of 90°, where the lock works most of the time.

Copy it into the `Ships\SPH` folder of the game.

1. In the SPH, load **Hinge-Rover** and launch it. It stands on the runway; put the brakes on (**B**).
2. Open the part action window of the hinge and set **Target angle** to 90 with its slider: the tank rises upright.
   Wait a few seconds, until it stands still.
3. Click **Locked**.

Without this mod, if *Current angle* reads 90.0 at step 2 and the *Electric charge* line stays at 0, the hinge did
not go past 90° and will lock: revert to launch and start again. It may take a few launches.

| Without this mod | With this mod |
|---|---|
| <img src="imgs/robotics-servo-lock.gif" width="400" alt="The rover on the runway, the part action window of the hinge open: the target angle is raised from 0 to 90 and the hinge raises the tank upright; current angle 89.9; Locked is clicked several times and stays at No, the electric charge changes from one moment to the next"> | <img src="imgs/robotics-servo-lock-modded.gif" width="400" alt="The same rover with this mod: the target angle is raised from 0 to 90 and the hinge raises the tank upright; current angle 90.0, electric charge 0; Locked is clicked once and turns to Yes"> |

*Steps 2 and 3; same vessel, same steps. The game is in French: see the translation under the first GIF of this page.*

- **Without this mod:** *Current angle* reads 89.9, nothing moves, and the *Electric charge* line shows the hinge
  drawing power, a value that changes from one moment to the next. **Locked** stays at *No*; clicked again and again,
  it may end up turning to *Yes*.
- **With this mod:** *Current angle* reads 90.0, or 90.1, the true angle, no longer folded back below 90, and the
  *Electric charge* line reads 0. **Locked** turns to *Yes* at the first click.

**By script.** [run-hinge-rover.py](diag/automation/run-hinge-rover.py) plays the same steps through
[KSP-Util-MCPServer](https://github.com/lhervier/KSP-Util-MCPServer), and reads what the player reads: the part
action window of the hinge. Python 3 only, nothing to install: start KSP with KSP-Util-MCPServer, copy
[Hinge-Rover.craft](diag/Hinge-Rover.craft) into the `Ships\SPH` folder of a sandbox game, then run:

```
python run-hinge-rover.py --folder <your sandbox game> --out out
```

It plays ten launches, reverting to launch between them. At each, it clicks **Locked** once a second until it turns
to *Yes*, ten clicks at most, and counts the clicks. It takes a screenshot, prints a line per launch and a list of
checks, each PASS or FAIL, then exits with 0 when all pass, 1 otherwise. The check marked (fix) is what this mod
promises.

One run without this mod, one with it. *Current angle* and *Electric charge* as the part action window shows them
once the tank stands still (the largest of six readings over two seconds for the charge: the line reads 0 now and
then even when the hinge draws power); clicks on **Locked** until it turned to *Yes* ("> 10": still *No* after ten
clicks):

| Launch | Without this mod: *Current angle* | *Electric charge* | Clicks | With this mod: *Current angle* | *Electric charge* | Clicks |
|---|---|---|---|---|---|---|
| 1 | 90.0 | 0 | 1 | 90.0 | 0 | 1 |
| 2 | **89.9** | 0 | **> 10** | 90.0 | 0 | 1 |
| 3 | 90.0 | 0 | 1 | 90.1 | 0 | 1 |
| 4 | **89.9** | **1.62 mu/s** | **> 10** | 90.0 | 0 | 1 |
| 5 | **89.9** | **1.02 mu/s** | **> 10** | 90.0 | 0 | 1 |
| 6 | **89.9** | **1.07 mu/s** | **> 10** | 90.1 | 0 | 1 |
| 7 | 90.0 | 0 | 1 | 90.1 | 0 | 1 |
| 8 | 90.0 | 0 | 1 | 90.1 | 0 | 1 |
| 9 | 90.0 | 0 | 1 | 90.0 | 0 | 1 |
| 10 | 90.0 | 0 | 1 | 90.0 | 0 | 1 |

Without this mod, four launches out of ten left the hinge past 90°, read 89.9: none of them locked in ten clicks.
With it, every launch locked at the first click, and the run ended with:

```
PASS the hinge reaches 90 on every launch (Current angle 90.0, 90.0, 90.1, 90.0, 90.0, 90.1, 90.1, 90.1, 90.0, 90.0)
PASS 0 of 10 launches reading 89.9 or less, 0 drawing electric charge at 90 (information only)
PASS (fix) Locked turns to Yes at the first click on every launch (clicks: 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
3 of 3 checks passed
```

### With an action group

The vessel is [Hinge-Lock.craft](diag/Hinge-Lock.craft): a G-11 hinge standing on a probe core and a large tank,
unlocked, with a target angle of 0° and a full FL-T400 tank on its moving side. Its action group 1 toggles the lock
of the hinge, its action group 2 sends the hinge to its maximum angle, 90°. Copy it into the `Ships\VAB` folder of the
game.

1. In the VAB, load **Hinge-Lock** and launch it. It stands on the launch pad.
2. Wait a few seconds, then press **2**: the hinge turns to 90°, and the tank lies horizontal. Do not open the part
   action window of the hinge: open, it would hide the problem (see [The culprit](#the-culprit)).
3. Wait a few seconds, then press **1** to lock the hinge.
4. If it locked, press **1** again to unlock it, wait three seconds, and press **1** once more. Do it a few times.

Wait between unlocking and locking: KSP judges the motion of the hinge on its last 20 physics steps, and a hinge
locked a moment ago has not moved during them.

- **Without this mod:** it depends on the launch. On some, every attempt locks the hinge: the tank pushes it past 90°,
  far enough for its reading to hold still, and its part action window, opened afterwards, reads 89.5. Revert to
  launch and start again. On the others, attempts are refused, most of them, press after press: a message says that
  the robotic part cannot be locked because the servo is moving, and the hinge stays unlocked.
- **With this mod:** every attempt locks the hinge, on every launch. Its part action window, opened at the end,
  shows it locked, at 90.0, or a little past 90 when the tank pushed it there: 90.5 rather than 89.5.

**By script.** [run-hinge-lock.py](diag/automation/run-hinge-lock.py) plays the same steps through
[KSP-Util-MCPServer](https://github.com/lhervier/KSP-Util-MCPServer), and reads what the player reads: the messages
on the screen, and the part action window of the hinge at the end. Python 3 only, nothing to install: start KSP with
KSP-Util-MCPServer, copy [Hinge-Lock.craft](diag/Hinge-Lock.craft) into the `Ships\VAB` folder of a sandbox game,
then run:

```
python run-hinge-lock.py --folder <your sandbox game> --out out
```

It plays ten launches, reverting to launch between them. At each, it locks the hinge five times, pressing **1** once
a second until no message refuses it, ten presses at most, and counts the presses. It takes a screenshot, prints a
line per attempt and a list of checks, each PASS or FAIL, then exits with 0 when all pass, 1 otherwise. The check
marked (fix) is what this mod promises.

One run without this mod, one with it. Presses on **1** until the hinge locked, for each of the five attempts of a
launch ("> 10": still refused after ten presses), and *Current angle* in the part action window opened at the end
of the tenth launch:

| Launch | Without this mod | With this mod |
|---|---|---|
| 1 | 1, 1, 1, 1, 1 | 1, 1, 1, 1, 1 |
| 2 | 1, 1, 1, 1, 1 | 1, 1, 1, 1, 1 |
| 3 | 1, 1, 1, 1, 1 | 1, 1, 1, 1, 1 |
| 4 | 1, 1, 1, 1, 1 | 1, 1, 1, 1, 1 |
| 5 | **> 10, 2, 4, > 10**, 1 | 1, 1, 1, 1, 1 |
| 6 | 1, 1, 1, 1, 1 | 1, 1, 1, 1, 1 |
| 7 | **3**, 1, **2**, 1, **6** | 1, 1, 1, 1, 1 |
| 8 | 1, 1, 1, 1, 1 | 1, 1, 1, 1, 1 |
| 9 | **3**, 1, **4**, 1, 1 | 1, 1, 1, 1, 1 |
| 10 | 1, 1, 1, 1, 1 | 1, 1, 1, 1, 1 |
| *Current angle* at the end | 89.5 | 90.5 |

Without this mod, three launches out of ten showed the problem, with 9 attempts out of their 15 refused at least
once, two of them still refused after ten presses. Each refused press put the message on the screen (the game in
French: "Impossible de verrouiller la pièce robotisée, le servomoteur est en mouvement."). On the other seven
launches, every attempt locked; at the end of the tenth, the window reads 89.5: the tank had pushed the hinge past
90°, far enough for its reading to hold still. With this mod, every attempt of every launch locked at the first press, and the run ended with:

```
PASS the hinge stands at 90, its window opened at the end (Current angle 90.5)
PASS (fix) every attempt locks the hinge at the first press (launch 1: 1, 1, 1, 1, 1; [...] launch 10: 1, 1, 1, 1, 1)
2 of 2 checks passed
```

### Away from 90°

The hinge locks as on stock, where it stands. With this mod, on the **Hinge-Lock** vessel: with the target angle
set to 45° in the part action window and the hinge locked there, *Current angle* reads 45.1 before and after the lock;
with the target set to −60°, the window closed and the hinge locked with **1**, the window reopened reads −60.1 and
*Locked*.

### In the log

At `Debug` (see [Settings](#settings)), `KSP.log` gets one line for each robotic part the mod reads, the first time it
reads it:

```
[KSPFixRoboticsServoLock] [DEBUG] hinge.01 (…): angle read from the rotation, 0.0000 (Euler angle 0.0000)
```

## The fix

One prefix, with its switch in [Settings](#settings), on by default. Nothing is saved; removing the mod gives the
stock behaviour back at once.

- **`exactAngle`.** A prefix on `BaseServo.currentTransformAngle`, for a robotic part whose main axis is X. It reads
  the angle of the moving part from its local rotation `q`, as its rotation about X: `2·atan2(q.x, q.w)`, in degrees,
  with `q.w` kept positive. That is the angle the motor's own target is built from
  (`Quaternion.AngleAxis(angle, Vector3.right)`), with the same resolution everywhere, and no folding past 90°. Every
  other robotic part keeps the stock reading.

`currentTransformAngle` does not only feed `IsMoving()`: the angle a hinge is locked at, the motor's target when it is
unlocked or engaged again, the target held when power runs out and the *Current angle* of the part action window all
come from it. They all read the same angle from then on, the true one past 90°.

**Why not measure the motion another way.** The jumps are in the reading, not in the hinge: a cleverer average of a
wrong reading would still be wrong, and so would the lock angle and the targets that come from it.

**Why not widen the filter at the limits.** It only covers a limit, and only while the part action window is open: a
hinge folded back past 90°, or locked by an action group, would still be refused.

## Other mods

- **[EasyRobotics](https://github.com/KSPModStewards/EasyRobotics)**, an inverse kinematics controller for the
  Breaking Ground servos, reads the angle of each hinge through `BaseServo.currentTransformAngle`, the method this mod
  patches: to rebuild the pose of the arm, to tell when a servo has reached its target (within 1°, and
  `transformRateOfMotion` below 0.2), and to hold a servo where it stands when tracking stops. Its author left a note
  there: `// we probably want something a bit smarter here, BaseServo.IsMoving() ?`. With this mod, a G-00 or G-11
  hinge near 90° reads its true angle, steady and not folded back: EasyRobotics may well work better with it.

  Checked with [Hinge-EasyRobotics.craft](diag/Hinge-EasyRobotics.craft), EasyRobotics 1.0.0: the **Hinge-Lock** vessel of
  [With an action group](#with-an-action-group) with a KAL-1000 controller, its chain set to the hinge and the tank,
  constraint *Position*. Launched, **2** pressed, *Forward/Back* set to 2.22 m (the red target on the green effector,
  the hinge at 90°), *Tracking* on in *Continuous* mode, the hinge's window never opened: for a minute, *Status* reads
  *Locked on target* all along, with this mod and without. EasyRobotics allows a servo four times the rate KSP allows
  before locking, which the jumps at 90° do not reach here: this arm shows no difference, the case of a hinge pushed
  past 90° is still to check (see [Work in progress](#work-in-progress)).
- **Infernal Robotics Next** has servos of its own, which are not Breaking Ground servos: this mod does not touch them.

## Work in progress

What a player would see if this mod broke something, or what it should fix but was not checked yet, and how to try
it by hand, with the mod and without:

- **An arm driven by [EasyRobotics](https://github.com/KSPModStewards/EasyRobotics)** whose hinge its load pushes
  past 90°: without the mod, EasyRobotics reads the folded angle and rebuilds the arm a little off; with it, it should
  read the true angle and lock on its target the same way.
- **Robotic parts of other mods** whose main axis is X: they get the same reading; their lock and their angle should
  behave as a stock hinge's.

## Install

Copy the `GameData\KSPFixRoboticsServoLock` folder into the `GameData` folder of KSP. It needs
[Harmony](https://github.com/KSPModdingLibs/HarmonyKSP), as KSP Community Fixes does. It only acts on the robotic
parts of the Breaking Ground expansion.

## Settings

`GameData\KSPFixRoboticsServoLock\PluginData\settings.cfg` is read once, when KSP starts:

```
// Reads the angle of a robotic part turning about its X axis (the G-00 and G-11 hinges) from its rotation.
exactAngle = True

// How much the mod writes to KSP.log: Error, Warning, Info or Debug.
logLevel = Info
```

- With `exactAngle = False`, nothing is patched: the hinges read their angle as on stock.
- At `Debug`, the mod writes one line for each robotic part it reads, the first time, with the angle it reads and
  the Euler angle KSP would have read.

## Build

Set `KSPDIR` to the folder of a KSP install with Harmony in its `GameData`, then run `build.bat`: it
compiles `GameData\KSPFixRoboticsServoLock\KSPFixRoboticsServoLock.dll`. Installing is up to you.

## License

[MIT](LICENSE).
