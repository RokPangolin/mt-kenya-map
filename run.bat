@echo off
REM Double-click to download the OpenStreetMap data for the Mt. Kenya map.
cd /d "%~dp0"
echo Downloading map data from OpenStreetMap. This usually takes a few minutes.
echo.
"%USERPROFILE%\miniforge3\Scripts\conda.exe" run --no-capture-output -n gis python "%~dp0get_data.py"
echo.
pause
