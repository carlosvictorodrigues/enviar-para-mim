# Executar em processo proprio. O instalador usa um ambiente temporario por compilacao.
param([switch]$Instalar, [switch]$IniciarComWindows)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Use o Windows x64.' }
if ($Instalar -and (Get-Process -Name EnviarParaMim -ErrorAction SilentlyContinue)) {
    throw 'Escolha Sair no menu do aplicativo antes de atualizar.'
}
$root = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$id = 'epm-' + [Guid]::NewGuid().ToString('N')
$tmp = (New-Item -ItemType Directory -Path (Join-Path $root $id)).FullName
Push-Location -LiteralPath $PSScriptRoot
try {
    $kit = Join-Path $tmp 'kit'
    if (!$Instalar -and (Test-Path -LiteralPath "$PSScriptRoot\dist")) {
        throw 'A pasta dist ja existe. Use uma extracao nova para preparar outro pacote.'
    }
    $uvVersion = '0.13.15'
    $digest = 'acd56d3aa1f34368c52f7f5d3230abdf3e17f43247c396c0096821f5219b5c6c'
    $archive = Join-Path $tmp 'uv.zip'
    Write-Host '1/3  Baixando e verificando o preparador do ambiente...'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/astral-sh/uv/releases/download/$uvVersion/uv-x86_64-pc-windows-msvc.zip" -OutFile $archive
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $digest) {
        throw 'Falha ao verificar o arquivo uv.zip. Instalacao interrompida.'
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $tmp
    $uv = Join-Path $tmp 'uv.exe'
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $tmp 'python'
    $env:UV_CACHE_DIR = Join-Path $tmp 'cache'
    $env:PYINSTALLER_CONFIG_DIR = Join-Path $tmp 'pyinstaller'
    Write-Host '2/3  Preparando o Python e verificando as dependencias...'
    & $uv venv --no-config --no-project --managed-python --python 3.12.16 "$tmp\env"
    if ($LASTEXITCODE) { throw 'Nao foi possivel preparar o Python.' }
    $python = Join-Path $tmp 'env\Scripts\python.exe'
    & $uv pip install --no-config --python $python --only-binary :all: --require-hashes --default-index https://pypi.org/simple -r requirements.txt
    if ($LASTEXITCODE) { throw 'Nao foi possivel instalar as dependencias.' }
    Write-Host '3/3  Criando o aplicativo no computador...'
    & $python -I -m PyInstaller --log-level WARN --distpath $kit --workpath "$tmp\work" EnviarParaMim.spec
    if ($LASTEXITCODE -or !(Test-Path -LiteralPath "$kit\EnviarParaMim\EnviarParaMim.exe")) {
        throw 'Falha ao preparar o aplicativo.'
    }
    Copy-Item -LiteralPath 'Instalar.ps1','Instalar.cmd','README.md' -Destination $kit
    if ($Instalar) {
        & "$kit\Instalar.ps1" -EscolherDrive -IniciarComWindows:$IniciarComWindows
    } else {
        Copy-Item -LiteralPath $kit -Destination "$PSScriptRoot\dist" -Recurse
        Write-Host 'Aplicativo preparado na pasta dist.'
    }
} finally {
    Pop-Location
    $dir = Get-Item -LiteralPath $tmp -Force
    if ($dir.FullName -eq (Join-Path $root $id) -and $dir.Name -eq $id -and !$dir.LinkType) {
        Remove-Item -LiteralPath $dir.FullName -Recurse -Force
    }
}
