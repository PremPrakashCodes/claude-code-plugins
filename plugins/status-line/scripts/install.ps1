# Install the status-line HUD runtime on Windows and print the statusLine command.
#
# Strategy: uv -> python venv + pip -> system python (no install).
# The venv is created in a stable location so plugin updates don't wipe it.
#
# Usage:  install.ps1 [-PluginSrc <path>]
# Output (stdout): exactly one line ->  STATUSLINE_CMD=<command string>
# The command is also saved to command.txt next to the venv for `hud.sh wire`.
# Diagnostics go to the error stream.

param(
  [string]$PluginSrc = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
)

$ErrorActionPreference = "Stop"
function Log($m) { [Console]::Error.WriteLine($m) }

$ConfigDir = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME ".claude" }
$StableDir = Join-Path (Join-Path $ConfigDir "plugins") "status-line"
$VenvDir   = Join-Path $StableDir ".venv"
New-Item -ItemType Directory -Force -Path $StableDir | Out-Null

if (-not (Test-Path (Join-Path $PluginSrc "pyproject.toml"))) {
  Log "error: pyproject.toml not found in $PluginSrc"; exit 1
}

$CommandFile = Join-Path $StableDir "command.txt"
function Emit($cmd) {
  [System.IO.File]::WriteAllText($CommandFile, "$cmd`n")  # UTF-8 without a BOM
  Write-Output "STATUSLINE_CMD=$cmd"
}

# Claude Code runs the command in Git Bash, or in PowerShell when Git Bash is
# absent. Forward slashes suit both. Quote only when needed: PowerShell prints a
# bare quoted path instead of running it.
function Format-CommandPath($p) {
  $p = $p -replace '\\', '/'
  if ($p -match '[^A-Za-z0-9_./:~-]') { "`"$p`"" } else { $p }
}

# Run a program and tell whether it succeeded. PowerShell doesn't stop when a program fails, and
# Windows PowerShell 5.1 takes its progress messages for errors unless the preference is Continue.
function Invoke-Program($Program, [string[]]$Arguments) {
  $ErrorActionPreference = "Continue"
  $global:LASTEXITCODE = 1  # stays if the program can't start
  try { & $Program @Arguments 2>&1 | ForEach-Object { Log "$_" } } catch { Log "$_"; return $false }
  return $LASTEXITCODE -eq 0
}

# The status line may be using the old venv, so keep it until the new one works. It is moved
# aside, not built elsewhere, because a venv only works in the folder it was made for.
$OldVenv = "$VenvDir.old"
$VenvPy  = Join-Path (Join-Path $VenvDir "Scripts") "python.exe"
$Exe     = Join-Path (Join-Path $VenvDir "Scripts") "status-line.exe"
function Restore-Venv {
  if (Test-Path $OldVenv) {
    if (Test-Path $VenvDir) { Remove-Item -Recurse -Force $VenvDir }
    Move-Item $OldVenv $VenvDir
  }
}
function Build-Venv([scriptblock]$Install) {
  Restore-Venv  # left over when an earlier run was killed
  if (Test-Path $VenvDir) { Move-Item $VenvDir $OldVenv }
  $ok = $false
  try {
    $ok = (& $Install) -and (Invoke-Program $Exe @("--styles"))
  } finally {  # also when interrupted
    if ($ok) {
      if (Test-Path $OldVenv) { Remove-Item -Recurse -Force $OldVenv }
    } else {
      if (Test-Path $VenvDir) { Remove-Item -Recurse -Force $VenvDir }
      Restore-Venv
    }
  }
  return $ok
}

# --- 1. uv -----------------------------------------------------------------
if (Get-Command uv -ErrorAction SilentlyContinue) {
  Log "==> uv detected; installing into $VenvDir"
  $done = Build-Venv {
    (Invoke-Program "uv" @("venv", $VenvDir)) -and
      (Invoke-Program "uv" @("pip", "install", "--python", $VenvPy, $PluginSrc))
  }
  if ($done) { Log "==> done (uv)"; Emit (Format-CommandPath $Exe); exit 0 }
  Log "warn: uv could not install it; trying Python"
}

# --- 2. python venv + pip --------------------------------------------------
$PY = $null
foreach ($c in @("python", "python3", "py")) {
  # Windows has a "python" that only opens the Microsoft Store, so try it.
  if ((Get-Command $c -ErrorAction SilentlyContinue) -and (Invoke-Program $c @("--version"))) {
    $PY = $c; break
  }
}
if (-not $PY) {
  Log "error: not installed: uv is missing or failed, and no Python works. Install Python 3.8+ or uv."
  Log "An earlier installation, if any, was kept."
  exit 1
}

Log "==> python venv ($PY); installing into $VenvDir"
$done = Build-Venv {
  if (-not (Invoke-Program $PY @("-m", "venv", $VenvDir))) { return $false }
  if (-not (Invoke-Program $VenvPy @("-m", "pip", "install", "--quiet", "--upgrade", "pip"))) {
    Log "warn: pip upgrade skipped"
  }
  Invoke-Program $VenvPy @("-m", "pip", "install", "--quiet", $PluginSrc)
}
if ($done) { Log "==> done (venv + pip)"; Emit (Format-CommandPath $Exe); exit 0 }
Log "warn: pip install failed; falling back to system python"

# --- 3. system python (no install) ----------------------------------------
$script = Join-Path (Join-Path $PluginSrc "src") "statusline.py"
Log "==> using system python (no venv)"
Emit "$PY $(Format-CommandPath $script)"
exit 0
