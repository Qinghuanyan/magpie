# Sync this fork with yetone/magpie while keeping local changes on a branch.
#   main        = a pure mirror of upstream/main (never commit here)
#   xh/changes  = your own work, rebased on top of main
# Usage: pwsh -File tools/sync-fork.ps1 [-Branch xh/changes] [-NoPush]
[CmdletBinding()]
param(
  [string]$Branch = 'xh/changes',
  [switch]$NoPush
)

$ErrorActionPreference = 'Stop'
function Say($m) { Write-Host "[sync] $m" -ForegroundColor Cyan }
function Die($m) { Write-Host "[sync] $m" -ForegroundColor Red; exit 1 }

git rev-parse --git-dir > $null
$cur = (git rev-parse --abbrev-ref HEAD).Trim()
Say "current branch: $cur"

Say 'fetching upstream + origin'
git fetch upstream --tags --prune
git fetch origin --prune
if ($LASTEXITCODE -ne 0) { Die 'fetch failed' }

$behind = [int](git rev-list --count "main..upstream/main")
Say "main is $behind commit(s) behind upstream/main"
if ($behind -gt 0) {
  git switch main
  git merge --ff-only upstream/main
  if ($LASTEXITCODE -ne 0) { Die 'main has local commits - move them to a branch first' }
  if (-not $NoPush) { git push origin main }
}

git switch $Branch
if ($LASTEXITCODE -ne 0) { Die "branch $Branch not found" }
Say "rebasing $Branch onto main"
git rebase main
if ($LASTEXITCODE -ne 0) {
  Say 'rebase stopped on conflicts - resolve, then: git add -A; git rebase --continue'
  git status -sb
  exit 2
}
if (-not $NoPush) { git push --force-with-lease origin $Branch }

Say '--- result ---'
git log --oneline -3
Say "done: main=$(git rev-parse --short main) $Branch=$(git rev-parse --short HEAD)"
if ($cur -ne $Branch) { Say "note: you started on $cur" }
