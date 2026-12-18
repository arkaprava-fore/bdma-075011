$ErrorActionPreference = 'Stop'

function Invoke-Checked($Command, $Arguments, $LogPath) {
    & $Command @Arguments | ForEach-Object { Write-Host $_; $_ } | Set-Content -Encoding UTF8 -LiteralPath $LogPath
    if ($LASTEXITCODE -ne 0) {
        throw "$Command exited with code $LASTEXITCODE."
    }
}

$mongoServer = (Get-Command mongod).Source
$mongoShell = (Get-Command mongosh).Source
$python = (Get-Command python).Source
$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
$listener.Start()
$port = $listener.LocalEndpoint.Port
$listener.Stop()
$dataPath = Join-Path ([IO.Path]::GetTempPath()) ('dark-batch-' + [guid]::NewGuid())
$null = New-Item -ItemType Directory -Path $dataPath
$server = $null
Push-Location $PSScriptRoot
try {
    Write-Host "Starting disposable MongoDB on port $port. The loaders reset project databases inside this instance."
    $server = Start-Process -FilePath $mongoServer -ArgumentList @(
        '--bind_ip', '127.0.0.1', '--port', $port, '--dbpath', ('"' + $dataPath + '"'),
        '--logpath', ('"' + (Join-Path $dataPath 'mongod.log') + '"')
    ) -PassThru -WindowStyle Hidden
    $uri = "mongodb://127.0.0.1:${port}"
    $ready = $false
    for ($attempt = 0; $attempt -lt 15; $attempt++) {
        if ($server.HasExited) { throw 'The disposable MongoDB process exited before startup.' }
        & $mongoShell "${uri}/admin?serverSelectionTimeoutMS=800" --quiet --eval 'db.runCommand({ping:1})' 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    }
    if (!$ready) { throw 'The disposable MongoDB instance did not become ready.' }

    $queries = 'results/query_outputs'
    $quality = 'results/quality_logs'
    Invoke-Checked $python @('scripts/generate_data.py', '--seed', '42', '--out-dir', 'data/raw') "$dataPath/generation.txt"
    Invoke-Checked $python @('scripts/build_test_fixture.py') "$dataPath/fixture.txt"
    Invoke-Checked $mongoShell @('--quiet', $uri, 'scripts/01_load_staging.js') "$queries/01_load_staging_output.txt"
    Invoke-Checked $mongoShell @('--quiet', "$uri/dark_batch_staging", 'scripts/02_profile_staging.js') "$queries/02_profile_staging_output.txt"
    Invoke-Checked $mongoShell @('--quiet', "$uri/dark_batch_staging", 'scripts/04_data_quality_checks.js') "$quality/staging_data_quality_log.txt"
    Invoke-Checked $mongoShell @('--quiet', "$uri/dark_batch_staging", 'scripts/07_reference_integrity.js') "$quality/staging_reference_integrity.txt"
    Invoke-Checked $mongoShell @('--quiet', $uri, 'scripts/03_clean_and_build.js') "$queries/03_clean_and_build_output.txt"
    Invoke-Checked $mongoShell @('--quiet', "$uri/dark_batch", 'scripts/04_data_quality_checks.js') "$quality/clean_data_quality_log.txt"
    Invoke-Checked $mongoShell @('--quiet', "$uri/dark_batch", 'scripts/07_reference_integrity.js') "$quality/clean_reference_integrity.txt"
    Invoke-Checked $mongoShell @('--quiet', $uri, 'scripts/00_load_test_fixture.js') "$queries/00_load_test_fixture_output.txt"
    Invoke-Checked $mongoShell @('--quiet', "$uri/dark_batch_test_fixture", 'scripts/04_data_quality_checks.js') "$quality/test_fixture_data_quality_log_before.txt"
    Invoke-Checked $mongoShell @('--quiet', '--eval', 'var APPLY_TREATMENT=true', "$uri/dark_batch_test_fixture", 'scripts/04_data_quality_checks.js') "$quality/test_fixture_data_quality_log_after_treatment.txt"
    Invoke-Checked $mongoShell @('--quiet', "$uri/dark_batch", 'scripts/05_queries.js') "$queries/05_queries_output.txt"
    Invoke-Checked $mongoShell @('--quiet', "$uri/dark_batch", 'scripts/06_batch_trace.js') "$queries/06_batch_trace_output.txt"

    foreach ($log in @('staging_data_quality_log.txt', 'clean_data_quality_log.txt', 'test_fixture_data_quality_log_after_treatment.txt')) {
        if (!(Select-String -LiteralPath "$quality/$log" -Pattern 'Unhandled findings: 0$' -Quiet)) {
            throw "Unresolved quality findings in $log."
        }
    }
    if (!(Select-String -LiteralPath "$queries/06_batch_trace_output.txt" -Pattern ' -> MATCH$' -Quiet)) {
        throw 'The batch trace did not match the expected stock balance.'
    }
    Write-Host "Verification passed. Results saved in results/."
} finally {
    if ($server -and !$server.HasExited) { Stop-Process -Id $server.Id }
    Pop-Location
    Write-Host "Disposable MongoDB files are in $dataPath."
}
