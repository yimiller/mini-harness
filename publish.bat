@echo off
REM ============================================================
REM  publish.bat —— 一键把 mini-harness 发布到你的 GitHub
REM  用法：
REM    set GITHUB_TOKEN=github_pat_xxx
REM    publish.bat [你的用户名]   （默认 yimiller）
REM  仓库不存在会自动创建（public），然后 git push。
REM ============================================================
setlocal
set USER_NAME=%1
if "%USER_NAME%"=="" set USER_NAME=yimiller
if "%GITHUB_TOKEN%"=="" (
  echo [ERROR] 请先设置 GITHUB_TOKEN 环境变量，例如：set GITHUB_TOKEN=github_pat_xxx
  exit /b 1
)
set REPO_NAME=mini-harness

echo [1/3] 创建 GitHub 仓库 %USER_NAME%/%REPO_NAME% ...
curl -s -X POST -H "Authorization: token %GITHUB_TOKEN%" ^
  -H "Accept: application/vnd.github+json" -H "Content-Type: application/json" ^
  -d "{\"name\":\"%REPO_NAME%\",\"description\":\"最简 agent harness 新人教程：一个脚本 + 六个关卡\",\"public\":true,\"auto_init\":false}" ^
  https://api.github.com/user/repos > .repo_resp.json
findstr /C:"\"html_url\"" .repo_resp.json >nul && echo     仓库已存在或创建成功 || echo     [warn] 创建返回：
type .repo_resp.json | findstr /C:"message" && echo     （若提示 name already exists，说明仓库已存在，继续推送即可）
del /q .repo_resp.json >nul 2>nul

echo [2/3] 配置 remote ...
git remote remove origin >nul 2>nul
git remote add origin https://%GITHUB_TOKEN%@github.com/%USER_NAME%/%REPO_NAME%.git

echo [3/3] 推送 ...
git push -u origin main

echo.
echo 完成：https://github.com/%USER_NAME%/%REPO_NAME%
endlocal
