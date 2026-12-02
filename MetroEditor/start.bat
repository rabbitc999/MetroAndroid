@echo off
rem MetroEditor 一键启动：后端(5174) + 前端(5173) + 打开浏览器
rem 前提：cargo 在 PATH（或已编译过 backend/target/debug/metro-editor-server.exe）
cd /d %~dp0

rem 若已有编译产物，直接用现成 exe 起后端（免等编译）；否则 cargo run
if exist "backend\target\debug\metro-editor-server.exe" (
    start "MetroEditor Backend" cmd /k "backend\target\debug\metro-editor-server.exe"
) else (
    start "MetroEditor Backend" cmd /k "cargo run --manifest-path backend\Cargo.toml"
)

start "MetroEditor Frontend" cmd /k "npm run dev"

rem 等前端起来再开浏览器
timeout /t 3 /nobreak >nul
start http://localhost:5173/
