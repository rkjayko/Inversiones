#!/bin/zsh
cd "$(dirname "$0")" || exit 1
.venv/bin/python main.py --notify >> logs/daily.log 2>&1
