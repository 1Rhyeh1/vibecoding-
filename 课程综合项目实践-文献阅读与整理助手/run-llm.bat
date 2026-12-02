@echo off
chcp 65001 >nul
if "%LIT_LLM_API_KEY%"=="" set /p LIT_LLM_API_KEY=Enter DeepSeek API Key: 
set LIT_LLM_BASE_URL=https://api.deepseek.com/v1
set LIT_LLM_MODEL=deepseek-flash
set LIT_LLM_TIMEOUT=60
echo Starting with DeepSeek LLM enhancement...
python run.py
pause