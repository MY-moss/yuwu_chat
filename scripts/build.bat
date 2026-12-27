@echo off
setlocal
cd /d "%~dp0.."
rem Build beside the sources. Never clean an existing release or copy live runtime data.
if exist "dist\tavern-windows" (
    echo Output exists: move dist\tavern-windows first.
    exit /b 1
)
python -m PyInstaller --version >nul 2>&1 || (echo Install PyInstaller in your build environment first. & exit /b 1)
python -m PyInstaller --name tavern --onefile --noconfirm --distpath "build\exe" --workpath "build\pyinstaller" --specpath "build" --hidden-import=flask_sqlalchemy --hidden-import=flask_login "src\backend\app.py" || exit /b 1
python scripts\package_release.py --stage-assets "dist\tavern-windows" || exit /b 1
copy /Y "build\exe\tavern.exe" "dist\tavern-windows\tavern.exe" >nul || exit /b 1
echo Built dist\tavern-windows\tavern.exe
