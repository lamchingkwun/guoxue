# Windows PowerShell 一键启动国学命理智能体（生产单进程模式，访问 http://127.0.0.1:8788）
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "[1/3] 创建 Python 虚拟环境并安装锁定依赖..." -ForegroundColor Cyan
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}

if (-not (Test-Path "knowledge_base\index\hybrid_index_v1.pkl")) {
    Write-Host "[2/3] 构建四大领域混合检索索引..." -ForegroundColor Cyan
    .\.venv\Scripts\python.exe scripts\build_index.py
}

if (-not (Test-Path "frontend\dist\index.html")) {
    Write-Host "[3/3] 构建 Vue 3 前端生产包..." -ForegroundColor Cyan
    Push-Location frontend
    npm install
    npm run build
    Pop-Location
}

Write-Host "启动国学命理智能体服务 -> http://127.0.0.1:8788" -ForegroundColor Green
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8788
