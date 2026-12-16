#!/usr/bin/env bash
# Scheduled hero image sync (run from cron on the deploy host).
#
# Hero metadata reaches the database through the fetch_heros_data Prefect deployment,
# but portraits and icons are static files baked into the frontend image at build time.
# This downloads the images of any hero that has none yet and, only when new files
# appeared, commits them and pushes to main so the normal CI deploy rebuilds the frontend.
#
# It refuses to run unless the checkout is on main, level with origin/main, and has no
# uncommitted changes to tracked files: the push triggers a deploy that builds this
# working tree, so an unattended run must never ship someone's unfinished work.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGES_PATH="frontend/public/images/heroes"

log() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }

cd "$REPO_DIR"

# One run at a time.
exec 9>"$REPO_DIR/.git/sync_hero_images.lock"
if ! flock -n 9; then
    log "Another sync is still running; skipping."
    exit 0
fi

# cron starts with a bare PATH, where `node` can resolve to an old system package that
# cannot run the sync script. Prefer the nvm-managed node whenever nvm is installed.
if [ -s "${NVM_DIR:-$HOME/.nvm}/nvm.sh" ]; then
    # shellcheck disable=SC1091
    . "${NVM_DIR:-$HOME/.nvm}/nvm.sh" >/dev/null
fi
if ! command -v npm >/dev/null 2>&1; then
    log "ERROR: npm not found."
    exit 1
fi

branch="$(git rev-parse --abbrev-ref HEAD)"
if [ "$branch" != "main" ]; then
    log "Checkout is on '$branch', not main; skipping."
    exit 0
fi
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    log "Tracked files have uncommitted changes; skipping."
    exit 0
fi
git fetch --quiet origin main
if [ "$(git rev-parse HEAD)" != "$(git rev-parse origin/main)" ]; then
    log "Local main differs from origin/main; skipping."
    exit 0
fi

# Existing files are left alone; only heroes without an image are downloaded.
(cd frontend && npm run --silent sync:images)

if [ -z "$(git status --porcelain -- "$IMAGES_PATH")" ]; then
    log "No new hero images."
    exit 0
fi

git add -- "$IMAGES_PATH"
new_files="$(git diff --cached --name-only -- "$IMAGES_PATH" | wc -l)"
git commit --quiet -m "chore(frontend): add images for newly released heroes" -- "$IMAGES_PATH"
git push --quiet origin main
log "Committed and pushed $new_files new hero image file(s); CI will redeploy the frontend."
