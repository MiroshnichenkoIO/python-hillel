# Відновлення курсу на новому комп'ютері (після git clone або розпакування архіву).
#   powershell -ExecutionPolicy Bypass -File D:\PY\tools\restore_course.ps1
#   ... -Force     - перестворити оточення, які вже є
#   ... -Only Урок 33   - лише оточення, у шляху яких є цей текст
# Потрібен Python 3.12 (python.org, з галочкою py launcher). Для уроку 32 бажано ще 3.11.
param(
    [switch]$Force,
    [string]$Only = ''
)
$ErrorActionPreference = 'Continue'
$root = Split-Path $PSScriptRoot -Parent
$snapshots = Join-Path $PSScriptRoot 'venvs'
$manifest = Get-Content (Join-Path $snapshots 'manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json

function Get-PythonCommand([string]$version) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py "-$version" -c "pass" 2>$null
        if ($LASTEXITCODE -eq 0) { return @('py', "-$version") }
        & py -3.12 -c "pass" 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Warning "Python $version не знайдено, беру 3.12"
            return @('py', '-3.12')
        }
    }
    if (Get-Command python -ErrorAction SilentlyContinue) { return @('python') }
    throw "Python не знайдено. Встановіть Python 3.12 з python.org (з py launcher)."
}

$report = @()
foreach ($item in $manifest) {
    if ($Only -and $item.venv -notlike "*$Only*") { continue }
    $venv = Join-Path $root ($item.venv -replace '/', '\')
    $parent = Split-Path $venv -Parent
    if (-not (Test-Path $parent)) {
        $report += "пропущено (немає папки проєкту): $($item.venv)"
        continue
    }
    if ((Test-Path $venv) -and -not $Force) {
        $report += "вже є: $($item.venv)"
        continue
    }
    if (Test-Path $venv) { Remove-Item $venv -Recurse -Force }
    Write-Host "== $($item.venv) (Python $($item.python), $($item.count) пак.)" -ForegroundColor Cyan
    $cmd = Get-PythonCommand $item.python
    $exe = $cmd[0]
    $venvArgs = @($cmd | Select-Object -Skip 1) + @('-m', 'venv', $venv)
    & $exe @venvArgs
    if ($LASTEXITCODE) { $report += "ПОМИЛКА venv: $($item.venv)"; continue }
    $pip = Join-Path $venv 'Scripts\python.exe'
    & $pip -m pip install --upgrade pip --quiet
    $requirements = Join-Path $snapshots $item.packages
    if ($item.count -gt 0) {
        & $pip -m pip install -r $requirements --quiet
        if ($LASTEXITCODE) { $report += "ПОМИЛКА pip: $($item.venv) (див. вивід вище)"; continue }
    }
    $report += "створено: $($item.venv)"
}

$extra = Join-Path (Split-Path $root -Parent) 'extra'
if (Test-Path $extra) {
    $report += "поруч є папка extra (додаткові файли з архіву): $extra"
}

Write-Host "`n== Підсумок" -ForegroundColor Green
$report | ForEach-Object { Write-Host "  $_" }
Write-Host @"

Далі вручну:
  1. Файли .env: розпакуйте PY_secrets_*.7z у папку курсу або створіть їх з .env.example.
  2. Файли *.dpapi з ~/.ssh не переносяться (прив'язані до Windows-облікового запису):
     за потреби створіть заново командою Read-Host ... | ConvertFrom-SecureString.
  3. Docker-проєкти: docker compose up -d, потім migrate і seed_* у контейнері.
  4. Якщо курс розпаковано з архіву: git fetch --all, щоб підтягнути свіжі гілки з GitHub.
"@
