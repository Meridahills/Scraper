# KOL Contact Finder (Desktop App)

This app helps you scan social media profiles and extract contact details with a simple paste-and-click flow.

## ✅ Fast start (run the app)

```bash
pip install -r requirements.txt
python app.py
```

## ✅ Download the project

### Option 1: Download as ZIP (no coding needed)
1. Click the green **Code** button on the GitHub page.
2. Choose **Download ZIP**.
3. Unzip the file anywhere (Desktop is fine).

### Option 2: Download with Git (if you already have Git)
```bash
git clone <REPO_URL_HERE>
```

## ✅ Build a Windows `.exe`

### 1) Install the build tool

```bash
pip install -r requirements-dev.txt
```

### 2) Create the executable

```bash
pyinstaller --noconfirm --onefile --windowed --name "KOL Contact Finder" app.py
```

### 3) Find your `.exe`

After it finishes, your app is here:

```
dist/KOL Contact Finder.exe
```

## Troubleshooting

If the `pyinstaller` command isn’t found, make sure it installed correctly:

```bash
python -m PyInstaller --noconfirm --onefile --windowed --name "KOL Contact Finder" app.py
```
