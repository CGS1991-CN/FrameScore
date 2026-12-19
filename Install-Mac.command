#!/bin/bash
set -u
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
p=""
for py in "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3" "$(command -v python3 || true)" /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if [[ -x "$py" ]] && "$py" -c 'import sys;sys.exit(sys.version_info < (3,9))' 2>/dev/null; then
    p="$py"
    break
  fi
done
if [[ -z "$p" ]]; then
  echo '需要 Python 3.9 或更高版本。请先安装带 pip 的 Python 3.12，或使用现有的 Codex Python。'
  code=1
else
  "$p" -X utf8 install.py "$@"
  code=$?
fi
if [[ -t 0 && $# -eq 0 ]]; then read -r -p '按回车键退出…' reply; fi
exit "$code"
