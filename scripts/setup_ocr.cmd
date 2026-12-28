@echo off
rem Installs Tesseract and its Turkish and English language data, for scans and photos.
cd /d "%~dp0.."
if exist "C:\Program Files\Tesseract-OCR\tesseract.exe" goto languages
winget install --exact --id UB-Mannheim.TesseractOCR || goto failed
:languages
if not exist data\tessdata mkdir data\tessdata
for %%L in (tur eng) do (
  curl --fail --location --output data\tessdata\%%L.traineddata https://github.com/tesseract-ocr/tessdata_fast/raw/main/%%L.traineddata || goto failed
)
.venv\Scripts\docquorum read examples\invoice_scan_tr.jpg || goto failed
echo.
echo FINISHED: the text above was recognised from a picture.
pause
exit /b 0
:failed
echo.
echo STOPPED: see the message above.
pause
exit /b 1
