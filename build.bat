@echo off
REM ============================================================
REM  BUILD THE SITE — double-click this file (Windows)
REM  v2: finds Python FIRST, then runs the build ONCE.
REM  If the build itself fails, it says so — it no longer
REM  blames Python for a build problem.
REM  This file MUST stay in the same folder as build.py + config.json
REM ============================================================
title The Reach — Build Site
cd /d "%~dp0"

echo.
echo  Building your site from config.json...
echo.

REM --- Step 1: find a working Python, WITHOUT running the build yet ---
set PYCMD=
py -3 --version >nul 2>&1
if %ERRORLEVEL%==0 set PYCMD=py -3
if defined PYCMD goto FOUND
python --version >nul 2>&1
if %ERRORLEVEL%==0 set PYCMD=python
if defined PYCMD goto FOUND
python3 --version >nul 2>&1
if %ERRORLEVEL%==0 set PYCMD=python3
if defined PYCMD goto FOUND

echo.
echo  ------------------------------------------------------------
echo   Python was not found.
echo   Install it from python.org — tick "Add Python to PATH"
echo   during install — then double-click this file again.
echo   (Do NOT install the one from the Microsoft Store.)
echo  ------------------------------------------------------------
echo.
pause
exit /b 1

:FOUND
echo  Using: %PYCMD%
echo.

REM --- Step 2: run the build exactly ONCE ---
%PYCMD% build.py
if %ERRORLEVEL%==0 goto SUCCESS

echo.
echo  ------------------------------------------------------------
echo   The build itself FAILED (see the message above).
echo   Python is fine — the problem is usually a missing folder.
echo   build.py, config.json, components/ and js/ must ALL sit
echo   in the SAME folder. Move them together and try again.
echo  ------------------------------------------------------------
echo.
pause
exit /b 1

:SUCCESS
echo.
echo  Done! Opening index.html...
echo.
start "" "index.html"
pause
