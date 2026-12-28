@echo off
rem Runs both teams and compares them. Usage: scripts\evaluate.cmd [dev_dataset or dataset]
cd /d "%~dp0.."
set PYTHONUTF8=1
set DOCS=%1
if "%DOCS%"=="" set DOCS=dev_dataset
ollama pull qwen3.5:2b || goto failed
ollama pull gemma4:e2b || goto failed
ollama pull ministral-3:3b || goto failed
.venv\Scripts\python evaluation\run_eval.py --set %DOCS% --team standard || goto failed
.venv\Scripts\python evaluation\run_eval.py --set %DOCS% --team small || goto failed
.venv\Scripts\python evaluation\compare_teams.py --set %DOCS% || goto failed
echo.
echo FINISHED: the tables are in evaluation\results
pause
exit /b 0
:failed
echo.
echo STOPPED: see the message above. Running this file again continues where it stopped.
pause
exit /b 1
