# Przygotowuje środowisko i uruchamia cały projekt.
# Dodatkowe argumenty trafiają do programu, np. .\uruchom.ps1 --skala 0.05
$env:PYTHONUTF8 = '1'

$envFile = Join-Path $PSScriptRoot '.env'
if (-not (Test-Path -LiteralPath $envFile)) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '.env.example') -Destination $envFile
    Write-Host 'Utworzono plik .env. Wpisz w nim hasło do PostgreSQL (DB_PASSWORD) i uruchom skrypt jeszcze raz.'
    exit 1
}

$venv = Join-Path $PSScriptRoot '.venv'
$python = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    $found = $null
    foreach ($candidate in 'py', 'python') {
        if (-not (Get-Command $candidate -ErrorAction SilentlyContinue)) { continue }
        & $candidate -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>$null
        if ($LASTEXITCODE -eq 0) { $found = $candidate; break }
    }
    if (-not $found) {
        Write-Host 'Nie znaleziono Pythona 3.11 lub nowszego. Można go pobrać ze strony https://www.python.org/downloads/'
        exit 1
    }
    Write-Host 'Tworzenie środowiska .venv'
    & $found -m venv $venv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host 'Instalacja pakietów, za pierwszym razem trwa to kilka minut'
& $python -m pip install --quiet --disable-pip-version-check -e $PSScriptRoot
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Program najpierw łączy się z bazą. Gdy baza nie odpowiada, wypisuje przyczynę i kończy pracę.
& $python -m kawiarnie wszystko @args
exit $LASTEXITCODE
