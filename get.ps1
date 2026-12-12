# One-command install of the reel-edit kit on Windows (PowerShell):
#   powershell -ExecutionPolicy Bypass -c "irm https://raw.githubusercontent.com/Nirjal060/reel-edit-kit/main/get.ps1 | iex"
# From the unzipped kit: double-click install.cmd (it runs this file, using the kit.enc next to it).
# The kit is password-locked: a pop-up asks for the kit password once. Then pop-ups ask Yes / Not now for each tool.
# Everything goes into your own user folders: no admin rights needed.
$ErrorActionPreference = 'Stop'
$Repo = 'Nirjal060/reel-edit-kit'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Add-Type -AssemblyName System.Windows.Forms

function Refresh-Path {
  $m = [Environment]::GetEnvironmentVariable('Path', 'Machine'); $u = [Environment]::GetEnvironmentVariable('Path', 'User')
  $env:Path = ($m, $u | Where-Object { $_ }) -join ';'
}

function Find-Python {
  # The Microsoft Store "python" stub opens the Store and prints nothing, so every candidate is tested.
  foreach ($c in @(@('py', '-3'), @('python'), @('python3'))) {
    try {
      $exe = $c[0]; $rest = @($c | Select-Object -Skip 1)
      $ok = & $exe @rest -c "import sys; print(sys.version_info >= (3, 9))" 2>$null
      if ($ok -eq 'True') { return , $c }
    } catch {}
  }
  return $null
}

$py = Find-Python
if (-not $py) {
  $a = [System.Windows.Forms.MessageBox]::Show(
    "The reel-edit kit needs Python 3 (free, from python.org). Install it now, for your user only (about 30 MB, no admin needed)?",
    'reel-edit kit: Python', 'YesNo', 'Question')
  if ($a -ne 'Yes') { Write-Host 'Python is needed. Install it from https://www.python.org/downloads/ and run this again.'; exit 1 }
  if (Get-Command winget -ErrorAction SilentlyContinue) {
    Write-Host 'Installing Python 3.12 with winget ...'
    winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Host
  }
  Refresh-Path; $py = Find-Python
  if (-not $py) {
    $arch = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'arm64' } else { 'amd64' }
    $ver = '3.12.8'; $exeFile = Join-Path $env:TEMP "python-$ver-$arch.exe"
    Write-Host "Downloading Python $ver from python.org ..."
    Invoke-WebRequest "https://www.python.org/ftp/python/$ver/python-$ver-$arch.exe" -OutFile $exeFile -UseBasicParsing
    $sig = Get-AuthenticodeSignature $exeFile
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') { throw 'The Python installer is not signed by the Python Software Foundation: stopped.' }
    Start-Process $exeFile -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'Include_launcher=1' -Wait
    Remove-Item $exeFile -ErrorAction SilentlyContinue
    Refresh-Path; $py = Find-Python
  }
  if (-not $py) { Write-Host 'Python did not install. Install it from https://www.python.org/downloads/ (tick "Add to PATH") and run this again.'; exit 1 }
}

$here = $PSScriptRoot
$pyExe = $py[0]; $pyArgs = @($py | Select-Object -Skip 1)
if ($here -and (Test-Path (Join-Path $here 'kit.enc'))) {          # from the unzipped kit
  & $pyExe @pyArgs (Join-Path $here 'unlock.py') install --file (Join-Path $here 'kit.enc') @args
} else {                                                          # from GitHub
  $tmp = Join-Path $env:TEMP ("reel-edit-kit-" + [guid]::NewGuid())
  New-Item -ItemType Directory $tmp | Out-Null
  try {
    Write-Host "Downloading reel-edit kit from github.com/$Repo ..."
    foreach ($f in 'unlock.py', 'popup.py') {
      Invoke-WebRequest "https://raw.githubusercontent.com/$Repo/main/$f" -OutFile (Join-Path $tmp $f) -UseBasicParsing
    }
    & $pyExe @pyArgs (Join-Path $tmp 'unlock.py') install @args
  } finally { Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue }
}
exit $LASTEXITCODE
