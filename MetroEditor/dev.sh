#!/bin/sh
# MetroEditor 一键启动（git bash）：后端(5174) + 前端(5173)
# Ctrl+C 会同时结束两个进程
cd "$(dirname "$0")" || exit 1

# 若已有编译产物，直接用现成 exe 起后端（免等编译）；否则 cargo run
if [ -f backend/target/debug/metro-editor-server.exe ]; then
    ./backend/target/debug/metro-editor-server.exe &
else
    cargo run --manifest-path backend/Cargo.toml &
fi
BACK_PID=$!

npm run dev &
FRONT_PID=$!

# 前端退出/Ctrl+C 时一并杀掉后端
trap 'kill $BACK_PID $FRONT_PID 2>/dev/null; exit 0' INT TERM

echo "MetroEditor: backend :5174 (pid $BACK_PID), frontend :5173 (pid $FRONT_PID)"
echo "打开 http://localhost:5173/"
wait
