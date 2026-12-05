@echo off

if exist ".venv\" (
    call .venv\Scripts\activate.bat
) else (
    python -m venv .venv
    call .venv\Scripts\activate.bat
    pip install pywebview lxml pyinstaller
)

echo Select UI modes:
echo [1] GUI
echo [2] CLI
echo [3] Exit

choice /c 123 /n /m "Enter your choice (1-3): "
if errorlevel 3 goto GETOUT
if errorlevel 2 goto CLIMode
if errorlevel 1 goto GUIMode

:CLIMode
echo Run in CLI mode
python src\Main.py

:GUIMode
echo Run in GUI mode
python src\gui.py

:GETOUT
echo Close the window
exit