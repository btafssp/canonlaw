#!/bin/sh
# The work folder is decided only in tools/paths.py and tools/config.sh.
# Fails if a script picks its own (home-dir path, CICF9_WORK, or __file__/..).
cd "$(dirname "$0")" || exit 1
hits=$(grep -nE "scans-work|Path\.home\(\)|~/scans|CICF9_WORK|__file__\)\)?\.resolve\(\)\.parent\.parent|os\.path\.dirname\(os\.path\.dirname\(os\.path\.abspath\(__file__" \
  --exclude=paths.py --exclude=config.sh --exclude=check_paths.sh -- *.py *.sh)
if [ -n "$hits" ]; then
  echo "$hits"
  echo "error: a script above picks its own work folder; use 'from paths import WORK' (Python) or '. \"\$(dirname \"\$0\")/config.sh\"' then \$WORK (shell)" >&2
  exit 1
fi
