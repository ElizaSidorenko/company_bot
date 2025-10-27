#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

# 1) активируем виртуалку
if [ -f .venv/bin/activate ]; then
  source .venv/bin/activate
else
  # если окружения нет — создадим и поставим зависимости
  python3 -m venv .venv
  source .venv/bin/activate
  python3 -m pip install --upgrade pip
  python3 -m pip install -r requirements.txt
fi

# 2) подхватываем переменные
set -a; source .env; set +a

# 3) стартуем бота (лог — в bot.out)
python3 bot.py >> bot.out 2>&1
