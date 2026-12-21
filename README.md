# TalentLens

**A simple tool for recruiters.** Keep one base of candidates built from their CVs, describe a vacancy (or just paste its text), and get a ranked shortlist in which every point of the score is explained. Then move people through the hiring stages and see real analytics of your own hiring.

*Русская версия: [README.ru.md](README.ru.md)*

- **Works in your language.** The interface is available in 34 languages (English, Русский, Українська, Қазақ тілі, Oʻzbekcha, Кыргызча, Тоҷикӣ, Türkmen dili, Azərbaycan dili, ქართული, Հայերեն, Türkçe, Español, Français, Deutsch, Português, Italiano, Nederlands, Polski, Čeština, Română, Ελληνικά, العربية, فارسی, اردو, עברית, हिन्दी, বাংলা, ไทย, Bahasa Indonesia, Tiếng Việt, 中文, 日本語, 한국어) and opens in the language of the browser. Arabic, Persian, Urdu and Hebrew are shown right-to-left. CVs and vacancies can be written in any of them; about 80 world languages are recognised in CVs.
- **Your data stays with you.** Everything runs on your computer or your server. CVs are not sent to any outside service, there is no AI cloud behind it, and usage statistics are switched off.
- **No made-up data.** The app starts empty: everything you see is calculated from your own candidates.

## What it does

| Page | What HR does there |
|---|---|
| **Candidates** | Upload CVs (PDF, DOCX, DOC, ODT, RTF, TXT, HTML; many at once, or one ZIP archive with all of them). Name, contacts, job title, years of experience, skills and languages are read from each CV; you check and correct them before saving. Duplicates are skipped. Import a list from CSV or Excel. Search and filter, open a candidate's card (details, notes, history of stages, the original CV), change status in bulk, export to CSV. |
| **Vacancies** | Paste the vacancy text or upload it as a file and press *Extract requirements*: required skills, nice-to-have skills, languages with levels and minimum experience are filled in. Correct anything, add any skill by typing it, save. |
| **Find candidates** | Choose a vacancy and get a shortlist from the whole base, with a minimum score and how many to show. Each candidate shows what matched and what is missing. Tick the right people and move them to the next stage. Download the shortlist to Excel or CSV with the score broken down. **Blind screening** hides names, contacts and CV files, so people are judged only by skills, languages and experience. |
| **Analytics** | Hiring funnel, current statuses, time between stages, time to hire, results by source and by vacancy, new candidates per month. Filter by period and vacancy. |
| **Settings** | Your own skills and their spellings (for example a skill specific to your industry), backup and restore of the whole base, export, password and storage information. |

Hiring stages: *Applied → Screening → Interview → Offer → Hired*, and *Rejected* at any point.

## How the score works

The score is out of 100 and is built from simple rules you can check, not from a black box:

| Part | Weight | How it is counted |
|---|---|---|
| Required skills | 60 | share of the vacancy's required skills found in the CV |
| Nice-to-have skills | 10 | share of the nice-to-have skills found |
| Languages | 20 | full points for the required level or higher, half if the CV names the language without a level, none if the level is lower |
| Experience | 10 | full points if the candidate has at least the minimum years |

Only the parts the vacancy actually asks for count, and the total is rescaled to 100: a vacancy with no language requirement does not give everyone free language points. Skill spellings are matched through a dictionary ("MS Excel" = "Excel", "подбор персонала" = "Recruitment"); similar but different skills ("Power BI" and "Tableau") are not treated as the same. The weights are a reasonable starting point, not a scientific result: always look at the people, not only at the number.

## Start it on your computer

