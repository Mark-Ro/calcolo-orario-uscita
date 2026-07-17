param(
    [string]$PythonExe = "python",
    [string]$OutputDirectory = (Join-Path $PSScriptRoot "dist")
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command $PythonExe -ErrorAction SilentlyContinue)) {
    throw "Python non trovato. Specificare il percorso con -PythonExe."
}

Push-Location $PSScriptRoot

try {
    & $PythonExe -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) {
        throw "I test non sono stati superati."
    }

    & $PythonExe -m PyInstaller --version *> $null
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller non è installato. Eseguire: python -m pip install pyinstaller"
    }

    $buildDirectory = Join-Path $PSScriptRoot "build"
    $workDirectory = Join-Path $buildDirectory "pyinstaller"
    $specDirectory = Join-Path $buildDirectory "spec"

    New-Item -ItemType Directory -Force -Path $OutputDirectory, $workDirectory, $specDirectory | Out-Null

    & $PythonExe -m PyInstaller `
        --noconfirm `
        --clean `
        --onefile `
        --noconsole `
        --name "CalcoloUscita" `
        --distpath $OutputDirectory `
        --workpath $workDirectory `
        --specpath $specDirectory `
        (Join-Path $PSScriptRoot "calcolo_uscita.py")

    if ($LASTEXITCODE -ne 0) {
        throw "Creazione dell'eseguibile non riuscita."
    }

    Write-Host "Eseguibile creato in: $(Join-Path $OutputDirectory 'CalcoloUscita.exe')"
}
finally {
    Pop-Location
}
