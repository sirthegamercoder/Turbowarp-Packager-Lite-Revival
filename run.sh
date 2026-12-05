#!/usr/bin/env sh
set -eu

if [ -d ".venv" ]; then
    source .venv/bin/activate
else
    python3 -m venv .venv
    source .venv/bin/activate
    pip install pywebview lxml pyinstaller
fi

while true; do
    echo "Select UI modes:"
    echo "1) GUI"
    echo "2) CLI"
    echo "3) Exit"
    read -rp "Enter your choice (1-3): " choice

    case "$choice" in 
        1)
            echo "Run in GUI mode"
            python3 src/gui.py
            break
            ;;
        2)
            echo "Run in CLI mode"
            python3 src/Main.py
            break
            ;;
        3)
            echo "Close the window"
            exit 0
            break
            ;;
        *)
            echo "Invaild input. Please enter 1-3"
            echo ""
            ;;
    esac
done