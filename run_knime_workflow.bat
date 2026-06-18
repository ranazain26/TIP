@echo off
REM =========================================================
REM run_knime_workflow.bat
REM ---------------------------------------------------------
REM Launches KNIME Analytics Platform 5.8.3 in HEADLESS batch
REM mode to execute your tender-cleaning workflow, then exits.
REM
REM EDIT THE TWO PATHS BELOW to match your machine:
REM   1. KNIME_EXE  -> where knime.exe is installed
REM   2. WORKFLOW   -> the folder containing your .knwf/workflow
REM      (the folder that has the "workflow.knime" file inside it,
REM       e.g. exported from KNIME or the project folder you built
REM       under your KNIME workspace)
REM =========================================================

setlocal

set "KNIME_EXE=D:\KNIME\knime.exe"
set "WORKFLOW=D:\UCP\TnT\project\epads_project\knime_workflow\EPADS_Cleaning_Workflow"
set "LOGFILE=D:\UCP\TnT\project\epads_project\knime_trigger_api\knime_run_log.txt"

echo ============================================== >> "%LOGFILE%"
echo Run started: %DATE% %TIME% >> "%LOGFILE%"

"%KNIME_EXE%" -nosplash -application org.knime.product.KNIME_BATCH_APPLICATION ^
  -workflowDir="%WORKFLOW%" ^
  -reset ^
  -noexit >> "%LOGFILE%" 2>&1

set EXITCODE=%ERRORLEVEL%

echo Run finished: %DATE% %TIME% with exit code %EXITCODE% >> "%LOGFILE%"
echo ============================================== >> "%LOGFILE%"

endlocal
exit /b %EXITCODE%
