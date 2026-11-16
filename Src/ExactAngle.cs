using System;
using System.Collections.Generic;
using Expansions.Serenity;
using HarmonyLib;
using UnityEngine;

namespace com.github.lhervier.ksp.fix.roboticsservolock
{
    /// <summary>
    /// Reads the angle of a robotic part that turns about its X axis (the G-00 and G-11 hinges in stock) from the
    /// rotation of its moving part, rather than from its Euler angles.
    ///
    /// KSP reads that angle as localEulerAngles.x, an arcsine: near +-90 degrees, the rounding of a float in the
    /// rotation, about 0.00001 degree, reads as a jump of 0.003 to 0.02 degree, and beyond 90 degrees the reading
    /// folds back (90.07 reads 89.93). The part does not move, but its reading jumps nearly every other physics
    /// step: BaseServo.IsMoving() averages those jumps over 20 steps, says the part moves, and the part cannot be
    /// locked (nor detached or moved in EVA construction). Read from the rotation, the angle has the same
    /// resolution everywhere and does not fold back.
    /// </summary>
    internal static class ExactAngle
    {
        // Instance ids of the modules already logged at Debug: one line per robotic part, not one per step.
        private static readonly HashSet<int> Logged = new HashSet<int>();

        /// <summary>Patches BaseServo.currentTransformAngle with <see cref="Prefix"/>.</summary>
        public static void Install(Harmony harmony)
        {
            var target = AccessTools.Method(typeof(BaseServo), "currentTransformAngle");
            harmony.Patch(target, prefix: new HarmonyMethod(typeof(ExactAngle), nameof(Prefix)));
        }

        /// <summary>
        /// For a robotic part whose main axis is X, sets <paramref name="__result"/> to the angle of its moving part
        /// about that axis, in degrees within [-180, 180], and skips KSP's reading. Leaves every other robotic part
        /// to KSP.
        /// </summary>
        private static bool Prefix(BaseServo __instance, ref float __result)
        {
            if (__instance.mainAxis != "X")
            {
                return true;
            }
            GameObject moving = __instance.MovingObject();
            if (moving == null)
            {
                return true;
            }
            __result = AngleAboutX(moving.transform.localRotation);
            if (Log.IsDebugEnabled && Logged.Add(__instance.GetInstanceID()))
            {
                float euler = moving.transform.localEulerAngles.x;
                if (euler > 180f)
                {
                    euler -= 360f;
                }
                Log.Debug($"{__instance.part.name} ({__instance.part.persistentId}): angle read from the rotation, " +
                    $"{__result:F4} (Euler angle {euler:F4})");
            }
            return false;
        }

        /// <summary>
        /// Returns the angle, in degrees within [-180, 180], of the rotation <paramref name="q"/> about the X axis
        /// (its twist about X): for a rotation built by Quaternion.AngleAxis(angle, Vector3.right), that angle.
        /// </summary>
        internal static float AngleAboutX(Quaternion q)
        {
            double x = q.x;
            double w = q.w;
            // q and -q are the same rotation: w kept positive, the half angle stays within [-90, 90].
            if (w < 0)
            {
                x = -x;
                w = -w;
            }
            return (float)(2.0 * Math.Atan2(x, w) * (180.0 / Math.PI));
        }
    }
}
