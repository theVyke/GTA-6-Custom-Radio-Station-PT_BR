@echo off
setlocal EnableExtensions
chcp 65001 >nul
title GTA6 Custom Radio - Instalador / Atualizador da Traducao PT-BR

set "CR_SCRIPT=%~f0"
set "CR_SRC_DIR=%~dp0"
set "CR_ARG1=%~1"
set "CR_ARG2=%~2"

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$raw = [System.IO.File]::ReadAllText($env:CR_SCRIPT, [System.Text.Encoding]::UTF8); $marker = '#__CR_PTBR_' + 'PS_START__'; $idx = $raw.IndexOf($marker); if ($idx -lt 0) { Write-Host 'ERRO: bloco PowerShell nao encontrado no script.' -ForegroundColor Red; exit 1 }; $code = $raw.Substring($idx + $marker.Length); & ([ScriptBlock]::Create($code))"
set "CR_EXIT=%ERRORLEVEL%"

if not defined CR_NOPAUSE (
    if "%~1"=="" pause
)
exit /b %CR_EXIT%

#__CR_PTBR_PS_START__
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$scriptDir = $env:CR_SRC_DIR.TrimEnd('\')
$arg1 = $env:CR_ARG1
$arg2 = $env:CR_ARG2

function Write-Header {
    Write-Host ''
    Write-Host '  ==============================================================' -ForegroundColor Cyan
    Write-Host '    GTA6 Custom Radio - Traducao PT-BR (Instalar / Atualizar)' -ForegroundColor White
    Write-Host '  ==============================================================' -ForegroundColor Cyan
    Write-Host ''
}

function Get-FileSha256 {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $null }
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash
}

function Find-Payload {
    $candidates = @(
        @{
            Asi    = Join-Path $scriptDir 'plugins\gta6-custom-radio.asi'
            Locale = Join-Path $scriptDir 'plugins\gta6-custom-radio\locales\pt-BR.json'
        },
        @{
            Asi    = Join-Path $scriptDir 'gta6-custom-radio.asi'
            Locale = Join-Path $scriptDir 'locales\pt-BR.json'
        },
        @{
            Asi    = Join-Path (Split-Path -Parent $scriptDir) 'dist\GTA6-Custom-Radio\plugins\gta6-custom-radio.asi'
            Locale = Join-Path (Split-Path -Parent $scriptDir) 'dist\GTA6-Custom-Radio\plugins\gta6-custom-radio\locales\pt-BR.json'
        }
    )
    foreach ($c in $candidates) {
        if ((Test-Path -LiteralPath $c.Asi -PathType Leaf) -and (Test-Path -LiteralPath $c.Locale -PathType Leaf)) {
            return $c
        }
    }
    return $null
}

function Test-ModLayout {
    param([string]$RootPath)
    if ([string]::IsNullOrWhiteSpace($RootPath)) { return $null }
    if (-not (Test-Path -LiteralPath $RootPath -PathType Container)) { return $null }
    $full = (Resolve-Path -LiteralPath $RootPath).Path

    $layouts = @(
        @{ AsiDir = Join-Path $full 'plugins';         DataDir = Join-Path $full 'plugins\gta6-custom-radio' },
        @{ AsiDir = Join-Path $full 'bin\plugins';     DataDir = Join-Path $full 'bin\plugins\gta6-custom-radio' },
        @{ AsiDir = Join-Path $full 'script-host';     DataDir = Join-Path $full 'script-host\gta6-custom-radio' },
        @{ AsiDir = Join-Path $full 'bin\script-host'; DataDir = Join-Path $full 'bin\script-host\gta6-custom-radio' },
        @{ AsiDir = $full;                             DataDir = Join-Path $full 'gta6-custom-radio' }
    )
    foreach ($l in $layouts) {
        $asiPath = Join-Path $l.AsiDir 'gta6-custom-radio.asi'
        $iniPath = Join-Path $l.DataDir 'radio.ini'
        if ((Test-Path -LiteralPath $asiPath -PathType Leaf) -or (Test-Path -LiteralPath $iniPath -PathType Leaf)) {
            return [PSCustomObject]@{
                Root    = $full
                AsiDir  = $l.AsiDir
                AsiPath = $asiPath
                DataDir = $l.DataDir
                IniPath = $iniPath
                Locales = Join-Path $l.DataDir 'locales'
            }
        }
    }
    return $null
}

