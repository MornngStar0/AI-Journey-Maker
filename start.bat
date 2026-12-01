@echo off
setlocal enabledelayedexpansion

set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"

echo ============================================================
echo   AI Journey Maker - Local Windows Launcher
echo ============================================================

if not exist "%ROOT_DIR%\services\api\.venv\Scripts\python.exe" (
    echo [ERROR] Python virtualenv not found at services\api\.venv
    echo Please create it first:
    echo   python -m venv services\api\.venv
    echo   services\api\.venv\Scripts\pip.exe install -r services\api\requirements.txt
    pause
    exit /b 1
)

where node >nul 2>&1
if errorlevel 1 (
    set "PATH=%PATH%;C:\Program Files\nodejs"
)

if not exist "%ROOT_DIR%\apps\web\node_modules" (
    echo [INFO] Installing frontend dependencies...
    pushd "%ROOT_DIR%\apps\web"
    call npm.cmd install --no-audit --no-fund
    popd
)

if not exist "%ROOT_DIR%\local_storage" mkdir "%ROOT_DIR%\local_storage"

echo [0/3] Clearing any previous listeners on ports 8000 and 3000...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":3000 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)

REM Local development defaults (override by setting environment variables before running)
if "%DATABASE_URL%"=="" set "DATABASE_URL=sqlite:///%ROOT_DIR:\=/%/services/api/local_dev.sqlite"
if "%STORAGE_BACKEND%"=="" set "STORAGE_BACKEND=local"
if "%LOCAL_STORAGE_PATH%"=="" set "LOCAL_STORAGE_PATH=%ROOT_DIR%\local_storage"
if "%CELERY_TASK_ALWAYS_EAGER%"=="" set "CELERY_TASK_ALWAYS_EAGER=true"
if "%AI_PROVIDER%"=="" set "AI_PROVIDER=local_dev"
if "%APP_ENV%"=="" set "APP_ENV=development"
if "%JWT_SECRET_KEY%"=="" set "JWT_SECRET_KEY=local-dev-secret-key-change-me-at-least-32-chars"
if "%CORS_ORIGINS%"=="" set "CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000"
if "%NEXT_PUBLIC_API_URL%"=="" set "NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1"
set "PYTHONPATH=%ROOT_DIR%;%ROOT_DIR%\services\api"

echo [1/3] Running database migrations (alembic upgrade head)...
pushd "%ROOT_DIR%\services\api"
"%ROOT_DIR%\services\api\.venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (
    popd
    echo [ERROR] Database migration failed.
    pause
    exit /b 1
)
popd

echo [2/3] Starting FastAPI Backend on http://localhost:8000 ...
start "AI Journey Maker - API (8000)" cmd /k "cd /d "%ROOT_DIR%\services\api" && "%ROOT_DIR%\services\api\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo [3/3] Starting Next.js Frontend on http://localhost:3000 ...
if exist "%ROOT_DIR%\apps\web\.next\BUILD_ID" (
    start "AI Journey Maker - Web (3000)" cmd /k "cd /d "%ROOT_DIR%\apps\web" && npm.cmd run start -- -p 3000"
) else (
    start "AI Journey Maker - Web (3000)" cmd /k "cd /d "%ROOT_DIR%\apps\web" && npm.cmd run dev -- -p 3000"
)

echo.
echo Waiting for servers to initialize...
timeout /t 4 /nobreak >nul
start "" "http://localhost:3000"

echo ============================================================
echo   AI Journey Maker is running!
echo   Web UI:   http://localhost:3000
echo   API Docs: http://localhost:8000/docs
echo   Run stop.bat to stop local servers.
echo ============================================================
endlocal