You need **Python 3.10 or newer** ([python.org/downloads](https://www.python.org/downloads/); on Windows tick *"Add python.exe to PATH"* during installation).

1. Download the project (on GitHub: **Code → Download ZIP**) and unpack it.
2. Start it:
   - **Windows:** double-click `start_windows.bat`.
   - **macOS:** double-click `start_mac_linux.command` (the first time: right-click → *Open*).
   - **Linux:** run `bash start_mac_linux.command`.
3. The first start takes a few minutes: it installs what the app needs into a `.venv` folder inside the project. Then the app opens in your browser at **http://localhost:8501**. Keep the black window open while you work; close it to stop the app.

The candidate base is saved in the `data` folder next to `app.py`. To move the app to another computer, copy the whole folder (or make a backup in *Settings* and restore it there).

<details>
<summary>The same by hand (for developers)</summary>

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
streamlit run app.py
pytest                           # about 300 tests
```
</details>

## Set a password

CVs contain personal data. Before adding real candidates, set a password; without one the app shows a warning and anyone who can open it sees the base.

- **On your computer:** copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and change the line `app_password = "change-me"`. This file is never uploaded to git.
- **With Docker or on a server:** set the environment variable `TALENTLENS_PASSWORD`.
- **Streamlit Community Cloud:** app *Settings → Secrets*, add `app_password = "your-password"`.

Restart the app after changing the password.

## Scanned CVs

Scans and photos of CVs (scanned PDF, JPG, PNG) are read by **Tesseract OCR**, a free program installed separately. Without it the app works as usual; only scans are reported as unreadable. *Settings → Scans and photos of CVs* shows whether it is installed.

- **Windows:** download the installer from [github.com/UB-Mannheim/tesseract/wiki](https://github.com/UB-Mannheim/tesseract/wiki) and run it. Under *Additional language data* tick the languages of your CVs (for example Russian, Uzbek, Kazakh), keep the suggested folder, then restart the app.
- **macOS:** with [Homebrew](https://brew.sh): `brew install tesseract tesseract-lang`.
- **Linux:** `sudo apt install tesseract-ocr tesseract-ocr-rus` (and `tesseract-ocr-<code>` for other languages).
- **Docker and Streamlit Community Cloud:** already included (`Dockerfile`, `packages.txt`).

The app finds the writing system of a page and how it is turned (a photo taken sideways is fine) by itself. Letters on a scan can be misread, so such CVs are marked *read from a scan or photo: check the details*.

## Run it for a team (server)

With Docker installed on the server:

```bash
echo "TALENTLENS_PASSWORD=choose-a-strong-password" > .env
docker compose up -d
```

The app is then at `http://SERVER-ADDRESS:8501`. The base is kept in the Docker volume `talentlens-data` and survives restarts and updates (`git pull && docker compose up -d --build`). If the app is reachable from the internet, put it behind HTTPS (for example with Caddy or nginx).

**Streamlit Community Cloud** works for a demo, but its files are not permanent: the base can disappear when the app restarts. If you use it, download a backup regularly (*Settings → Backup → Download backup*).

## Settings

| Setting | `.streamlit/secrets.toml` | Environment variable | Default |
|---|---|---|---|
| Password | `app_password` | `TALENTLENS_PASSWORD` | none (warning shown) |
| Where the base is kept | `data_dir` | `TALENTLENS_DATA_DIR` | `data/` next to `app.py` |
| Language when the browser's language is not available | `language` | `TALENTLENS_LANGUAGE` | `en` |

Anyone can switch the interface language in the sidebar; a link can also fix it, for example `http://localhost:8501/?lang=es`.

## Importing a list of candidates

On *Candidates → Import from a spreadsheet*, upload CSV or Excel. A `Name` column is required; others are optional: `Position, Email, Phone, Experience, Skills, Languages, Status, Source, Comment` (column names in several languages are understood, for example `ФИО`, `Nombre`, `姓名`). Skills and languages are separated by commas, for example `English (B2), Spanish (Native)`.

## Adding a skill or a language

- **A skill the app does not know:** *Settings → Your own skills*. Add the name and the spellings used in CVs, save, then press *Re-read saved CVs* to find it in candidates already in the base. No code needed. Built-in skills are in `talentlens/vocab.py`.
- **A new interface language:** copy `talentlens/locales/en.json` to a file named with the language code (for example `vi.json`), translate the texts on the right of each line (keep `{n}`-style placeholders and `**bold**` as they are), set `_language` to the language's own name and restart. `pytest` checks that no text is missing.

## Limitations

- CVs are read by rules, not by a language model. The name, job title and years of experience can be wrong, and only skills from the dictionary (built-in plus yours) are found. The built-in dictionary has about 190 skills: office, IT, finance, sales and marketing, HR, law, healthcare, teaching, hotels and restaurants, shops, building, factories and warehouses. Add your own in Settings. That is why everything read from a file can be checked and corrected before it is saved.
- Scans and photos are read only when Tesseract OCR is installed (see *Scanned CVs*). Handwriting is not read.
- Password-protected files cannot be read: save a copy without the password.
- One CV per file.
- The score compares listed skills, not how well someone used them. It helps to sort a large base; the decision is made by a person.

## Project structure

```
app.py                     entry point: pages and navigation
talentlens/
  text_extract.py          text from PDF, DOCX, DOC, ODT, RTF, HTML, TXT; unpacks ZIP archives
  ocr.py                   scans and photos, with Tesseract OCR if it is installed
  vocab.py                 skills, languages and levels in many languages
  cv_parser.py             CV text -> candidate fields
  job_parser.py            vacancy text -> requirements
  matching.py              the score
  storage.py               the base (SQLite): candidates, vacancies, stage history, CV files
  analytics.py             funnel and timings from the stage history
  i18n.py, locales/*.json  interface languages
  ui/                      the pages
tests/                     automatic tests; tests/fixtures/cvs has example CVs of fictional people
start_windows.bat, start_mac_linux.command   one-click start
Dockerfile, docker-compose.yml               server
packages.txt                                 system packages for Streamlit Community Cloud (OCR)
```
