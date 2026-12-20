@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Installer
echo [0/5] checking for uv...
where uv >nul 2>&1

REM install uv

if not errorlevel 1 goto :uv_ok
echo [1/5] uv not found, installing it...
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
goto :prompt_ffmpeg


:uv_ok
echo [1/5] uv already installed, skipping...
:prompt_ffmpeg
echo:

REM FFmpeg
choice /c YN /m " [2/5] Install shared FFmpeg libraries via winget (required if not already installed)?"
if errorlevel 2 goto skip_ffmpeg

echo Installing Gyan.FFmpeg.Shared via winget...
winget install -e --id Gyan.FFmpeg.Shared --accept-source-agreements --accept-package-agreements
if errorlevel 1 (
    echo [Warning] FFmpeg installation failed or winget is unavailable.
    echo You may need to install FFmpeg Shared libraries manually.
)
goto ffmpeg_done

:skip_ffmpeg
echo Skipping FFmpeg installation.

:ffmpeg_done


choice /c YN /m "[3/5] Install Microsoft Visual C++ Redistributable (required for TorchCodec)?"
if errorlevel 2 goto :skip_vis

echo Downloading Microsoft Visual C++ Redistributable...

set "VCR=%TEMP%\vc_redist.x64.exe"

powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile '%VCR%'"
if errorlevel 1 goto :fail_vc

echo Please approve the administrator prompt.

powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%VCR%' -ArgumentList '/install /quiet /norestart' -Verb RunAs -Wait"

del "%VCR%" 2>nul

echo Visual C++ Redistributable installation finished.

:skip_vis

echo [4/5] Installing Dependencies (May take a while)

uv sync --locked

choice /c YN /m "[5/5] Run Dumper.py (required for node generation)?"
if errorlevel 2 goto :done

echo Running... please wait
uv run Dumper.py

:done
pause
exit /b 0