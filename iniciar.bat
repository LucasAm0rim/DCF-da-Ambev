@echo off
setlocal
REM Abre o modelo DCF da Ambev no navegador (http://localhost:8501).
REM Requer o uv instalado: https://docs.astral.sh/uv/
cd /d "%~dp0"

REM Localiza o uv.exe e o chama pelo caminho completo. Isso evita falhas quando o PATH do
REM sistema contem entradas malformadas (por exemplo, aspas sobrando), que impedem o cmd
REM de encontrar programas pelo nome.
set "UV="
for /f "delims=" %%i in ('where uv.exe 2^>nul') do if not defined UV set "UV=%%i"
if not defined UV if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV=%USERPROFILE%\.local\bin\uv.exe"
if not defined UV if exist "%USERPROFILE%\.cargo\bin\uv.exe" set "UV=%USERPROFILE%\.cargo\bin\uv.exe"
if not defined UV (
  echo [ERRO] uv nao encontrado. Instale em https://docs.astral.sh/uv/
  pause
  exit /b 1
)

echo Preparando ambiente (a primeira execucao pode levar alguns minutos)...
"%UV%" sync --quiet || "%UV%" sync --quiet --system-certs || (
  echo [ERRO] Falha ao instalar dependencias.
  pause
  exit /b 1
)

echo.
echo Modelo disponivel em http://localhost:8501
echo Feche esta janela para encerrar.
REM Abre o navegador alguns segundos depois, quando o servidor estiver pronto.
start "" /b cmd /c "ping -n 6 127.0.0.1 >nul & start "" http://localhost:8501"
"%UV%" run streamlit run app.py --server.port 8501 --server.headless true
pause
