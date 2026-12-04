# 一键构建 + 安装到手机（Windows / PowerShell）
#
# 用法：
#   .\tools\install_phone.ps1                  # 构建并安装 full release 到唯一连接的设备
#   .\tools\install_phone.ps1 -Flavor lite     # 换 flavor：full / lite / tiny / ocr
#   .\tools\install_phone.ps1 -SkipBuild       # 不构建，直接装已有的 APK
#   .\tools\install_phone.ps1 -Device 998f7aff # 多设备时指定序列号
#   .\tools\install_phone.ps1 -Debug           # 用 debug 包（默认 release）
param(
    [ValidateSet("full", "lite", "tiny", "ocr")]
    [string]$Flavor = "full",
    [string]$Device = "",
    [switch]$SkipBuild,
    [switch]$Debug,
    [switch]$NoLaunch
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    # ---- 1. adb ----
    $adb = (Get-Command adb -ErrorAction SilentlyContinue).Source
    if (-not $adb) {
        foreach ($p in @(
                "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe",
                "$env:ANDROID_HOME\platform-tools\adb.exe",
                "$env:ANDROID_SDK_ROOT\platform-tools\adb.exe")) {
            if (Test-Path $p) { $adb = $p; break }
        }
    }
    if (-not $adb) { throw "找不到 adb，请把 platform-tools 加进 PATH（或设置 ANDROID_HOME）" }

    # ---- 2. 设备 ----
    $lines = & $adb devices | Select-Object -Skip 1 | Where-Object { $_ -match "\sdevice$" }
    $serials = @($lines | ForEach-Object { ($_ -split "\s+")[0] })
    if ($serials.Count -eq 0) {
        throw "没有已授权的设备。请插上手机、打开 USB 调试，并在手机上点「允许」。"
    }
    if (-not $Device) {
        if ($serials.Count -gt 1) {
            throw "检测到多台设备：$($serials -join ', ')。用 -Device <序列号> 指定。"
        }
        $Device = $serials[0]
    } elseif ($serials -notcontains $Device) {
        throw "设备 $Device 不在线。当前：$($serials -join ', ')"
    }
    Write-Host "设备：$Device" -ForegroundColor Cyan

    # ---- 3. 构建 ----
    $buildType = if ($Debug) { "debug" } else { "release" }
    $apk = Join-Path $Root "app\build\outputs\apk\$Flavor\$buildType\app-$Flavor-$buildType.apk"

    if (-not $SkipBuild) {
        if (-not $env:JAVA_HOME) {
            foreach ($j in @("C:\Program Files\Java\jdk-22", "C:\Program Files\Android\Android Studio\jbr")) {
                if (Test-Path $j) { $env:JAVA_HOME = $j; break }
            }
        }
        $task = "assemble" + (Get-Culture).TextInfo.ToTitleCase($Flavor) +
                (Get-Culture).TextInfo.ToTitleCase($buildType)
        Write-Host "构建 $task …" -ForegroundColor Cyan
        & ".\gradlew" $task --console=plain
        if ($LASTEXITCODE -ne 0) { throw "Gradle 构建失败（exit $LASTEXITCODE）" }
    }

    if (-not (Test-Path $apk)) {
        throw "找不到 APK：$apk（先去掉 -SkipBuild 构建一次）"
    }
    $size = [math]::Round((Get-Item $apk).Length / 1MB, 1)
    Write-Host "安装 $apk（$size MB）…" -ForegroundColor Cyan

    # ---- 4. 安装 ----
    & $adb -s $Device install -r $apk
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "安装失败。常见原因：" -ForegroundColor Yellow
        Write-Host "  · 这个 flavor 的 APK 是旧的（versionCode 更低）→ 去掉 -SkipBuild 重新构建"
        Write-Host "  · 手机上是别的签名装的 → 先卸载：adb -s $Device uninstall com.rabbitc.subway"
        Write-Host "  APK：$apk"
        throw "adb install 失败（exit $LASTEXITCODE）"
    }

    $ver = (& $adb -s $Device shell dumpsys package com.rabbitc.subway |
            Select-String "versionName" | Select-Object -First 1)
    Write-Host "已安装：$($ver.ToString().Trim())" -ForegroundColor Green

    # ---- 5. 启动 ----
    if (-not $NoLaunch) {
        & $adb -s $Device shell "monkey -p com.rabbitc.subway -c android.intent.category.LAUNCHER 1" |
            Out-Null
        Write-Host "已启动 com.rabbitc.subway" -ForegroundColor Green
    }
}
finally {
    Pop-Location
}
