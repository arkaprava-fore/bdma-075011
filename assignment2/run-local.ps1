$ErrorActionPreference = 'Stop'

$mongoServer = (Get-Command mongod).Source
$mongoShell = (Get-Command mongosh).Source
$python = (Get-Command python).Source
$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
$listener.Start()
$port = $listener.LocalEndpoint.Port
$listener.Stop()
$dataPath = Join-Path $PSScriptRoot ('work/mongo-' + [guid]::NewGuid())
$null = New-Item -ItemType Directory -Path $dataPath
$logPath = Join-Path $dataPath 'mongod.log'
$server = $null

Push-Location $PSScriptRoot
try {
    & $python prepare.py data/cfpb_2025_credit_card.csv.gz
    if ($LASTEXITCODE -ne 0) { throw 'CFPB data preparation failed.' }

    $server = Start-Process -FilePath $mongoServer -ArgumentList @(
        '--bind_ip', '127.0.0.1', '--port', $port,
        '--dbpath', ('"' + $dataPath + '"'), '--logpath', ('"' + $logPath + '"')
    ) -PassThru -WindowStyle Hidden
    $uri = "mongodb://127.0.0.1:${port}/?serverSelectionTimeoutMS=4000"
    & $mongoShell $uri --quiet --file queries/analyse.js
    if ($LASTEXITCODE -ne 0) { throw "MongoDB analysis failed. Server log at $logPath" }

    $results = Get-Content -Raw -LiteralPath 'results/mongodb_results.json' | ConvertFrom-Json
    if ($results.verified.mismatches -ne 0 -or
        $results.verified.valid_documents -ne $results.quality_checks.cleaned_rows) {
        throw 'MongoDB output did not reconcile with the source.'
    }
} finally {
    if ($server -and !$server.HasExited) { Stop-Process -Id $server.Id }
    Pop-Location
}
