@echo off

if /I "%~1"=="--dry-run" set DRY_RUN=1

REM --- Check if loopMIDI is already running ---
tasklist /FI "IMAGENAME eq loopMIDI.exe" | find /I "loopMIDI.exe" >nul

if errorlevel 1 (
    echo loopMIDI not running ^> starting it...
    if not "%DRY_RUN%"=="1" (
        start "" "C:\Program Files (x86)\Tobias Erichsen\loopMIDI\loopMIDI.exe"
        REM Give loopMIDI time to start, only when we just launched it.
        REM ping instead of timeout: timeout fails when stdin is redirected.
        ping -n 4 127.0.0.1 >nul
    ) else (
        echo DRY RUN: skipping loopMIDI startup wait.
    )
) else (
    echo loopMIDI already running.
)

REM --- Ensure virtual MIDI ports exist in loopMIDI registry ---
echo Checking virtual MIDI port configuration...
set RESTART_LOOPMIDI=0

reg query "HKCU\Software\Tobias Erichsen\loopMIDI\Ports" /v "Audio Analysis To Moshpro" >nul 2>&1
if errorlevel 1 (
    echo Creating virtual port: Audio Analysis To Moshpro...
    reg add "HKCU\Software\Tobias Erichsen\loopMIDI\Ports" /v "Audio Analysis To Moshpro" /t REG_DWORD /d 1 /f
    set RESTART_LOOPMIDI=1
) else (
    echo Virtual port Audio Analysis To Moshpro already configured.
)

exit /b 0