param([switch]$Rollback)
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
$root = 'C:\opt\party-building-20261021'
$backup = 'C:\opt\party-backup-20261021'
$old = 'C:\Users\Administrator\Desktop\System\backend\backend'
$nssm = 'C:\nssm\win64\nssm.exe'
function Set-Backend([string]$python, [string]$directory, [string]$bindAddress) {
    & $nssm set PartyBackend Application $python | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot set service application' }
    & $nssm set PartyBackend AppDirectory $directory | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot set service directory' }
    & $nssm set PartyBackend AppParameters "-m uvicorn app.main:app --host $bindAddress --port 8888" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot set service arguments' }
}
function Wait-Backend {
    for ($i=0; $i -lt 30; $i++) {
        try {
            $r = Invoke-RestMethod http://127.0.0.1:8888/health -TimeoutSec 2
            if ($r.status -eq 'ok') { return }
        } catch {}
        Start-Sleep -Seconds 1
    }
    throw 'Backend health check failed'
}
function Reload-Nginx {
    Push-Location C:\nginx
    try {
        # Nginx writes successful diagnostics to stderr; Windows PowerShell 5
        # otherwise treats that as NativeCommandError under Stop preference.
        & cmd.exe /d /c 'nginx.exe -t 2>&1'
        if ($LASTEXITCODE -ne 0) { throw 'Nginx configuration invalid' }
        # The LocalSystem-owned Nginx reload event is inaccessible from SSH.
        # Manage the existing authorized Windows service without altering ACLs.
        Restart-Service PartyNginx
        (Get-Service PartyNginx).WaitForStatus('Running', [TimeSpan]::FromSeconds(20))
    } finally { Pop-Location }
}
function Restore-Old {
    Stop-Service PartyBackend
    Set-Backend "$old\venv\Scripts\python.exe" $old '0.0.0.0'
    Copy-Item "$backup\nginx.conf" C:\nginx\conf\nginx.conf -Force
    Start-Service PartyBackend
    Wait-Backend
    Reload-Nginx
}
if ($Rollback) { Restore-Old; Write-Output 'ROLLED_BACK'; exit }
try {
    Stop-Service PartyBackend
    Set-Backend "$root\venv\Scripts\python.exe" "$root\backend\backend" '127.0.0.1'
    Start-Service PartyBackend
    Wait-Backend
    $conf = [IO.File]::ReadAllText("$backup\nginx.conf")
    $conf = $conf.Replace('C:/Users/Administrator/Desktop/System/frontend/dist', 'C:/opt/party-building-20261021/frontend/dist')
    $conf = $conf.Replace('C:/Users/Administrator/Desktop/System/admin-frontend/dist', 'C:/opt/party-building-20261021/admin-frontend/dist')
    [IO.File]::WriteAllText('C:\nginx\conf\nginx.conf', $conf, (New-Object Text.UTF8Encoding($false)))
    Reload-Nginx
    Write-Output 'DEPLOYED'
} catch {
    Write-Warning 'Switch failed; restoring previous backend and Nginx configuration.'
    Restore-Old
    throw
}
