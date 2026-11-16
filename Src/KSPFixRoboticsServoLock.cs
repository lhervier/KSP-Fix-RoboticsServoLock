using System;
using HarmonyLib;
using UnityEngine;

namespace com.github.lhervier.ksp.fix.roboticsservolock
{
    /// <summary>
    /// Installs the fix the settings turn on, once, when KSP starts: from then on, a robotic part turning about its
    /// X axis reads its angle from its rotation (see <see cref="ExactAngle"/>).
    /// </summary>
    [KSPAddon(KSPAddon.Startup.Instantly, true)]
    public class KSPFixRoboticsServoLock : MonoBehaviour
    {
        private const string HarmonyId = "com.github.lhervier.ksp.fix.roboticsservolock";

        private void Start()
        {
            Settings.Load();
            Log.Info($"Version {typeof(KSPFixRoboticsServoLock).Assembly.GetName().Version}, " +
                $"exactAngle {Settings.ExactAngle}, log level {Log.Level}");
            if (!Settings.ExactAngle)
            {
                return;
            }
            try
            {
                ExactAngle.Install(new Harmony(HarmonyId));
                Log.Info("Exact angle fix installed");
            }
            catch (Exception e)
            {
                Log.Error("Could not install the exact angle fix, a still hinge near 90 degrees can still refuse to " +
                    $"lock, as without it: {e}");
            }
        }
    }
}
