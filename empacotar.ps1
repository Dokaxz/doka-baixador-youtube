# Gera a pasta Doka-Links-YouTube (com Python, pywebview, yt-dlp, ffmpeg e Node dentro)
# e o Doka-Links-YouTube.zip para mandar aos amigos. Quem recebe so extrai e abre o
# "Doka Links YouTube.exe".
#
# Uso:  powershell -ExecutionPolicy Bypass -File .\empacotar.ps1
# Precisa, so neste PC: .venv com pywebview e pyinstaller, ffmpeg e Node instalados.

$ErrorActionPreference = 'Stop'
$raiz = $PSScriptRoot
$nome = 'Doka Links YouTube'
$pastaNome = 'Doka-Links-YouTube'
$py = Join-Path $raiz '.venv\Scripts\python.exe'
$saida = Join-Path $raiz $pastaNome
$zip = Join-Path $raiz "$pastaNome.zip"
$trabalho = Join-Path $env:TEMP 'doka-build'

function Get-RealExe([string]$exe) {
    $cmd = Get-Command $exe -ErrorAction SilentlyContinue
    if (-not $cmd) { throw "Nao achei $exe neste PC." }
    $item = Get-Item $cmd.Source
    if ($item.Target) { return [string]($item.Target | Select-Object -First 1) }  # atalho do winget
    return $item.FullName
}

# Prefere o ffmpeg "essentials" (bem menor e com tudo que o Doka usa); se nao houver, usa o do PATH.
$essentials = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Gyan.FFmpeg.Essentials*\*\bin\ffmpeg.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($essentials) {
    $ffmpeg = $essentials.FullName
    $ffprobe = Join-Path $essentials.DirectoryName 'ffprobe.exe'
} else {
    $ffmpeg = Get-RealExe 'ffmpeg'
    $ffprobe = Get-RealExe 'ffprobe'
}
Write-Host "ffmpeg: $ffmpeg"

$node = Get-RealExe 'node'

Write-Host '1/4 Gerando o .exe com o Python dentro...'
if (Test-Path $trabalho) { Remove-Item -Recurse -Force $trabalho }
& $py -m PyInstaller --noconfirm --clean --log-level WARN `
    --windowed --onedir --name $nome --icon (Join-Path $raiz 'Doka.ico') `
    --distpath (Join-Path $trabalho 'dist') --workpath (Join-Path $trabalho 'work') --specpath $trabalho `
    --paths $raiz `
    --collect-all webview --collect-all clr_loader --collect-all pythonnet `
    --hidden-import doka.janela --hidden-import doka.servidor `
    (Join-Path $raiz 'Doka.pyw')
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller falhou.' }

Write-Host '2/4 Montando a pasta...'
if (Test-Path $saida) { Remove-Item -Recurse -Force $saida }
Move-Item (Join-Path $trabalho "dist\$nome") $saida
Copy-Item -Recurse (Join-Path $raiz 'web') (Join-Path $saida 'web')
New-Item -ItemType Directory -Force (Join-Path $saida 'bin') | Out-Null
Copy-Item (Join-Path $raiz 'bin\yt-dlp.exe') (Join-Path $saida 'bin')
Copy-Item $ffmpeg (Join-Path $saida 'bin\ffmpeg.exe')
Copy-Item $ffprobe (Join-Path $saida 'bin\ffprobe.exe')
Copy-Item $node (Join-Path $saida 'bin\node.exe')
Copy-Item (Join-Path $raiz 'Doka.ico') $saida
Copy-Item (Join-Path $raiz 'LEIA-ME-AMIGOS.txt') (Join-Path $saida 'LEIA-ME.txt')

Write-Host '3/4 Compactando o zip...'
if (Test-Path $zip) { Remove-Item -Force $zip }
& tar.exe -a -c -f $zip -C $raiz $pastaNome
if ($LASTEXITCODE -ne 0) { throw 'Falhou ao criar o zip.' }

Write-Host '4/4 Limpando...'
Remove-Item -Recurse -Force $trabalho
$mb = [math]::Round((Get-Item $zip).Length / 1MB)
Write-Host "Pronto: $saida  e  $zip ($mb MB)"
