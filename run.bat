@echo off
rem AlphaGUARD Monitor launcher (venv pythonw = no console window)
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" run.py
