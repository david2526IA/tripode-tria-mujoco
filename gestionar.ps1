param([ValidateSet('Iniciar','Estado','Parar','Probar','Simulador','Reproducir')][string]$Accion='Estado',
      [double]$Horas=8,[ValidateSet('ambas','marcha','rodadura')][string]$Tarea='ambas')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

# El entorno del proyecto tiene prioridad. El Python del equipo sirve para la copia local.
$pythonLocal = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
$python = if (Test-Path -LiteralPath $pythonLocal) { $pythonLocal } else { (Get-Command python.exe).Source }
$deps = Join-Path $PSScriptRoot '.deps'
if (Test-Path -LiteralPath $deps) { $env:PYTHONPATH = $deps }
$env:OPENBLAS_NUM_THREADS = '1'
$run = Join-Path $PSScriptRoot 'entrenamientos'
$status = Join-Path $run 'estado.json'

switch ($Accion) {
    'Iniciar' {
        if ($Horas -le 0) { throw 'Indica una duración positiva en horas.' }
        New-Item -ItemType Directory -Force -Path $run | Out-Null
        $tasks = if ($Tarea -eq 'ambas') { @('rodadura','marcha') } else { @($Tarea) }
        $stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
        # Los registros separados de cada sesión también quedan disponibles al reanudar.
        $hoursText = $Horas.ToString([Globalization.CultureInfo]::InvariantCulture)
        $arguments = @('-u','noche.py','--horas',$hoursText,'--tareas') + $tasks
        $job = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $run "$stamp.stdout.log") -RedirectStandardError (Join-Path $run "$stamp.stderr.log")
        Write-Output "PID $($job.Id). Registros en $run"
    }
    'Estado' {
        if (Test-Path -LiteralPath $status) {
            $data = Get-Content -LiteralPath $status -Raw | ConvertFrom-Json
            $data | Add-Member -NotePropertyName proceso_activo -NotePropertyValue ([bool](Get-Process -Id $data.pid -ErrorAction SilentlyContinue))
            $data | ConvertTo-Json -Depth 7
        } else { Write-Output 'Aún no hay una sesión registrada.' }
    }
    'Parar' {
        # La sesión saldrá al terminar el bloque actual y conservará el checkpoint.
        if (Test-Path -LiteralPath $run) { New-Item -ItemType File -Force -Path (Join-Path $run 'PARAR') | Out-Null }
    }
    'Probar' { & $python -m unittest -v }
    'Simulador' { & $python -m mujoco.viewer --mjcf=salidas/gekko-detallado/gekko.xml }
    'Reproducir' {
        if ($Tarea -eq 'ambas') { throw 'Selecciona marcha o rodadura.' }
        & $python noche.py --reproducir $Tarea
    }
}
if ($LASTEXITCODE) { exit $LASTEXITCODE }
