param([string]$MeuDrive='', [switch]$SegundoPlano, [switch]$IniciarComWindows, [switch]$EscolherDrive)
$ErrorActionPreference='Stop'
$base=Join-Path $env:LOCALAPPDATA 'EnviarParaMim'
$dest=Join-Path $base 'app'
$src=Join-Path $PSScriptRoot 'EnviarParaMim'
if (!(Test-Path (Join-Path $src 'EnviarParaMim.exe'))) {throw 'Extraia o ZIP inteiro antes de instalar.'}
if (Get-Process -Name EnviarParaMim -ErrorAction SilentlyContinue) {throw 'Use Sair no icone do aplicativo antes de instalar.'}
if ($EscolherDrive) {
  Add-Type -AssemblyName System.Windows.Forms
  $dialog=New-Object System.Windows.Forms.FolderBrowserDialog
  $dialog.Description='Escolha uma pasta privada como Meu Drive. Cancelar preserva a configuracao atual.'
  if ($dialog.ShowDialog() -eq 'OK') { $MeuDrive=$dialog.SelectedPath }
  $dialog.Dispose()
}
if ($MeuDrive -and !(Test-Path -LiteralPath $MeuDrive -PathType Container)) {throw 'Pasta do Drive indisponivel.'}
New-Item -Type Directory -Force -Path $dest | Out-Null
Copy-Item -Path "$src\*" -Destination $dest -Recurse -Force
if ($MeuDrive) {Set-Content -Path "$base\drive.txt" -Encoding UTF8 -Value (Resolve-Path -LiteralPath $MeuDrive).Path}
$exe=Join-Path $dest 'EnviarParaMim.exe'
$w=New-Object -ComObject WScript.Shell
function New-TransferShortcut([string]$folder,[string]$label,[string]$arguments) {
  $path=Join-Path ([Environment]::GetFolderPath($folder)) "$label.lnk"
  if (Test-Path -LiteralPath $path) {
    if ($w.CreateShortcut($path).TargetPath -ne $exe){throw "Atalho ja existente: $label"}
  }
  $shortcut=$w.CreateShortcut($path)
  $shortcut.TargetPath=$exe
  $shortcut.Arguments=$arguments
  $shortcut.WorkingDirectory=$dest
  $shortcut.Save()
}
New-TransferShortcut 'Desktop' 'Enviar para mim' ''
New-TransferShortcut 'SendTo' 'Enviar para mim' '--files'
if($IniciarComWindows){ New-TransferShortcut 'Startup' 'Enviar para mim' '--background' }
if ($SegundoPlano) {Start-Process -FilePath $exe -ArgumentList '--background' -WindowStyle Hidden}
else {Start-Process -FilePath $exe -ArgumentList '--setup' -WindowStyle Hidden}