function Find-ExistingInstallations {
    param([string]$ExplicitPath)
    $found = New-Object System.Collections.Generic.List[object]
    $seen = New-Object System.Collections.Generic.HashSet[string]([System.StringComparer]::OrdinalIgnoreCase)

    $searchRoots = New-Object System.Collections.Generic.List[string]
    if (-not [string]::IsNullOrWhiteSpace($ExplicitPath)) {
        $searchRoots.Add($ExplicitPath)
    } else {
        $searchRoots.Add($scriptDir)
        $parent = Split-Path -Parent $scriptDir
        if ($parent) { $searchRoots.Add($parent) }
        $searchRoots.Add((Get-Location).Path)

        foreach ($drv in [System.IO.DriveInfo]::GetDrives()) {
            if ($drv.DriveType -ne 'Fixed') { continue }
            $r = $drv.RootDirectory.FullName
            foreach ($rel in @(
                'Ports\Grand Theft Auto VI',
                'Games\Grand Theft Auto VI',
                'Jogos\Grand Theft Auto VI',
                'Program Files (x86)\Steam\steamapps\common\Grand Theft Auto VI',
                'SteamLibrary\steamapps\common\Grand Theft Auto VI'
            )) {
                $p = Join-Path $r $rel
                if (Test-Path -LiteralPath $p -PathType Container) { $searchRoots.Add($p) }
            }
        }
    }

    foreach ($root in $searchRoots) {
        $hit = Test-ModLayout -RootPath $root
        if ($hit -and $seen.Add($hit.DataDir)) {
            $found.Add($hit)
        }
    }
    return $found
}

function Get-InstallStatus {
    param($Target, $Payload)
    $dstLocale = Join-Path $Target.Locales 'pt-BR.json'
    $curAsiHash = Get-FileSha256 $Target.AsiPath
    $curLocHash = Get-FileSha256 $dstLocale
    $newAsiHash = if ($Payload) { Get-FileSha256 $Payload.Asi } else { $null }
    $newLocHash = if ($Payload) { Get-FileSha256 $Payload.Locale } else { $null }

    $asiChanged = ($null -ne $newAsiHash) -and ($curAsiHash -ne $newAsiHash)
    $locChanged = ($null -ne $newLocHash) -and ($curLocHash -ne $newLocHash)
    $isUpgrade  = ($null -ne $curLocHash)

    $state = if (-not $isUpgrade) {
        'FRESH'
    } elseif ($asiChanged -or $locChanged) {
        'UPGRADE'
    } else {
        'CURRENT'
    }

    return [PSCustomObject]@{
        State      = $state
        IsUpgrade  = $isUpgrade
        AsiChanged = $asiChanged
        LocChanged = $locChanged
        CurAsiHash = $curAsiHash
        CurLocHash = $curLocHash
        NewAsiHash = $newAsiHash
        NewLocHash = $newLocHash
    }
}

