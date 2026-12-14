# Connecte GMEP GS a PostgreSQL (base GMEP_GS, port 5432) et cree les tables.
#
# Usage, depuis la racine du projet GMEP_GS :
#   powershell -ExecutionPolicy Bypass -File .\scripts\setup_postgres.ps1
#   powershell -ExecutionPolicy Bypass -File .\scripts\setup_postgres.ps1 -ImportSqlite
#
# -ImportSqlite copie aussi les donnees existantes de backend\backend\db.sqlite3
# (utilisateurs, societes, journal d'activite...) vers PostgreSQL.

param([switch]$ImportSqlite)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

if (-not (Test-Path ".env")) {
    throw "Fichier .env introuvable a la racine du projet."
}
if (Select-String -Path ".env" -Pattern "METTEZ_ICI_LE_MOT_DE_PASSE_POSTGRES" -Quiet) {
    throw "Renseignez DJANGO_DB_PASSWORD dans le fichier .env avant de lancer ce script."
}

Write-Host "`n[1/4] Test de connexion a PostgreSQL..." -ForegroundColor Cyan
& $py backend\manage.py shell -c "from django.db import connection as c; c.ensure_connection(); print('OK : connecte a', c.settings_dict['NAME'], 'sur', c.settings_dict['HOST'] + ':' + str(c.settings_dict['PORT']))"
if ($LASTEXITCODE) {
    throw "Connexion impossible : verifiez le mot de passe dans .env, le port 5432 et que le service PostgreSQL est demarre."
}

Write-Host "`n[2/4] Creation des tables (migrate)..." -ForegroundColor Cyan
& $py backend\manage.py migrate
if ($LASTEXITCODE) { throw "Echec des migrations." }

if ($ImportSqlite) {
    Write-Host "`n[3/4] Import des donnees SQLite vers PostgreSQL..." -ForegroundColor Cyan
    & $py backend\manage.py shell -c "import sys; from django.contrib.auth.models import User; sys.exit(1 if User.objects.exists() else 0)"
    if ($LASTEXITCODE) {
        throw "La base PostgreSQL contient deja des utilisateurs : import annule pour eviter les doublons."
    }

    $dump = Join-Path $env:TEMP "gmep_gs_sqlite_dump.json"
    $env:DJANGO_DB_ENGINE = "django.db.backends.sqlite3"
    $env:DJANGO_DB_NAME = (Join-Path $root "backend\backend\db.sqlite3")
    try {
        & $py backend\manage.py dumpdata --natural-foreign --natural-primary `
            -e contenttypes -e auth.permission -e admin.logentry -e sessions -e token_blacklist `
            --indent 1 -o $dump
        if ($LASTEXITCODE) { throw "Echec de l'export SQLite." }
    }
    finally {
        Remove-Item Env:DJANGO_DB_ENGINE, Env:DJANGO_DB_NAME -ErrorAction SilentlyContinue
    }

    & $py backend\manage.py loaddata $dump
    if ($LASTEXITCODE) { throw "Echec de l'import dans PostgreSQL." }
}
else {
    Write-Host "`n[3/4] Import SQLite ignore (ajoutez -ImportSqlite pour copier les donnees existantes)." -ForegroundColor DarkGray
}

Write-Host "`n[4/4] Verification Django..." -ForegroundColor Cyan
& $py backend\manage.py check
if ($LASTEXITCODE) { throw "Le controle Django a signale des erreurs." }

Write-Host "`nTermine. Lancez le serveur avec :  $py backend\manage.py runserver" -ForegroundColor Green
