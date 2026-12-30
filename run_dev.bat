@echo off
rem 오류 메시지를 보면서 실행
chcp 65001 >nul
cd /d "%~dp0"
if not exist "%~dp0main.py" goto unzip
echo  오류를 보는 창이에요. 이 창을 닫으면 디맥냥이도 꺼져요. 평소에는 START.bat 이나 바탕화면 바로가기로 켜 주세요.
if exist "runtime\python.exe" (
  "runtime\python.exe" "main.py" --console
  pause
  exit /b 0
)
if not exist ".venv\Scripts\python.exe" goto none
".venv\Scripts\python.exe" "main.py" --console
pause
exit /b 0

:unzip
echo.
echo  압축을 먼저 풀어 주세요.
echo  zip 파일을 오른쪽 클릭하고 [압축 풀기]를 누른 다음, 풀린 폴더에서 다시 켜 주세요.
echo.
pause
exit /b 1

:none
echo.
echo  아직 설치하지 않았어요. INSTALL.bat 을 먼저 더블클릭해 주세요.
echo.
pause
exit /b 1