function Set-IniLanguagePtBr {
    param([string]$IniPath)
    if (-not (Test-Path -LiteralPath $IniPath -PathType Leaf)) {
        return 'MISSING'
    }
    $bytes = [System.IO.File]::ReadAllBytes($IniPath)
    $hasUtf8Bom = ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $text = if ($hasUtf8Bom) { $utf8NoBom.GetString($bytes, 3, $bytes.Length - 3) } else { $utf8NoBom.GetString($bytes) }

    $nl = if ($text.Contains("`r`n")) { "`r`n" } else { "`n" }
    $endsWithNl = $text.EndsWith("`n")
    $lines = if ($text.Length -eq 0) { @() } else { [regex]::Split($text, "\r?\n") }
    if ($endsWithNl -and $lines.Count -gt 0 -and $lines[$lines.Count - 1] -eq '') {
        $lines = $lines[0..($lines.Count - 2)]
    }

    $activeIdx = -1
    $commentedIdx = -1
    $status = 'ADDED'

    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^\s*language\s*=') {
            $activeIdx = $i
            break
        }
        if ($commentedIdx -lt 0 -and $lines[$i] -match '^\s*[;#]\s*language\s*=') {
            $commentedIdx = $i
        }
    }

    if ($activeIdx -ge 0) {
        if ($lines[$activeIdx] -match '^\s*language\s*=\s*pt-BR\s*$') {
            return 'UNCHANGED'
        }
        $lines[$activeIdx] = 'language=pt-BR'
        $status = 'UPDATED'
    } elseif ($commentedIdx -ge 0) {
        $lines[$commentedIdx] = 'language=pt-BR'
        $status = 'UNCOMMENTED'
    } else {
        $lines = @($lines) + 'language=pt-BR'
        $status = 'ADDED'
    }

    $newText = ($lines -join $nl) + $(if ($endsWithNl -or $lines.Count -gt 0) { $nl } else { '' })
    $outEnc = if ($hasUtf8Bom) { New-Object System.Text.UTF8Encoding($true) } else { $utf8NoBom }
    [System.IO.File]::WriteAllText($IniPath, $newText, $outEnc)
    return $status
}

function Save-BackupToDir {
    param($Target, [string]$BackupDir, [string]$Tag)
    New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
    $backedUp = New-Object System.Collections.Generic.List[string]
    if (Test-Path -LiteralPath $Target.AsiPath -PathType Leaf) {
        Copy-Item -LiteralPath $Target.AsiPath -Destination (Join-Path $BackupDir 'gta6-custom-radio.asi') -Force
        $backedUp.Add('gta6-custom-radio.asi')
    }
    if (Test-Path -LiteralPath $Target.IniPath -PathType Leaf) {
        Copy-Item -LiteralPath $Target.IniPath -Destination (Join-Path $BackupDir 'radio.ini') -Force
        $backedUp.Add('radio.ini')
    }
    $oldLocale = Join-Path $Target.Locales 'pt-BR.json'
    if (Test-Path -LiteralPath $oldLocale -PathType Leaf) {
        Copy-Item -LiteralPath $oldLocale -Destination (Join-Path $BackupDir 'pt-BR.json') -Force
        $backedUp.Add('pt-BR.json')
    }
    $meta = [PSCustomObject]@{
        Tag       = $Tag
        Timestamp = (Get-Date -Format 'yyyyMMdd-HHmmss')
        AsiPath   = $Target.AsiPath
        IniPath   = $Target.IniPath
        Locales   = $Target.Locales
        Files     = $backedUp
    }
    $meta | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $BackupDir 'backup-info.json') -Encoding UTF8
}

function Invoke-Backup {
    param($Target, [bool]$IsUpgrade)
    $origDir = Join-Path $Target.DataDir 'backup-pt-br-original'
    if (-not $IsUpgrade -and -not (Test-Path -LiteralPath $origDir -PathType Container)) {
        Save-BackupToDir -Target $Target -BackupDir $origDir -Tag 'original-en'
        return $origDir
    }
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $backupDir = Join-Path $Target.DataDir ("backup-pt-br-" + $stamp)
    Save-BackupToDir -Target $Target -BackupDir $backupDir -Tag 'upgrade'
    return $backupDir
}

