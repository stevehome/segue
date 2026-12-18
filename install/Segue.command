#!/bin/bash
# Double-click to set up segue on a Mac (first time) and open it in your browser.
# Each run also updates segue. Needs only an internet connection: it installs uv, which brings its own Python.
SOURCE="${SEGUE_SOURCE:-https://github.com/SophieLucassen/segue/archive/refs/heads/main.zip}"
export PATH="$HOME/.local/bin:$PATH"

stop() {
  echo; echo "Something went wrong (see above)."
  read -r -p "Press Enter to close this window."
  exit 1
}
trap stop ERR
set -eo pipefail

if ! command -v uv >/dev/null; then
  echo "Installing uv (a small tool that installs Python programs)..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi

echo "Installing or updating segue (a minute or two the first time)..."
if ! uv tool install --reinstall-package segue-video "$SOURCE"; then
  command -v segue >/dev/null || stop
  echo "Couldn't check for updates, so using the version you have."
fi

echo; echo "Checking everything segue needs:"
segue doctor

echo; echo "Opening segue in your browser. Close this window to stop it."
segue ui "$@" || [ $? = 130 ] || stop
