@echo off
REM Deployment script for Code Documentation Generator (Windows)

REM Always run from the project root (one level above scripts\)
cd /d "%~dp0.."

echo ==========================================
echo Code Documentation Generator - Deployment
echo ==========================================
echo.

REM Check if SAM CLI is installed
sam --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: AWS SAM CLI is not installed
    echo Please install it from: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html
    exit /b 1
)

REM Check if AWS CLI is configured
aws sts get-caller-identity >nul 2>&1
if errorlevel 1 (
    echo ERROR: AWS CLI is not configured
    echo Please run: aws configure
    exit /b 1
)

echo [OK] Prerequisites check passed
echo.

REM Check if env.json has placeholder key
findstr /C:"your-anthropic-api-key-here" env.json >nul
if not errorlevel 1 (
    echo WARNING: env.json still contains placeholder API key
    echo Please update env.json with your actual Anthropic API key
    echo.
    set /p continue="Continue anyway? (y/n): "
    if /i not "%continue%"=="y" exit /b 1
)

echo Step 1: Building SAM application...
call sam build

if errorlevel 1 (
    echo [ERROR] Build failed
    exit /b 1
)

echo [OK] Build successful
echo.

echo Step 2: Deploying to AWS...
echo.

REM Check if samconfig.toml exists
if exist samconfig.toml (
    echo Using existing configuration...
    call sam deploy
) else (
    echo First-time deployment - using guided mode...
    call sam deploy --guided
)

if errorlevel 1 (
    echo [ERROR] Deployment failed
    exit /b 1
)

echo.
echo ==========================================
echo [OK] Deployment Successful!
echo ==========================================
echo.
echo Next steps:
echo 1. Copy the API URL from the output above
echo 2. Test it: python tests\test_deployed.py ^<API_URL^>
echo.

pause
