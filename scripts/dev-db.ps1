# PostgreSQL local só para este projeto, em .pgdata. Não usa nem altera o serviço já instalado.
param([Parameter(Mandatory)][ValidateSet('start', 'stop', 'status')][string]$Action, [int]$Port = 5433)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$data = Join-Path $root '.pgdata'
$envFile = Join-Path $root '.env'
$install = Get-ChildItem "$env:ProgramFiles\PostgreSQL" -Directory -ErrorAction SilentlyContinue |
    Where-Object { Test-Path "$($_.FullName)\bin\initdb.exe" } | Sort-Object { [int]($_.Name -replace '\D.*') } | Select-Object -Last 1
if (-not $install) { throw 'PostgreSQL não encontrado em Program Files.' }
$bin = Join-Path $install.FullName 'bin'

function Invoke-Pg {
    # Sem herdar a consola: o servidor ficaria a prendê-la.
    param([string]$Exe, [string]$Arguments)
    $process = Start-Process (Join-Path $bin "$Exe.exe") $Arguments -WindowStyle Hidden -PassThru
    $null = $process.Handle
    $process.WaitForExit()
    $process.ExitCode
}

$running = (Test-Path $data) -and (Invoke-Pg 'pg_ctl' "status -D `"$data`"") -eq 0
if ($Action -eq 'status') { if ($running) { 'A correr' } else { 'Parado' }; return }
if ($Action -eq 'stop') {
    if ($running -and (Invoke-Pg 'pg_ctl' "stop -D `"$data`" -m fast -w") -ne 0) { throw 'Não consegui parar a base de dados.' }
    'Parado'; return
}
if ($running) { 'Já está a correr'; return }

$new = -not (Test-Path $data)
if ($new) {
    if (Test-Path $envFile) { throw 'Já existe um .env sem .pgdata. Muda-lhe o nome antes de criar a base de dados.' }
    $bytes = New-Object byte[] 24
    $random = [Security.Cryptography.RandomNumberGenerator]::Create(); $random.GetBytes($bytes); $random.Dispose()
    $password = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
    $file = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllText($file, $password)
        $code = Invoke-Pg 'initdb' "-D `"$data`" -U job_tracker -A scram-sha-256 --pwfile=`"$file`" -E UTF8 --locale=C"
        if ($code -ne 0) { throw 'Não consegui criar a base de dados.' }
    } finally { Remove-Item -LiteralPath $file -Force }
    [IO.File]::AppendAllText("$data\postgresql.conf", "`nlisten_addresses = '127.0.0.1'`nport = $Port`n")
    $url = "postgresql+psycopg://job_tracker:$password@127.0.0.1:$Port/job_tracker"
    [IO.File]::WriteAllText($envFile, "DATABASE_URL=$url`nTEST_DATABASE_URL=$($url)_test`n")
}
if ((Invoke-Pg 'pg_ctl' "start -D `"$data`" -l `"$data\server.log`" -w -t 30") -ne 0) {
    throw "A base de dados não arrancou. Vê $data\server.log (a porta pode estar ocupada)."
}
if ($new) {
    $env:PGPASSWORD = $password
    try {
        foreach ($name in 'job_tracker', 'job_tracker_test') {
            if ((Invoke-Pg 'createdb' "-h 127.0.0.1 -p $Port -U job_tracker $name") -ne 0) { throw "Não consegui criar $name." }
        }
    } finally { $env:PGPASSWORD = $null }
}
'A correr em 127.0.0.1; ligação guardada em .env'
