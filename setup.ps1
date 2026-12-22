#Requires -Version 5.1
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitOperatingSystem) {
    throw '本脚本适用于 64 位 Windows。其他平台请参照 README.md。'
}

$projectRoot = (Resolve-Path -LiteralPath $PSScriptRoot).ProviderPath
$projectPrefix = $projectRoot.TrimEnd('\') + '\'
$frontend = Join-Path $projectRoot 'frontend'
$cache = Join-Path $projectRoot '.cache'
$venv = Join-Path $projectRoot '.venv'
$venvPython = Join-Path $venv 'Scripts\python.exe'
$bundledPython = Join-Path $venv 'base\python.exe'
$nodeVersion = '22.23.5'
$nodeName = "node-v$nodeVersion-win-x64"
$localNode = Join-Path $cache $nodeName

function Assert-ProjectDirectory([string]$Directory) {
    $resolved = (Resolve-Path -LiteralPath $Directory).ProviderPath
    $item = Get-Item -LiteralPath $resolved -Force
    if ($resolved -ne $Directory -or -not $resolved.StartsWith($projectPrefix, [StringComparison]::OrdinalIgnoreCase) -or
        -not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "无法确认项目目录 $Directory"
    }
}

function Invoke-SetupStep([string]$Program, [string[]]$CommandArguments, [string]$Failure) {
    & $Program @CommandArguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Failure (退出码 $LASTEXITCODE)"
    }
}

function Find-Python312([string]$Program, [string[]]$PrefixArguments = @()) {
    if (-not $Program -or -not (Test-Path -LiteralPath $Program -PathType Leaf)) { return }
    $probe = "import sys, sysconfig, venv, ensurepip; assert sys.version_info[:2] == (3, 12) and sysconfig.get_platform() == 'win-amd64'; print(sys._base_executable)"
    try {
        $base = & $Program @PrefixArguments -I -B -c $probe 2>$null
        if ($LASTEXITCODE -eq 0 -and $base -is [string] -and (Test-Path -LiteralPath $base -PathType Leaf)) {
            return (Resolve-Path -LiteralPath $base).ProviderPath
        }
    }
    catch { return }
}

function Find-Npm([string]$NodeFolder) {
    if (-not $NodeFolder) { return }
    $node = Join-Path $NodeFolder 'node.exe'
    $npm = Join-Path $NodeFolder 'npm.cmd'
    if (-not (Test-Path -LiteralPath $node -PathType Leaf) -or -not (Test-Path -LiteralPath $npm -PathType Leaf)) { return }
    try {
        $version = & $node --version 2>$null
        if ($LASTEXITCODE -eq 0 -and $version -match '^v(\d+)\.' -and [int]$Matches[1] -ge 22) {
            return $npm
        }
    }
    catch { return }
}

