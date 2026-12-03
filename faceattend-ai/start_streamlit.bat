@echo off
cd /d "%~dp0"
"%~dp0backend\.venv\Scripts\streamlit.exe" run "%~dp0streamlit_app.py" --server.port 8501
pause
