param(
    [Parameter(Mandatory = $true)]
    [string]$DumpPath,
    [string]$Database = ""
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $DumpPath -PathType Leaf)) {
    throw "Dump file not found: $DumpPath"
}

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
$dbName = if ($Database) { $Database } elseif ($env:POSTGRES_DB) { $env:POSTGRES_DB } elseif ($dotenv.ContainsKey("POSTGRES_DB")) { $dotenv["POSTGRES_DB"] } else { "taskplanner" }

$identPattern = '^[A-Za-z_][A-Za-z0-9_-]{0,62}$'
if ($dbUser -notmatch $identPattern) {
    throw "Invalid PostgreSQL user identifier: $dbUser"
}
if ($dbName -notmatch $identPattern) {
    throw "Invalid PostgreSQL database identifier: $dbName"
}

$resolvedDump = (Resolve-Path -LiteralPath $DumpPath).Path

$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = "docker"
$psi.Arguments = "compose exec -T db psql -v ON_ERROR_STOP=1 --single-transaction -U `"$dbUser`" -d `"$dbName`""
$psi.WorkingDirectory = (Get-Location).Path
$psi.UseShellExecute = $false
$psi.RedirectStandardInput = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true

$proc = [System.Diagnostics.Process]::Start($psi)
try {
    # Drain stdout/stderr asynchronously before writing stdin to avoid OS pipe buffer deadlocks
    $stdoutTask = $proc.StandardOutput.ReadToEndAsync()
    $stderrTask = $proc.StandardError.ReadToEndAsync()

    $fileStream = [System.IO.File]::OpenRead($resolvedDump)
    try {
        $fileStream.CopyTo($proc.StandardInput.BaseStream)
        $proc.StandardInput.BaseStream.Flush()
    } finally {
        $fileStream.Dispose()
        $proc.StandardInput.Close()
    }

    $proc.WaitForExit()
    $stdout = $stdoutTask.GetAwaiter().GetResult()
    $stderr = $stderrTask.GetAwaiter().GetResult()

    if ($proc.ExitCode -ne 0) {
        throw "psql restore failed (exit $($proc.ExitCode)): $stderr"
    }
} finally {
    $proc.Dispose()
}

Write-Output "Restored $resolvedDump into database '$dbName' as user '$dbUser'."
