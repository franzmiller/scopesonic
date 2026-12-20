#!/usr/bin/env bash
# Runs scopesonic on Linux. The first run sets up a Python environment in this folder
# (nothing is installed anywhere else) and downloads the libraries; later runs just
# start scopesonic. Run it again after updating: it rechecks the libraries by itself.
set -eu
cd "$(dirname "$(readlink -f "$0")")"

venv=.venv-linux
stamp="$venv/requirements.sha256"
wanted="$(sha256sum requirements.txt | cut -d' ' -f1)"

fail() {
    echo "scopesonic: $*" >&2
    exit 1
}

if [ ! -x "$venv/bin/python" ]; then
    command -v python3 >/dev/null 2>&1 || fail "Python 3.11 or newer is needed, and python3 wasn't found."
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' ||
        fail "Python 3.11 or newer is needed, but $(python3 --version 2>&1) was found."
    echo "[1/2] Creating the Python environment in $PWD/$venv ..."
    python3 -m venv "$venv" || {
        rm -rf "$venv"
        fail "could not create the Python environment. On Debian, Ubuntu and Kali, run: sudo apt install python3-venv"
    }
fi

if [ "$(cat "$stamp" 2>/dev/null || true)" != "$wanted" ]; then
    echo "[2/2] Downloading libraries: about 300 MB, and about 800 MB on disk. This needs internet"
    echo "      and can take several minutes on a slow connection ..."
    "$venv/bin/python" -m pip install -r requirements.txt ||
        fail "the libraries could not be installed. See the error above."
    echo "$wanted" >"$stamp"
fi

exec "$venv/bin/python" -m scopesonic "$@"
