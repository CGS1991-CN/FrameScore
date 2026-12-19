@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
set "R=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python"
for %%I in ("%R%\python.exe" "%R%\bin\python.exe" "%R%\python\python.exe") do (
    if exist "%%~I" (
        "%%~I" -c "import sys;sys.exit(sys.version_info < (3,9))" >nul 2>&1
        if not errorlevel 1 (
            set "P=%%~I"
            goto runpython
        )
    )
)
py -3 -c "import sys;sys.exit(sys.version_info < (3,9))" >nul 2>&1
if not errorlevel 1 goto runlauncher
python -c "import sys;sys.exit(sys.version_info < (3,9))" >nul 2>&1
if not errorlevel 1 (
    set "P=python"
    goto runpython
)
echo Python 3.9+ required. Install Python 3.12 with pip from python.org, then run this installer again.
set "rc=1"
goto finish
:runlauncher
py -3 -X utf8 install.py %*
set "rc=%errorlevel%"
goto finish
:runpython
"%P%" -X utf8 install.py %*
set "rc=%errorlevel%"
:finish
popd
if "%~1"=="" pause
exit /b %rc%
