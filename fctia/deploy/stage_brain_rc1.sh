#!/usr/bin/env bash
# Run as an unprivileged staging operator after reviewing the exact source commit.
set -euo pipefail
umask 027
if [[ $# != 3 ]]; then
  echo "Usage: bash fctia/deploy/stage_brain_rc1.sh CODE_SHA MODEL_SHA /absolute/new/staging-directory" >&2
  exit 2
fi
code="$1"
model="$2"
dest="$3"
[[ "$code" =~ ^[0-9a-f]{40}$ && "$model" =~ ^[0-9a-f]{40}$ ]] || { echo "Full reviewed SHAs required" >&2; exit 2; }
[[ "$EUID" != 0 && "$dest" == /* && ! -e "$dest" && ! -L "$dest" && -d "$(dirname "$dest")" ]] || { echo "New absolute staging directory and unprivileged operator required" >&2; exit 2; }
root="$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"
[[ "$(git -C "$root" rev-parse HEAD)" == "$code" ]] || { echo "Checkout does not match reviewed SHA" >&2; exit 2; }
[[ -z "$(git -C "$root" status --porcelain --untracked-files=all)" ]] || { echo "Clean checkout required" >&2; exit 2; }
mkdir -m 750 -- "$dest"
dest="$(cd "$dest" && pwd -P)"
mkdir -- "$dest/release"
git -C "$root" archive "$code" fctia | tar -x -C "$dest/release"
printf 'source_revision=%s\nmodel_revision=%s\nstate=preparing\n' "$code" "$model" > "$dest/staging-status.txt"
cd "$dest/release"
bash fctia/deploy/prepare_brain_venv.sh "$dest/venv"
"$dest/venv/bin/python" -m fctia.deploy.prepare_embeddings --revision "$model" --destination "$dest/model"
"$dest/venv/bin/python" -c 'import sys; from fctia.brain.model_integrity import verify_model; print(verify_model(sys.argv[1],sys.argv[2]))' "$dest/model" "$model"
sha256sum "$dest/model/fctia-manifest.json" "$dest/venv/fctia-installed-dependencies.txt" > "$dest/staging-checksums.txt"
printf 'source_revision=%s\nmodel_revision=%s\nstate=staged_not_authorized\n' "$code" "$model" > "$dest/staging-status.txt"
echo "Staging prepared. No database changes, credentials, services or timers activated."
echo "Do not relocate the virtual environment. Review dependencies, permissions and evidence before promotion."
