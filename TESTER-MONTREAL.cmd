@echo off
setlocal
cd /d "%~dp0"
echo BERNY TV - Verification locale depuis Montreal
echo Ce test ne transmet aucune information sur ton adresse ni ton reseau domestique.
echo Les sources video et le guide sont consultes comme lors d'une lecture normale.
echo Les resultats restent dans le dossier MONTREAL.
where ffprobe >nul 2>nul || (
  echo FFmpeg / ffprobe doit etre installe et accessible dans PATH.
  echo Source officielle : https://ffmpeg.org/download.html
  pause
  exit /b 1
)
where py >nul 2>nul
if not errorlevel 1 (
  py -3 build.py --local --workers 6 --output MONTREAL
) else (
  python build.py --local --workers 6 --output MONTREAL
)
if errorlevel 1 (
  echo Le controle a echoue. Aucune modification de ta playlist GitHub.
  pause
  exit /b 1
)
echo Termine. Envoie le fichier MONTREAL\montreal-local.csv dans ChatGPT pour mettre a jour BERNY TV.
echo Ton rapport ne contient que des identifiants, empreintes des URL, dates et resultats.
explorer "%~dp0MONTREAL"
pause
