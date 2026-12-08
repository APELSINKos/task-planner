$ErrorActionPreference = "Stop"

# Read defaults from .env into local variables without mutating the caller shell environment
$dotenv = @{}
if (Test-Path -LiteralPath ".env" -PathType Leaf) {
    Get-Content -LiteralPath ".env" | ForEach-Object {
        if ($_ -match '^\s*(POSTGRES_USER|POSTGRES_DB)\s*=\s*(.+?)\s*$') {
            $dotenv[$Matches[1]] = $Matches[2].Trim('"', "'")
        }
    }
}

$dbUser = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } elseif ($dotenv.ContainsKey("POSTGRES_USER")) { $dotenv["POSTGRES_USER"] } else { "taskuser" }
$dbName = if ($env:POSTGRES_DB) { $env:POSTGRES_DB } elseif ($dotenv.ContainsKey("POSTGRES_DB")) { $dotenv["POSTGRES_DB"] } else { "taskplanner" }

$identPattern = '^[A-Za-z_][A-Za-z0-9_-]{0,62}$'
if ($dbUser -notmatch $identPattern) {
    throw "Invalid PostgreSQL user identifier: $dbUser"
}
if ($dbName -notmatch $identPattern) {
    throw "Invalid PostgreSQL database identifier: $dbName"
}

New-Item -ItemType Directory -Force -Path "backups" | Out-Null
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss_fff"
$outName = "${dbName}_${timestamp}_${PID}.sql"
$outFile = Join-Path (Resolve-Path -LiteralPath "backups").Path $outName
$tmpFile = "${outFile}.tmp"

$prevEncoding = [Console]::OutputEncoding
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
try {
    $dumpLines = & docker compose exec -T db pg_dump --clean --if-exists -U $dbUser -d $dbName
    if ($LASTEXITCODE -ne 0) {
        throw "pg_dump failed with exit code $LASTEXITCODE"
    }
    $utf8NoBom = [System.Text.UTF8Encoding]::new($false)
    [System.IO.File]::WriteAllText($tmpFile, ($dumpLines -join "`n") + "`n", $utf8NoBom)
    Move-Item -LiteralPath $tmpFile -Destination $outFile -Force
} finally {
    if (Test-Path -LiteralPath $tmpFile) { Remove-Item -LiteralPath $tmpFile -Force -ErrorAction SilentlyContinue }
    [Console]::OutputEncoding = $prevEncoding
}

Write-Output "Backup saved to backups/$outName"
