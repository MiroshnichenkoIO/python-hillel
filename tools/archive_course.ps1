# Архів курсу для переносу на інший комп'ютер.
#   powershell -ExecutionPolicy Bypass -File D:\PY\tools\archive_course.ps1
#   ... -Destination E:\        - куди покласти архів (за замовчуванням Робочий стіл)
#   ... -Extra <папка>          - додаткова папка, ляже в архів як extra/
#   ... -WithSecrets            - окремо зашифрований 7z з .env-файлами (потрібен 7-Zip)
param(
    [string]$Destination = [Environment]::GetFolderPath('Desktop'),
    [string]$Extra = '',
    [switch]$WithSecrets
)
$ErrorActionPreference = 'Continue'
if (-not (Test-Path $Destination -PathType Container)) {
    $drives = (Get-PSDrive -PSProvider FileSystem | ForEach-Object { "$($_.Name):\" }) -join ', '
    Write-Host "Папки '$Destination' немає. Доступні диски: $drives" -ForegroundColor Red
    exit 1
}
if ($Extra -and -not (Test-Path $Extra -PathType Container)) {
    Write-Host "Папки -Extra '$Extra' немає" -ForegroundColor Red
    exit 1
}
$root = Split-Path $PSScriptRoot -Parent
$stamp = Get-Date -Format 'yyyy-MM-dd'
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }

Write-Host "== Перевірка git" -ForegroundColor Cyan
$dirty = (git -C $root status --porcelain | Measure-Object).Count
$ahead = (git -C $root log '@{u}..HEAD' --oneline 2>$null | Measure-Object).Count
if ($dirty -or $ahead) {
    Write-Warning "Незакомічено файлів: $dirty, незапушено комітів: $ahead. Архів буде повний, але GitHub відстає."
} else {
    Write-Host "Усе закомічено і запушено."
}

Write-Host "== Знімки віртуальних оточень" -ForegroundColor Cyan
& $python -X utf8 (Join-Path $PSScriptRoot 'venv_snapshot.py')

Write-Host "== Архів" -ForegroundColor Cyan
$zip = Join-Path $Destination "PY_course_$stamp.zip"
& $python -X utf8 (Join-Path $PSScriptRoot 'archive_course.py') $zip $Extra
if ($LASTEXITCODE) { throw "Архів не створено" }

if ($WithSecrets) {
    $sevenZip = @('C:\Program Files\7-Zip\7z.exe', 'C:\Program Files (x86)\7-Zip\7z.exe') |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $sevenZip) {
        Write-Warning "7-Zip не знайдено: .env-файли не запаковано. Вдома створіть їх заново з .env.example."
    } else {
        $list = Join-Path $env:TEMP "py_secrets_$stamp.txt"
        & $python -X utf8 -c "import sys; sys.path.insert(0, r'$PSScriptRoot'); import archive_course as a; open(sys.argv[1], 'w', encoding='utf-8').write('\n'.join(a.walk(a.ROOT)[1]) + '\n')" $list
        $secrets = Join-Path $Destination "PY_secrets_$stamp.7z"
        Write-Host "7-Zip зараз спитає пароль (двічі). Не записуйте його поруч з архівом." -ForegroundColor Yellow
        Push-Location $root
        try { & $sevenZip a -t7z -mhe=on -p -scsUTF-8 $secrets "@$list" | Out-Null }
        finally { Pop-Location; Remove-Item $list -Force }
        if ($LASTEXITCODE) { throw "7-Zip завершився з помилкою" }
        Write-Host "Секрети: $secrets"
    }
}
Write-Host "Готово. Перенесіть архів на інший комп'ютер і запустіть там tools\restore_course.ps1" -ForegroundColor Green
