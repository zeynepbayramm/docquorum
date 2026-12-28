@echo off
rem Repeats the evaluation on scanned versions of the 30 documents, with both teams.
rem Tesseract is not needed: the recognised text is part of the repository.
cd /d "%~dp0.."
set PYTHONUTF8=1
for %%T in (standard small) do (
  for %%Q in (good poor) do (
    .venv\Scripts\python evaluation\run_eval.py --set dataset_scan_%%Q --team %%T || goto failed
  )
  .venv\Scripts\python evaluation\compare_scans.py --team %%T || goto failed
)
echo.
echo FINISHED: the tables are in evaluation\results
pause
exit /b 0
:failed
echo.
echo STOPPED: see the message above. Running this file again continues where it stopped.
pause
exit /b 1
