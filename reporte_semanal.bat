@echo off
rem Genera el Excel de la semana pasada en la carpeta reportes\
cd /d "%~dp0"
.venv\Scripts\python report.py %*