function Install-Or-UpgradePtBr {
    param($Target, $Payload)
    $status = Get-InstallStatus -Target $Target -Payload $Payload
    $destLocale = Join-Path $Target.Locales 'pt-BR.json'

    Write-Host "  Pasta do mod : $($Target.DataDir)" -ForegroundColor Cyan
    if ($status.State -eq 'CURRENT') {
        Write-Host '  [INFO] Os arquivos da traducao PT-BR ja estao iguais aos deste pacote.' -ForegroundColor Yellow
        $iniStatus = Set-IniLanguagePtBr -IniPath $Target.IniPath
        if ($iniStatus -eq 'UNCHANGED') {
            Write-Host '  [OK] radio.ini ja estava com language=pt-BR. Nenhuma alteracao necessaria.' -ForegroundColor Green
        } else {
            Write-Host "  [OK] radio.ini atualizado ($iniStatus) para language=pt-BR." -ForegroundColor Green
        }
        Write-Host ''
        return
    }

    # 1. Backup inteligente:
    #    - Primeira vez: salva backup-pt-br-original (preserva o mod EN intacto mesmo apos varios upgrades)
    #    - Upgrades seguintes: salva backup-pt-br-AAAAMMDD-HHMMSS
    $backupDir = Invoke-Backup -Target $Target -IsUpgrade $status.IsUpgrade
    Write-Host "  [OK] Backup salvo em: $backupDir" -ForegroundColor Green

    # 2. Atualizar apenas o que mudou
    if ($status.AsiChanged) {
        if (-not (Test-Path -LiteralPath $Target.AsiDir -PathType Container)) {
            New-Item -ItemType Directory -Force -Path $Target.AsiDir | Out-Null
        }
        Copy-Item -LiteralPath $Payload.Asi -Destination $Target.AsiPath -Force
        Write-Host "  [OK] ASI atualizada: $($Target.AsiPath)" -ForegroundColor Green
    } else {
        Write-Host '  [OK] ASI ja estava atualizada (inalterada).' -ForegroundColor Gray
    }

    if ($status.LocChanged) {
        if (-not (Test-Path -LiteralPath $Target.Locales -PathType Container)) {
            New-Item -ItemType Directory -Force -Path $Target.Locales | Out-Null
        }
        Copy-Item -LiteralPath $Payload.Locale -Destination $destLocale -Force
        Write-Host "  [OK] Catalogo pt-BR.json atualizado: $destLocale" -ForegroundColor Green
    } else {
        Write-Host '  [OK] pt-BR.json ja estava atualizado (inalterado).' -ForegroundColor Gray
    }

    # 3. Garantir language=pt-BR sem tocar nas demais configuracoes do usuario
    $iniStatus = Set-IniLanguagePtBr -IniPath $Target.IniPath
    switch ($iniStatus) {
        'UNCHANGED'   { Write-Host '  [OK] radio.ini ja estava com language=pt-BR (suas configs preservadas).' -ForegroundColor Green }
        'UPDATED'     { Write-Host '  [OK] radio.ini atualizado para language=pt-BR.' -ForegroundColor Green }
        'UNCOMMENTED' { Write-Host '  [OK] Linha ;language=... ativada para language=pt-BR no radio.ini.' -ForegroundColor Green }
        'ADDED'       { Write-Host '  [OK] Linha language=pt-BR adicionada ao radio.ini.' -ForegroundColor Green }
        'MISSING'     { Write-Host '  [AVISO] radio.ini nao encontrado; abra o jogo uma vez e adicione language=pt-BR.' -ForegroundColor Yellow }
    }

    # 4. Verificacao SHA-256
    if ((Get-FileSha256 $Payload.Asi) -ne (Get-FileSha256 $Target.AsiPath) -or
        (Get-FileSha256 $Payload.Locale) -ne (Get-FileSha256 $destLocale)) {
        throw 'Falha na verificacao SHA-256 apos copia. Use a opcao [2] para restaurar o backup.'
    }

    Write-Host ''
    if ($status.IsUpgrade) {
        Write-Host '  Atualizacao da traducao PT-BR concluida e verificada!' -ForegroundColor Green
    } else {
        Write-Host '  Traducao PT-BR instalada e verificada com sucesso!' -ForegroundColor Green
    }
    Write-Host '  Inicie o jogo para carregar o novo catalogo.' -ForegroundColor White
    Write-Host ''
}

