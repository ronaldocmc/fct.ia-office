#!/usr/bin/env bash
# Explicit administrator operation, only against a fresh isolated environment.
set -euo pipefail
umask 027
if [[ $# != 1 || "$1" != /* || -e "$1" || -L "$1" ]]; then
  echo "Usage: bash fctia/deploy/prepare_brain_venv.sh /absolute/new/venv" >&2
  exit 2
fi
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
python3 -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ required"'
python3 -m venv "$1"
"$1/bin/python" -m pip install -r "$root/fctia/persistence/requirements-embeddings.txt" -r "$root/fctia/security/requirements.txt"
"$1/bin/python" -m pip check
"$1/bin/python" -c 'import psycopg, alembic, jwt, sentence_transformers, huggingface_hub'
"$1/bin/python" -m pip freeze > "$1/fctia-installed-dependencies.txt"
echo "Environment prepared; no services started. Review resolved dependency versions before promotion."
