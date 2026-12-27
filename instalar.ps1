# Prepara la app en un PC: el motor de Python (del instalador oficial de Freefall) y Hex para la voz.
# Comprueba la huella de cada descarga antes de usarla. No necesita administrador.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$aqui = $PSScriptRoot
$bajar = Join-Path $aqui 'descargas'
New-Item -ItemType Directory -Force -Path $bajar | Out-Null

function Get-Verified($url, $huella) {
    $f = Join-Path $bajar (Split-Path $url -Leaf)
    if (-not (Test-Path $f)) { Invoke-WebRequest $url -OutFile $f -UseBasicParsing }
    if ((Get-FileHash $f -Algorithm SHA256).Hash -ne $huella) { Remove-Item $f; throw "La huella de $url no coincide: no lo uso." }
    return $f
}

if (Test-Path "$aqui\motor\PFiles64\Freefall\brain\python\python.exe") { 'Motor: ya estaba.' } else {
    $msi = Get-Verified 'https://github.com/walidboulanouar/freefall/releases/download/v0.3.1/Freefall-windows-x64.msi' 'b77bcde14680b6ed3bdc911cbbb604e88d149e8f4d581507bfbb9a40cf45cddc'
    $p = Start-Process msiexec.exe -ArgumentList '/a', "`"$msi`"", '/qn', "TARGETDIR=`"$aqui\motor`"" -Wait -PassThru
    if ($p.ExitCode) { throw "No pude extraer el motor (codigo $($p.ExitCode))." }
    'Motor: listo.'
}
if (Test-Path "$env:APPDATA\hex\bin\hex.com") { 'Hex: ya estaba.' } else {
    $exe = Get-Verified 'https://github.com/anomalyco/hex/releases/download/v3.9.1/hex-setup-3.9.1-windows-x64.exe' '3c32fbaf076421272056e8e99f5c5b9d7a02e34b38e813858f7b66b408ce95ad'
    if ((Get-AuthenticodeSignature $exe).Status -ne 'Valid') { throw 'La firma de Hex no es valida: no lo instalo.' }
    Start-Process $exe -Wait
    'Hex: instalado. La primera vez descarga su modelo de voz (739 MB).'
}
& "$aqui\acceso.ps1"
'Pon la clave de API de tu proveedor en Pi Agent y elige un modelo con vision en config.toml.'
'Luego abre Hexfall desde Inicio.'
