# Invoice Data Extractor

Internal tool for reading supplier invoice PDFs, reviewing the extracted rows, and exporting them to the 21-column Excel workbook.

## Run it

Backend (from `backend`):

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python run.py
```

Frontend (from `frontend`):

```powershell
npm install
npm run dev
```

Open http://localhost:5173. The API listens on http://127.0.0.1:8000.

## Desktop app for the operations team

The ops install is a Windows app. They install it once. Later versions are published as GitHub releases, and the installed app asks before downloading them.

The repository is https://github.com/DevelopRB/Invoice-Extraction-app.

To publish an update, push a higher version tag:

```powershell
git tag v1.0.2
git push origin v1.0.2
```

GitHub Actions builds the installer and attaches it to that release. On each ops computer the open app shows **Update available**. They can also open **Help** and choose **Check for updates** if that notice does not appear. The installed version is shown in the sidebar and on the Help page. They can download the update then, or leave it until they restart. Invoice files stay in that computer's app data and are not replaced by the update.

If the app closes unexpectedly, the log folder on that computer contains `app.log`, `crash.log`, `backend.log`, and `backend-crash.log`. Help includes **Open log folder**. Those files record the failure. They do not include invoice amounts or buyer details.

The first install is the `Invoice Data Extractor Setup` file on the GitHub Releases page. Windows may ask them to choose **More info**, then **Run anyway**, because the installer is not code-signed.

On Upload, use **Use sample invoice** to process the Vellichor receipt and compare it with the expected order `4276859948`.

## OCR

Digital PDFs are read with PyMuPDF, then pdfplumber if that text is too thin. Scanned pages use Tesseract when it is installed. On Windows, install [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) and leave it on the default path, or set `TESSERACT_CMD` in `backend/.env`.

## Access

The server binds to localhost. Set `API_KEY` in `backend/.env` before exposing it on a network, then enter that same key in Settings. The key is kept in the browser and is not compiled into the frontend.

Uploaded PDFs are stored under `backend/data/uploads` with random filenames. Logs record invoice ids and statuses, not buyer details or amounts.
