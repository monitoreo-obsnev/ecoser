@echo off
rem Installer of the ecoser app for Windows, adapted from the installer of MonitorEO (installer/windows/instalar.bat of
rem monitoreo-obsnev/monitoreo). Download and open it with a command in the Command Prompt (what curl downloads has no
rem mark of the Internet, so SmartScreen does not stop it):
rem
rem   curl -fsSLo "%TEMP%\install-ecoser.bat" https://raw.githubusercontent.com/monitoreo-obsnev/ecoser/main/installer/windows/install.bat && "%TEMP%\install-ecoser.bat"
rem
rem It installs in %USERPROFILE%\ecoser, without administrator rights: micromamba (in micromamba\), the Python
rem environment of ecoser from its environment.yml (in env\: natcap.invest, GDAL, Streamlit, pywebview, monitoreo) and
rem ecoser from its latest release (or ECOSER_REF; main if there is no release yet). It puts the shortcut "ecoser" on
rem the Desktop, which opens the app in its window with pythonw.exe, without a console (its messages go to
rem %USERPROFILE%\ecoser\output.log), and opens it. If the environment exists and was made with the same
rem environment.yml, only ecoser is updated; set ECOSER_REINSTALL=1 to make it again, ECOSER_NO_OPEN=1 not to open it. No accents: cmd reads this file
rem with the code page of the console. The parentheses of each echo close in its own line.
setlocal
title Installer of ecoser
set "GH=monitoreo-obsnev/ecoser"
set "DIR=%USERPROFILE%\ecoser"
set "ENV=%DIR%\env"
set "MAMBA_DIR=%DIR%\micromamba"
set "MAMBA=%MAMBA_DIR%\micromamba.exe"
set "PYTHONNOUSERSITE=1"

echo Installer of ecoser
echo ===================
echo.
echo It installs in %DIR%, without administrator rights, Python and the libraries of ecoser
echo (about 0.5 GB to download and 2 GB on disk, only the first time).
echo.
if not exist "%DIR%" mkdir "%DIR%"
powershell -NoProfile -Command "if (Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*ecoser.app.launcher*' }) { exit 1 }" || goto :open

set "REF=%ECOSER_REF%"
rem the latest release from the address that github.com/.../releases/latest redirects to (no limit of the API)
if "%REF%"=="" for /f "usebackq delims=" %%u in (`curl -fsSLI -o nul -w "%%{url_effective}" "https://github.com/%GH%/releases/latest"`) do set "LATEST=%%u"
if "%REF%"=="" if not "%LATEST%"=="" for %%t in (%LATEST:/= %) do set "LAST=%%t"
if "%REF%"=="" if /i not "%LAST%"=="releases" if not "%LAST%"=="" set "REF=%LAST%"
if "%REF%"=="" (
  echo ecoser has no release yet, or GitHub could not be reached: installing its branch main.
  set "REF=main"
)
echo ecoser: %REF%
curl -fsL -o "%DIR%\environment.yml" "https://raw.githubusercontent.com/%GH%/%REF%/environment.yml" || goto :fail

if "%ECOSER_REINSTALL%"=="1" goto :environment
if not exist "%ENV%\python.exe" goto :environment
if not exist "%ENV%\.ecoser-environment.yml" goto :environment
powershell -NoProfile -Command "function L($p) { (Get-Content -LiteralPath $p) -replace '\s*#.*$','' | Where-Object { $_.Trim() -and $_ -notmatch 'monitoreo @' } }; if (Compare-Object (L ($env:DIR + '\environment.yml')) (L ($env:ENV + '\.ecoser-environment.yml'))) { exit 1 }" || goto :environment
echo The Python environment is already in %ENV%: updating ecoser only.
goto :ecoser

:environment
if not exist "%MAMBA_DIR%" mkdir "%MAMBA_DIR%"
if exist "%MAMBA%" goto :mambaok
echo 1/3 Downloading micromamba (the package installer of conda-forge)...
set "URL=https://github.com/mamba-org/micromamba-releases/releases/latest/download/micromamba-win-64"
curl -fL --progress-bar -o "%MAMBA%.part" "%URL%" || goto :fail
curl -fsL -o "%MAMBA%.sha256" "%URL%.sha256" || goto :fail
powershell -NoProfile -Command "if ((Get-FileHash -Algorithm SHA256 -LiteralPath ($env:MAMBA + '.part')).Hash -ne (Get-Content -Raw -LiteralPath ($env:MAMBA + '.sha256')).Trim()) { exit 1 }" || goto :damaged
move /y "%MAMBA%.part" "%MAMBA%" >nul || goto :fail
:mambaok
rem micromamba needs the runtime of Visual C++, which a new Windows does not have
"%MAMBA%" --version >nul 2>&1 || call :vcruntime || goto :novcruntime