function Restore-BackupDir {
    param($Target, [string]$BackupDir)
    $name = Split-Path -Leaf $BackupDir
    $bakAsi = Join-Path $BackupDir 'gta6-custom-radio.asi'
    $bakIni = Join-Path $BackupDir 'radio.ini'
    $bakLoc = Join-Path $BackupDir 'pt-BR.json'

    if (Test-Path -LiteralPath $bakAsi -PathType Leaf) {
        Copy-Item -LiteralPath $bakAsi -Destination $Target.AsiPath -Force
        Write-Host "  [OK] ASI restaurada de $name." -ForegroundColor Green
    }
    if (Test-Path -LiteralPath $bakIni -PathType Leaf) {
        Copy-Item -LiteralPath $bakIni -Destination $Target.IniPath -Force
        Write-Host "  [OK] radio.ini restaurado de $name." -ForegroundColor Green
    }
    $destLocale = Join-Path $Target.Locales 'pt-BR.json'
    if (Test-Path -LiteralPath $bakLoc -PathType Leaf) {
        Copy-Item -LiteralPath $bakLoc -Destination $destLocale -Force
        Write-Host "  [OK] pt-BR.json restaurado de $name." -ForegroundColor Green
    } elseif (Test-Path -LiteralPath $destLocale -PathType Leaf) {
        Remove-Item -LiteralPath $destLocale -Force
        Write-Host "  [OK] pt-BR.json removido (nao existia antes do backup $name)." -ForegroundColor Green
    }
    Write-Host ''
    Write-Host '  Restauracao concluida com sucesso!' -ForegroundColor Green
    Write-Host ''
}

function Restore-BackupInteractive {
    param($Target, [bool]$PreferOriginal)
    $origDir = Join-Path $Target.DataDir 'backup-pt-br-original'
    $hasOrig = Test-Path -LiteralPath $origDir -PathType Container
    $upgrades = @(Get-ChildItem -LiteralPath $Target.DataDir -Directory -Filter 'backup-pt-br-2*' -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending)

    if (-not $hasOrig -and $upgrades.Count -eq 0) {
        Write-Host "  Nenhum backup encontrado em $($Target.DataDir)." -ForegroundColor Yellow
        return
    }
    if ($PreferOriginal -and $hasOrig) {
        Restore-BackupDir -Target $Target -BackupDir $origDir
        return
    }
    if ($upgrades.Count -gt 0) {
        Restore-BackupDir -Target $Target -BackupDir $upgrades[0].FullName
        return
    }
    Restore-BackupDir -Target $Target -BackupDir $origDir
}

