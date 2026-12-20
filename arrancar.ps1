param(
  [switch]$Lan
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function New-Key {
  $bytes = New-Object byte[] 32
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
  return ([BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant())
}
if (!(Test-Path .env)) {
  $db = New-Key
  $root = New-Key
  $jwt = New-Key
  $s1 = New-Key
  $s2 = New-Key
  @(
    "MYSQL_DATABASE=meteorologia",
    "MYSQL_USER=meteorologia",
    "MYSQL_PASSWORD=$db",
    "MYSQL_ROOT_PASSWORD=$root",
    "JWT_SECRET=$jwt",
    "SENSOR_1_KEY=$s1",
    "SENSOR_2_KEY=$s2",
    "VITE_API_URL=http://localhost:8000",
    "CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173",
    "API_BIND=127.0.0.1"
  ) | Set-Content .env -Encoding ASCII
} elseif (Select-String -Path .env -Pattern 'REEMPLAZAR' -Quiet) {
  throw "El archivo .env contiene marcadores REEMPLAZAR. Complete los valores o elimine el archivo inicial (solo si este proyecto aún no se ha iniciado)."
}
if ($Lan) {
  (Get-Content .env) -replace '^API_BIND=.*$','API_BIND=0.0.0.0' | Set-Content .env -Encoding ASCII
}
if (!(Test-Path wokwi/secrets.h)) {
  $sensorKey = ((Get-Content .env | Where-Object { $_ -like 'SENSOR_1_KEY=*' }) -split '=',2)[1]
  (Get-Content wokwi/secrets.example.h) -replace 'REEMPLAZAR_CLAVE_ESP32',$sensorKey | Set-Content wokwi/secrets.h -Encoding ASCII
}
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw "No se pudo iniciar Docker Compose. Compruebe Docker Desktop." }
Write-Host "Dashboard: http://localhost:5173"
Write-Host "Swagger: http://localhost:8000/docs"
Write-Host "Espere el estado listo: docker compose ps"
