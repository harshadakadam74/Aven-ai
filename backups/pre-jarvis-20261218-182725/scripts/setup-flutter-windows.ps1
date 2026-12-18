# Configure the existing Flutter app for Windows while preserving Android support.
$root = Split-Path -Parent $PSScriptRoot
$flutterProject = Join-Path $root "apps\android"
$flutterExecutable = $null

function Find-FlutterExecutable {
    $command = Get-Command flutter -ErrorAction SilentlyContinue
    if ($command) {
        if ($command.Source) { return $command.Source }
        if ($command.Path) { return $command.Path }
    }

    $candidates = @(
        $(if ($env:FLUTTER_ROOT) { Join-Path $env:FLUTTER_ROOT "bin\flutter.bat" }),
        "$env:LOCALAPPDATA\flutter\bin\flutter.bat",
        "$env:USERPROFILE\flutter\bin\flutter.bat",
        "$env:USERPROFILE\scoop\apps\flutter\current\bin\flutter.bat",
        "C:\src\flutter\bin\flutter.bat",
        "C:\flutter\bin\flutter.bat"
    )

    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path $candidate)) {
            return (Resolve-Path $candidate).Path
        }
    }
    return $null
}

$flutterExecutable = Find-FlutterExecutable
if (-not $flutterExecutable) {
    throw @"
Flutter is not installed or is not discoverable.
Install Flutter for Windows, add '<Flutter>\bin' to your user PATH, and reopen PowerShell.
Recommended:
  winget install --id Google.Flutter -e

Then verify:
  flutter --version
  flutter doctor -v
"@
}

$flutterBin = Split-Path -Parent $flutterExecutable
$env:Path = "$flutterBin;$env:Path"

Set-Location $flutterProject
& $flutterExecutable create --platforms=windows .
if ($LASTEXITCODE -ne 0) { throw "Flutter could not configure the Windows target." }

& $flutterExecutable pub get
if ($LASTEXITCODE -ne 0) { throw "Flutter could not resolve project dependencies." }

Write-Host "Flutter Windows target configured in $flutterProject"
Write-Host "Run: cd `"$flutterProject`"; flutter run -d windows"
