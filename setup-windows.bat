@echo off
REM ============================================================
REM  LIFE ^& weekend magazine - Windows setup
REM
REM  Double-click. Handles: folder check, Python check,
REM  package install, git init, and the GitHub push.
REM  Every step prints [OK] or [STOP] with a reason.
REM ============================================================
setlocal enabledelayedexpansion

cd /d "%~dp0"

echo ============================================================
echo  LIFE ^& weekend magazine
echo ============================================================
echo.
echo  Folder:
cd
echo.

if not exist life_digest.py (
  echo  [STOP] life_digest.py is not here.
  echo         The address bar should end with the folder
  echo         that contains life_digest.py.
  echo.
  pause
  exit /b 1
)

if not exist ".github\workflows\weekend-digest.yml" (
  echo  [STOP] .github\workflows\weekend-digest.yml is missing.
  echo         Dotfolders were skipped when unzipping.
  echo         Explorer: View ^> Show ^> Hidden items
  echo         Then unzip again, overwriting.
  echo.
  pause
  exit /b 1
)
echo  [OK]  files present

where python >nul 2>nul
if errorlevel 1 (
  echo  [STOP] python is not on PATH.
  echo         https://www.python.org/downloads/
  echo         Tick "Add python.exe to PATH" during setup.
  echo.
  pause
  exit /b 1
)
for /f "tokens=*" %%v in ('python --version') do echo  [OK]  %%v

echo.
echo  Installing packages (1-2 minutes the first time) ...
echo.
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo  [STOP] Package install failed. See the messages above.
  echo.
  pause
  exit /b 1
)
echo.
echo  [OK]  packages installed

where git >nul 2>nul
if errorlevel 1 (
  echo  [STOP] git is not installed.
  echo         https://git-scm.com/download/win
  echo.
  pause
  exit /b 1
)
echo  [OK]  git found

if not exist .git (
  git init -q
  git branch -M main >nul 2>nul
  echo  [OK]  git repository created
) else (
  echo  [OK]  git repository already exists
)

git add -A
git -c user.email="you@example.com" -c user.name="setup" commit -q -m "feat: weekly weekend-magazine digest" >nul 2>nul
echo  [OK]  committed

echo.
echo ============================================================
echo  GitHub
echo ============================================================
echo.
set /p GHUSER="  GitHub username: "
if "!GHUSER!"=="" (
  echo  Skipped.
  pause
  exit /b 0
)

set /p REPONAME="  Repository name [life-weekend-digest]: "
if "!REPONAME!"=="" set REPONAME=life-weekend-digest

git remote remove origin >nul 2>nul
git remote add origin "https://github.com/!GHUSER!/!REPONAME!.git"

echo.
echo  Checking whether the repository exists ...
git ls-remote --heads origin >nul 2>nul
if errorlevel 1 (
  echo.
  echo  ------------------------------------------------------------
  echo   The repository does not exist yet.
  echo  ------------------------------------------------------------
  echo   GitHub cannot create it from here, and pushing to a
  echo   missing repository always fails. Create it first:
  echo.
  echo     1. Open  https://github.com/new
  echo     2. Name: !REPONAME!
  echo     3. Private  ^(or Public if you prefer^)
  echo     4. Do NOT tick "Add a README" - this folder has one
  echo     5. Create repository
  echo.
  echo   Then run this file again. It will skip this step.
  echo ------------------------------------------------------------
  echo.
  pause
  exit /b 1
)
echo  [OK]  repository found

echo.
echo  Pushing ...
git push -u origin main
if errorlevel 1 (
  echo.
  echo  ------------------------------------------------------------
  echo   The repository already has commit history.
  echo  ------------------------------------------------------------
  echo   This folder is a fresh copy, so the correct action is
  echo   to replace the remote history with it.
  echo.
  echo   Replaced: old commits.  Kept: every file here.
  echo.
  set /p OVERWRITE="  Overwrite the remote? [y/N]: "
  if /i "!OVERWRITE!"=="y" (
    git fetch origin main --quiet 2>nul
    git push --force -u origin main
    if errorlevel 1 (
      echo.
      echo  [STOP] Force push failed.
      echo         Usually credentials: use a Personal Access Token,
      echo         not your password.  github.com/settings/tokens
      echo.
      pause
      exit /b 1
    )
  ) else (
    echo.
    echo  Cancelled. The remote was not changed.
    echo.
    pause
    exit /b 1
  )
)

echo.
echo ============================================================
echo  Done
echo ============================================================
echo.
echo   https://github.com/!GHUSER!/!REPONAME!
echo.
echo  Next: 3 secrets
echo    Settings ^> Secrets and variables ^> Actions
echo.
echo      MAIL_ID     Gmail address
echo      MAIL_PASS   Gmail app password (16 chars)
echo      MAIL_TO     where to receive it
echo.
echo  Then: Actions tab ^> "LIFE ^& Weekend Digest" ^> Run workflow
echo        leave dry_run on for the first run.
echo.
pause
endlocal
