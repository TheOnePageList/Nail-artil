#!/bin/bash
# ============================================================
#  BUILD THE SITE — double-click this file (Mac)
#  It runs:  python3 build.py  then opens the finished site.
#  This file MUST stay in the same folder as build.py + config.json
#  First time only: right-click it > Open (Mac asks once),
#  or run:  chmod +x build.command  in Terminal.
# ============================================================
cd "$(dirname "$0")"

echo ""
echo " Building your site from config.json..."
echo ""

if ! command -v python3 >/dev/null 2>&1; then
  echo "------------------------------------------------------------"
  echo " Python 3 was not found."
  echo " Install it from python.org, or run:  xcode-select --install"
  echo " then double-click this file again."
  echo "------------------------------------------------------------"
  echo ""
  read -p "Press Enter to close..."
  exit 1
fi

python3 build.py
if [ $? -ne 0 ]; then
  echo ""
  echo " Build failed — see the message above."
  echo ""
  read -p "Press Enter to close..."
  exit 1
fi

echo ""
echo " Done! Opening index.html..."
echo ""
open "index.html"
