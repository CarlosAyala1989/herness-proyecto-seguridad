"""Guiones PowerShell fijos para capacidad, procesos, puertos y eventos."""

from aplicacion.acciones.registro import CodigoAccion

GUIONES_WINDOWS = {
    CodigoAccion.OBTENER_CAPACIDAD: r"""
$so = Get-CimInstance Win32_OperatingSystem
$equipo = Get-CimInstance Win32_ComputerSystem
$volumenes = @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType = 3' | Select-Object -First 100 | ForEach-Object {
    @{montaje=[string]$_.DeviceID;total_bytes=[long]$_.Size;usado_bytes=([long]$_.Size-[long]$_.FreeSpace);disponible_bytes=[long]$_.FreeSpace}
})
$discos = @(Get-CimInstance Win32_DiskDrive | Select-Object -First 100 | ForEach-Object {
    @{nombre=[string]$_.DeviceID;total_bytes=[long]$_.Size}
})
$cpu = ((Get-CimInstance Win32_Processor | Select-Object -ExpandProperty Name -Unique) -join ', ')
$datos = @{cpu_logicas=[int]$equipo.NumberOfLogicalProcessors;cpu_modelo=[string]$cpu;
    arquitectura=[string]$env:PROCESSOR_ARCHITECTURE;memoria_total_bytes=([long]$so.TotalVisibleMemorySize*1024);
    memoria_disponible_bytes=([long]$so.FreePhysicalMemory*1024);
    swap_total_bytes=([long]$so.SizeStoredInPagingFiles*1024);swap_disponible_bytes=([long]$so.FreeSpaceInPagingFiles*1024);
    volumenes=$volumenes;discos_fisicos=$discos}
""",
    CodigoAccion.LISTAR_PROCESOS: r"""
$todos = @(Get-Process | Where-Object { $_.Id -gt 0 })
$lista = @($todos | Sort-Object WorkingSet64 -Descending | Select-Object -First $parametros.limite | ForEach-Object {
    $inicio = $null; $cpu = 0.0
    try {$inicio = $_.StartTime.ToUniversalTime().Ticks.ToString()} catch {}
    try {$cpu = [double]$_.CPU} catch {}
    @{id_proceso=[int]$_.Id;nombre=[string]$_.ProcessName;memoria_bytes=[long]$_.WorkingSet64;cpu_segundos=$cpu;identidad_inicio=$inicio}
})
$datos = @{procesos=$lista;total=$todos.Count}
""",
    CodigoAccion.DETENER_PROCESO: r"""
$identificador = [int]$parametros.id_proceso
$ancestros = @(); $actual = $PID
while ($actual -gt 0 -and $actual -notin $ancestros) {
    $ancestros += $actual
    $padre = Get-CimInstance Win32_Process -Filter "ProcessId = $actual"
    if ($null -eq $padre) {break}; $actual = [int]$padre.ParentProcessId
}
$p = Get-Process -Id $identificador -ErrorAction SilentlyContinue
if ($null -eq $p) {$datos=@{error='proceso_no_encontrado'}}
elseif ($identificador -le 4 -or $identificador -in $ancestros -or $p.ProcessName -in @('System','Registry','smss','csrss','wininit','winlogon','lsass','services','svchost','sshd')) {
    $datos=@{error='proceso_protegido'}
} else {
    $null = $p.Handle
    if ($p.StartTime.ToUniversalTime().Ticks.ToString() -ne $parametros.identidad_inicio) {
        $datos=@{error='proceso_cambiado'}
    } elseif ($parametros.forzar) {
        Stop-Process -InputObject $p -Force -ErrorAction Stop
        $estado = if ($p.WaitForExit(2000)) {'finalizado'} else {'senal_enviada'}
        $datos=@{id_proceso=$identificador;estado=$estado;forzado=$true}
    } elseif ($p.CloseMainWindow()) {
        $datos=@{id_proceso=$identificador;estado='senal_enviada';forzado=$false}
    } else {$datos=@{error='proceso_requiere_forzado'}}
}
""",
    CodigoAccion.CONSULTAR_RED: r"""
$tcp = @(Get-NetTCPConnection -State Listen | ForEach-Object {'TCP {0}:{1} PID={2}' -f $_.LocalAddress,$_.LocalPort,$_.OwningProcess})
$udp = @(Get-NetUDPEndpoint | ForEach-Object {'UDP {0}:{1} PID={2}' -f $_.LocalAddress,$_.LocalPort,$_.OwningProcess})
$datos=@{fuente='Get-NetTCPConnection/Get-NetUDPEndpoint';registros=@(($tcp+$udp) | Select-Object -First $parametros.limite)}
""",
    CodigoAccion.LISTAR_SERVICIOS_FALLIDOS: r"""
$lista = @(Get-CimInstance Win32_Service -Filter "StartMode = 'Auto' AND State <> 'Running'" |
    Select-Object -First $parametros.limite | ForEach-Object {'{0}: {1}' -f $_.Name,$_.State})
$datos=@{fuente='servicios automaticos detenidos';registros=$lista}
""",
    CodigoAccion.CONSULTAR_EVENTOS: r"""
$lista = @(Get-WinEvent -LogName System -MaxEvents $parametros.limite | ForEach-Object {
    $mensaje=($_.Message -replace '\s+',' ')
    if ($mensaje.Length -gt 400) {$mensaje=$mensaje.Substring(0,400)}
    '{0:o} {1} {2} {3}' -f $_.TimeCreated,$_.Id,$_.LevelDisplayName,$mensaje
})
$datos=@{fuente='System';registros=$lista}
""",
}
