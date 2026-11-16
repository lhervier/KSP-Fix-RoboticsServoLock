@echo off
REM Compiles GameData\KSPFixRoboticsServoLock\KSPFixRoboticsServoLock.dll. Installing is up to you: copy the
REM GameData\KSPFixRoboticsServoLock folder into the GameData of KSP.
setlocal
cd /d "%~dp0"

if not defined KSPDIR (
    echo ERROR: KSPDIR is not set. Point it at your KSP install folder.
    exit /b 1
)

dotnet build KSPFixRoboticsServoLock.csproj -c Release -p:KSPDIR="%KSPDIR%"
exit /b %errorlevel%