echo 2/3 Installing Python and the libraries of ecoser (several minutes)...
if exist "%ENV%" rmdir /s /q "%ENV%"
set "MAMBA_ROOT_PREFIX=%MAMBA_DIR%"
rem the packages, while they are installed, in a short folder: some of their paths would pass the 260 characters
set "CONDA_PKGS_DIRS=%SystemDrive%\ecoser-pkgs"
if not exist "%CONDA_PKGS_DIRS%" mkdir "%CONDA_PKGS_DIRS%" 2>nul || set "CONDA_PKGS_DIRS=%MAMBA_DIR%\pkgs"
"%MAMBA%" create -y -p "%ENV%" -f "%DIR%\environment.yml" || goto :fail
"%MAMBA%" clean -y --all >nul 2>&1
if exist "%SystemDrive%\ecoser-pkgs" rmdir /s /q "%SystemDrive%\ecoser-pkgs" >nul 2>&1
if exist "%MAMBA_DIR%\pkgs" rmdir /s /q "%MAMBA_DIR%\pkgs" >nul 2>&1
if exist "%ENV%\.ecoser-environment.yml" del "%ENV%\.ecoser-environment.yml"

:ecoser
echo 3/3 Installing ecoser %REF% and checking it...
"%ENV%\python.exe" -s -m pip install --quiet --no-deps --force-reinstall "ecoser @ https://github.com/%GH%/archive/%REF%.zip" || goto :fail
"%ENV%\python.exe" -s -m ecoser.app.launcher --selftest || goto :selftest
powershell -NoProfile -Command "Set-Content -NoNewline -LiteralPath ($env:ENV + '\.ecoser-ref') -Value $env:REF"
copy /y "%DIR%\environment.yml" "%ENV%\.ecoser-environment.yml" >nul

rem the shortcut, with the icon of ecoser converted to .ico (without it, that of Python)
"%ENV%\python.exe" -s -c "import ecoser.app, os, sys; from PIL import Image; Image.open(os.path.join(os.path.dirname(ecoser.app.__file__), 'assets', 'icon.png')).save(sys.argv[1], sizes=[(16,16),(32,32),(48,48),(256,256)])" "%ENV%\ecoser.ico" >nul 2>&1
powershell -NoProfile -Command "$s = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'ecoser.lnk')); $s.TargetPath = Join-Path $env:ENV 'pythonw.exe'; $s.Arguments = '-s -m ecoser.app.launcher'; $s.WorkingDirectory = $env:DIR; $ico = Join-Path $env:ENV 'ecoser.ico'; if (-not (Test-Path -LiteralPath $ico)) { $ico = Join-Path $env:ENV 'python.exe' }; $s.IconLocation = $ico + ',0'; $s.Save()"

echo.
echo Done. ecoser opens now in its window; to close it, close that window.
echo To open it again: double click "ecoser" on the Desktop. You can close this window now.
if not "%ECOSER_NO_OPEN%"=="1" start "" "%ENV%\pythonw.exe" -s -m ecoser.app.launcher
exit /b 0

:vcruntime
rem the DLLs of the runtime of Visual C++ next to micromamba.exe, without installing anything in Windows (as an app
rem may have them): from the package vc14_runtime of conda-forge (a .conda: a zip with a .tar.zst, which the tar of
rem Windows 11 opens), only if Microsoft signs them
echo     Adding the runtime of Visual C++ of Microsoft, which micromamba needs...
set "VC=%MAMBA_DIR%\vc14_runtime"
if exist "%VC%" rmdir /s /q "%VC%"
mkdir "%VC%" || exit /b 1
curl -fsSL -o "%VC%\vc14_runtime.conda" "https://conda.anaconda.org/conda-forge/win-64/vc14_runtime-14.51.36247-habf1de7_42.conda" || exit /b 1
tar -xf "%VC%\vc14_runtime.conda" -C "%VC%" || exit /b 1
for %%f in ("%VC%\pkg-*.tar.zst") do tar -xf "%%~f" -C "%VC%" || exit /b 1
powershell -NoProfile -Command "$n = 0; foreach ($f in Get-ChildItem -LiteralPath $env:VC -Filter *.dll) { $s = Get-AuthenticodeSignature -LiteralPath $f.FullName; if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') { exit 1 }; Copy-Item -LiteralPath $f.FullName -Destination $env:MAMBA_DIR -Force; $n++ }; if ($n -eq 0) { exit 1 }" || exit /b 1
rmdir /s /q "%VC%"
"%MAMBA%" --version >nul 2>&1 || exit /b 1
exit /b 0

:novcruntime
echo.
echo ERROR: micromamba needs the runtime of Visual C++ of Microsoft, which this computer does not have and the
echo installer could not add. Install it from https://aka.ms/vs/17/release/vc_redist.x64.exe (it asks for an
echo administrator) and open the installer again.
pause
exit /b 1

:open
echo.
echo ERROR: ecoser is open. Close the window of the app and open the installer again.
pause
exit /b 1

:selftest
echo.
echo ERROR: ecoser is installed, but its self-test fails (the lines above say why). Open the installer again with
echo ECOSER_REINSTALL=1 (set ECOSER_REINSTALL=1 in the Command Prompt before the command).
pause
exit /b 1

:damaged
echo.
echo ERROR: the download of micromamba is damaged.
:fail
echo.
echo ERROR: the installation did not finish. Check the internet connection and open the installer again.
echo If it keeps failing, report it at https://github.com/monitoreo-obsnev/ecoser/issues
pause
exit /b 1
