#!/usr/bin/env bash
# Runs npm from the nvm-managed Node 22, not the Windows shim that WSL inherits on PATH.
set -euo pipefail

export NVM_DIR="$HOME/.nvm"
# shellcheck disable=SC1091
. "$NVM_DIR/nvm.sh"
nvm use --silent 22

cd "$(dirname "${BASH_SOURCE[0]}")"
exec npm "$@"
