@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe tools\import_notes.py
if errorlevel 1 goto end
echo Review data\review.md and data\preview.json before updating.
choice /M "Update local FitLog"
if errorlevel 2 goto end
.venv\Scripts\python.exe tools\import_notes.py --apply
:end
pause

