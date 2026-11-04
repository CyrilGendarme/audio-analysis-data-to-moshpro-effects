@echo off

if /I "%~1"=="--dry-run" set DRY_RUN=1

REM Full paths: Git for Windows puts its own GNU find.exe first on PATH,
REM which made the "already running" check always fail and relaunch loopMIDI.
set SYS32=%SystemRoot%\System32

REM --- Check if loopMIDI is already running ---
"%SYS32%\tasklist.exe" /FI "IMAGENAME eq loopMIDI.exe" | "%SYS32%\find.exe" /I "loopMIDI.exe" >nul

if errorlevel 1 (
    echo loopMIDI not running ^> starting it...
    if not "%DRY_RUN%"=="1" (
        start "" "C:\Program Files (x86)\Tobias Erichsen\loopMIDI\loopMIDI.exe"
        REM Give loopMIDI time to start, only when we just launched it.
        REM ping instead of timeout: timeout fails when stdin is redirected.
        "%SYS32%\ping.exe" -n 4 127.0.0.1 >nul
    ) else (
        echo DRY RUN: skipping loopMIDI startup wait.
    )
) else (
    echo loopMIDI already running.
)

REM --- Ensure the virtual MIDI port exists in the loopMIDI registry ---
echo Checking virtual MIDI port configuration...

"%SYS32%\reg.exe" query "HKCU\Software\Tobias Erichsen\loopMIDI\Ports" /v "Audio Analysis To Moshpro" >nul 2>&1
if errorlevel 1 (
    echo Creating virtual port: Audio Analysis To Moshpro...
    if not "%DRY_RUN%"=="1" (
        "%SYS32%\reg.exe" add "HKCU\Software\Tobias Erichsen\loopMIDI\Ports" /v "Audio Analysis To Moshpro" /t REG_DWORD /d 1 /f
        echo Restart loopMIDI to create the new port.
    )
) else (
    echo Virtual port Audio Analysis To Moshpro already configured.
)

exit /b 0
