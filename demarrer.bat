@echo off
rem Double-clic : installe ce qui manque, demarre le programme et ouvre la page.
rem Pour un autre dossier de donnees : demarrer.bat data\essai
cd /d "%~dp0"
python -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>nul
if errorlevel 1 echo Python 3.11 ou plus recent est necessaire : https://www.python.org/downloads/ & pause & exit /b 1
python -c "import fastapi, httpx, numpy, PIL, fitz, multipart, rapidocr_onnxruntime, uvicorn" 2>nul
if errorlevel 1 python -m pip install -r requirements.txt || (pause & exit /b 1)
set COMPTA_OPEN=1
echo La page s'ouvre dans quelques secondes. Sinon : http://127.0.0.1:8765
echo Laissez cette fenetre ouverte. Fermez-la pour arreter le programme.
python -m compta.app %*
pause