function Publish-Directory([string]$Incoming, [string]$Destination) {
    Assert-ProjectDirectory $Incoming
    if (-not $Incoming.StartsWith($work + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw "构建目录不在本次操作目录内 $Incoming"
    }
    Assert-ProjectDirectory (Split-Path -Parent $Destination)
    $previous = Join-Path $work ('previous-' + [Guid]::NewGuid().ToString('N'))
    if (Test-Path -LiteralPath $Destination) {
        Assert-ProjectDirectory $Destination
        [IO.Directory]::Move($Destination, $previous)
    }
    try {
        [IO.Directory]::Move($Incoming, $Destination)
    }
    catch {
        if (Test-Path -LiteralPath $previous) { [IO.Directory]::Move($previous, $Destination) }
        throw
    }
}

function Install-PortableRuntime([string]$Name, [string]$Url, [string]$Sha256,
                                 [string]$PackageFolder, [string]$Destination) {
    $archive = Join-Path $cache ($Name + '.zip')
    if (-not (Test-Path -LiteralPath $archive -PathType Leaf) -or
        (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $Sha256) {
        $download = Join-Path $work ($Name + '.zip')
        Write-Host "下载官方运行时 $Name"
        Invoke-WebRequest -Uri $Url -OutFile $download -UseBasicParsing -TimeoutSec 120
        if ((Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash -ne $Sha256) {
            throw "下载包 SHA-256 校验失败 $Name"
        }
        [IO.File]::Copy($download, $archive, $true)
    }
    $unpacked = Join-Path $work $Name
    Expand-Archive -LiteralPath $archive -DestinationPath $unpacked
    Publish-Directory (Join-Path $unpacked $PackageFolder) $Destination
}

$null = New-Item -ItemType Directory -Path $cache, $venv -Force
Assert-ProjectDirectory $cache
Assert-ProjectDirectory $venv
Assert-ProjectDirectory $frontend
$work = Join-Path $cache ('setup-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
$null = New-Item -ItemType Directory -Path $work
$previousPath = $env:Path
try {
    Write-Host '准备 Python 3.12 环境'
    $currentBase = Find-Python312 $venvPython
    if (-not $currentBase -or ((Test-Path -LiteralPath $bundledPython -PathType Leaf) -and $currentBase -ne $bundledPython)) {
        $config = Join-Path $venv 'pyvenv.cfg'
        $previousConfig = Join-Path $work 'pyvenv.cfg.backup'
        if (Test-Path -LiteralPath $config -PathType Leaf) {
            # Python also reads a pyvenv.cfg above the bundled interpreter.
            [IO.File]::Move($config, $previousConfig)
        }
        try {
            $basePython = Find-Python312 $bundledPython
            if (-not $basePython) {
                $basePython = Find-Python312 (Join-Path $projectRoot '.conda\retail\python.exe')
            }
            if (-not $basePython) {
                $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
                if ($launcher -and $launcher.Source -notlike '*\Microsoft\WindowsApps\*') {
                    $basePython = Find-Python312 $launcher.Source @('-3.12')
                }
            }
            if (-not $basePython) {
                $installed = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
                if ($installed -and $installed.Source -notlike '*\Microsoft\WindowsApps\*') {
                    $basePython = Find-Python312 $installed.Source
                }
            }
            if (-not $basePython) {
                Install-PortableRuntime 'python-3.12.10-win-x64' `
                    'https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg' `
                    '0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8' 'tools' (Split-Path -Parent $bundledPython)
                $basePython = Find-Python312 $bundledPython
            }
            if (-not $basePython) { throw '无法启动可用的 Python 3.12 x64 运行时' }
            Invoke-SetupStep $basePython @('-I', '-m', 'venv', '--without-pip', $venv) '创建 Python 项目环境失败'
        }
        catch {
            if (Test-Path -LiteralPath $previousConfig) { [IO.File]::Copy($previousConfig, $config, $true) }
            throw
        }
    }
    Invoke-SetupStep $venvPython @('-I', '-m', 'ensurepip', '--upgrade') '初始化 pip 失败'
    Invoke-SetupStep $venvPython @('-I', '-m', 'pip', 'install', '--disable-pip-version-check', '--cache-dir',
        (Join-Path $cache 'pip'), '-r', (Join-Path $projectRoot 'requirements-lock.txt')) '安装 Python 锁定依赖失败'
    Invoke-SetupStep $venvPython @('-I', '-m', 'pip', 'check') 'Python 依赖检查失败'

    Write-Host '准备 Node.js 和前端依赖'
    $npm = Find-Npm $localNode
    if (-not $npm) {
        $node = Get-Command node.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($node) { $npm = Find-Npm (Split-Path -Parent $node.Source) }
    }
    if (-not $npm) {
        Install-PortableRuntime $nodeName 'https://nodejs.org/download/release/v22.23.5/node-v22.23.5-win-x64.zip' `
            '4a191082e9706866830379d577d2cc8a50c776fcd9436a8d061b063ed0d9a0e3' $nodeName $localNode
        $npm = Find-Npm $localNode
    }
    if (-not $npm) { throw '无法启动带 npm 的 Node.js 运行时' }

    $env:Path = (Split-Path -Parent $npm) + [IO.Path]::PathSeparator + $previousPath
    $built = Join-Path $work 'dist'
    Invoke-SetupStep $npm @('--prefix', $frontend, 'ci', '--cache', (Join-Path $cache 'npm'), '--prefer-offline',
        '--no-audit', '--no-fund') '安装前端锁定依赖失败'
    Invoke-SetupStep $npm @('--prefix', $frontend, 'run', 'build', '--', $frontend, '--outDir',
        $built, '--configLoader', 'runner') '构建前端失败'
    if (-not (Test-Path -LiteralPath (Join-Path $built 'index.html') -PathType Leaf)) { throw '前端构建产物缺少 index.html' }
    Publish-Directory $built (Join-Path $frontend 'dist')
    Write-Host '环境已就绪。运行 .\start.ps1 启动平台。'
}
finally {
    $env:Path = $previousPath
    if (Test-Path -LiteralPath $work) {
        Assert-ProjectDirectory $work
        if ((Split-Path -Parent $work) -eq $cache) { [IO.Directory]::Delete($work, $true) }
    }
}