try {
    Write-Header

    # CLI:
    #   Instalar-Traducao-PT-BR.bat /install  "C:\caminho\do\jogo"
    #   Instalar-Traducao-PT-BR.bat /upgrade  "C:\caminho\do\jogo"
    #   Instalar-Traducao-PT-BR.bat /restore  "C:\caminho\do\jogo"
    #   Instalar-Traducao-PT-BR.bat /original "C:\caminho\do\jogo"
    $mode = ''
    $explicitPath = ''
    if ($arg1 -in @('/install', '/upgrade', '/restore', '/original')) {
        $mode = $arg1.TrimStart('/').ToLowerInvariant()
        $explicitPath = $arg2
    } elseif (-not [string]::IsNullOrWhiteSpace($arg1)) {
        $explicitPath = $arg1
    }

    $found = @(Find-ExistingInstallations -ExplicitPath $explicitPath)
    $target = $null

    if ($found.Count -eq 1) {
        $target = $found[0]
    } elseif ($found.Count -gt 1) {
        Write-Host '  Instalacoes encontradas:' -ForegroundColor Yellow
        for ($i = 0; $i -lt $found.Count; $i++) {
            Write-Host "    [$($i + 1)] $($found[$i].DataDir)"
        }
        if ($mode -ne '') {
            $target = $found[0]
        } else {
            $pick = Read-Host '  Escolha o numero da instalacao'
            $n = 0
            if (-not [int]::TryParse($pick, [ref]$n) -or $n -lt 1 -or $n -gt $found.Count) {
                Write-Host '  Opcao invalida. Cancelado.' -ForegroundColor Red
                exit 1
            }
            $target = $found[$n - 1]
        }
    } else {
        Write-Host '  Nenhuma instalacao existente foi detectada automaticamente.' -ForegroundColor Yellow
        if ($mode -ne '') {
            Write-Host "  ERRO: instalacao nao encontrada em '$explicitPath'." -ForegroundColor Red
            exit 1
        }
        $manual = Read-Host '  Cole o caminho da pasta do jogo (ex.: E:\Ports\Grand Theft Auto VI) e pressione Enter'
        $manual = $manual.Trim().Trim('"')
        $target = Test-ModLayout -RootPath $manual
        if (-not $target) {
            Write-Host "  ERRO: gta6-custom-radio.asi ou radio.ini nao encontrados em '$manual'." -ForegroundColor Red
            exit 1
        }
    }

    if ($mode -eq 'restore') {
        Restore-BackupInteractive -Target $target -PreferOriginal $false
        exit 0
    }
    if ($mode -eq 'original') {
        Restore-BackupInteractive -Target $target -PreferOriginal $true
        exit 0
    }

    $payload = Find-Payload
    if ($mode -in @('install', 'upgrade')) {
        if (-not $payload) {
            Write-Host '  ERRO: arquivos de origem (gta6-custom-radio.asi e locales\pt-BR.json) nao encontrados.' -ForegroundColor Red
            exit 1
        }
        Install-Or-UpgradePtBr -Target $target -Payload $payload
        exit 0
    }

    $st = Get-InstallStatus -Target $target -Payload $payload
    Write-Host "  Instalacao : $($target.DataDir)" -ForegroundColor White
    switch ($st.State) {
        'FRESH'   { Write-Host '  Situacao   : Mod original detectado (pronto para instalar PT-BR)' -ForegroundColor Cyan }
        'UPGRADE' {
            $parts = @()
            if ($st.AsiChanged) { $parts += 'ASI' }
            if ($st.LocChanged) { $parts += 'pt-BR.json' }
            Write-Host "  Situacao   : Atualizacao disponivel ($($parts -join ' + '))" -ForegroundColor Yellow
        }
        'CURRENT' { Write-Host '  Situacao   : Ja esta atualizado com este pacote' -ForegroundColor Green }
    }
    Write-Host ''
    $opt1 = if ($st.IsUpgrade) { 'Atualizar traducao PT-BR (mantem backup original e configs)' } else { 'Fazer backup original, instalar PT-BR e configurar radio.ini' }
    Write-Host "  [1] $opt1"
    Write-Host '  [2] Restaurar ultimo backup de atualizacao'
    Write-Host '  [3] Voltar para o backup original (antes do PT-BR)'
    Write-Host '  [0] Sair'
    Write-Host ''
    $choice = Read-Host '  Opcao'
    switch ($choice.Trim()) {
        '1' {
            if (-not $payload) {
                Write-Host '  ERRO: arquivos de origem (gta6-custom-radio.asi e locales\pt-BR.json) nao encontrados.' -ForegroundColor Red
                exit 1
            }
            Install-Or-UpgradePtBr -Target $target -Payload $payload
        }
        '2' { Restore-BackupInteractive -Target $target -PreferOriginal $false }
        '3' { Restore-BackupInteractive -Target $target -PreferOriginal $true }
        '0' { Write-Host '  Operacao cancelada.' -ForegroundColor Gray }
        default { Write-Host '  Opcao invalida.' -ForegroundColor Red; exit 1 }
    }
} catch {
    Write-Host ''
    Write-Host "  ERRO: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
