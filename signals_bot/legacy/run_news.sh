#!/bin/zsh
cd "$(dirname "$0")" || exit 1
.venv/bin/python news_watch.py >> logs/news.log 2>&1
