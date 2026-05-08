# CLAUDE.md — Epoch AI Trajectory Data Collection System

## What This Project Does

Automated pipeline that scrapes ZIP datasets from [epoch.ai/data/](https://epoch.ai/data/), downloads them, and extracts the contents into organized timestamped folders. It collects three datasets: **AI Models**, **AI Benchmarking** (labeled "AI Capabilities" on the site), and **Machine Learning Hardware**.

## Project Structure

```
EpochaAI_Trajectory_Runbook/
├── orchestrator.py          # Entry point — runs the 3-step pipeline
├── scraper.py               # Selenium-based downloader (dynamic discovery)
├── parser.py                # ZIP extraction and file organization
├── config.py                # All configuration, selectors, targets
├── logger_setup.py          # Logging to console + timestamped file
├── requirements.txt         # selenium, requests, webdriver-manager, tqdm
├── project_information/     # Reference HTML samples from Epoch AI site
│   ├── informationnew.txt   # Notes on current site structure + selector guidance
│   └── sample2.txt          # Full HTML snapshot of epoch.ai/data/ page
├── downloads/               # Downloaded ZIPs (timestamped subfolders)
├── output/                  # Extracted data (timestamped + latest/)
│   ├── YYYYMMDD_HHMMSS/
│   │   ├── aimodels-mlhardware/   # AI Models + ML Hardware combined
│   │   └── benchmark/             # Benchmarking data
│   └── latest/                    # Always mirrors most recent run
└── logs/                    # Execution logs (timestamped subfolders)
```

## How to Run

```bash
pip install -r requirements.txt
python orchestrator.py
```

Requires Chrome browser installed. ChromeDriver is managed automatically by `webdriver-manager`.

## Pipeline Flow

```
orchestrator.py
  │
  ├─ Step 1: Download
  │    EpochAIDownloader.download_files()
  │    → open browser → dismiss cookies → scroll → discover ZIP links
  │    → match to targets → click to download → fallback to HTTP if needed
  │    → returns list of {title, key, filename, file_path, output_folder}
  │
  ├─ Step 2: Extract
  │    EpochAIParser.parse_downloads(downloaded_files)
  │    → create dirs → extract ZIPs → resolve README conflicts
  │    → output to timestamped/ + latest/
  │    → returns {extraction_results, summary}
  │
  └─ Step 3: Print summary and exit
```

Exit codes: `0` success, `1` error, `130` user interrupt (Ctrl+C).

## Key Design: Dynamic Scraping (Resilient to Site Redesigns)

The site has changed its HTML structure multiple times. The scraper avoids hardcoding specific CSS selectors/IDs by using a **fallback chain** approach:

### Cookie Consent
Tries in order:
1. `div.cookie-popup` → `div.cookie-actions button.button-primary` (current 2026 structure)
2. `[class*="cookie"]` → any button inside (wildcard)
3. `div#cookie-notice` → `button#cookie-notice-accept` (legacy)
4. Broad search: any `<button>` on page with text matching "Accept All", "Accept", "Agree", "OK", "Got it"
5. Continues silently if no cookie dialog found

### Download Discovery
Does NOT rely on a section ID or specific container class. Instead:
1. Finds all `<a href="...*.zip" download>` links on the page (most stable signal)
2. Fallback: `<a href="...*.zip">` without download attribute
3. Fallback: scoped `div.download a[href$=".zip"]`

### Target Matching (how it knows which ZIP is which)
**Primary**: URL pattern — checks if `ai_models.zip`, `benchmark_data.zip`, or `ml_hardware.zip` appears in the href. This is the most reliable because filenames rarely change even when the page layout changes.

**Secondary**: Keyword matching — checks the visible title text near the link against keywords like "benchmark", "ai capabilities", "machine learning hardware".

### Download Execution
1. Click the matched link element (with JS click fallback if intercepted)
2. Wait for file to appear in download directory (30s timeout)
3. If click fails → fall back to direct HTTP GET via `requests`
4. If target not found on page → try direct URL `/data/{filename}` as last resort

---

## Shared Data Structures

### Download info dict (passed from scraper to parser)

```python
{
    'title': 'AI Models',                           # Display name
    'key': 'AI_MODELS',                             # Config key
    'filename': 'ai_models.zip',                    # Saved filename
    'file_path': 'C:/.../downloads/20260508/ai_models.zip',  # Absolute path
    'output_folder': 'aimodels-mlhardware'          # Target extraction folder
}
```

### Extraction result dict (returned by parser)

```python
{
    'extraction_results': [
        {'title': 'AI Models', 'output_folder': 'aimodels-mlhardware', 'file_count': 5},
        {'title': 'AI Benchmarking', 'output_folder': 'benchmark', 'file_count': 53},
        {'title': 'Machine Learning Hardware', 'output_folder': 'aimodels-mlhardware', 'file_count': 2}
    ],
    'summary': {
        'aimodels-mlhardware': 7,   # Combined file count
        'benchmark': 53
    }
}
```

---

## File-by-File Function Reference

### orchestrator.py

Entry point. Coordinates the download → extract → report pipeline.

#### `print_banner()`
Prints ASCII welcome banner with project title to console.

#### `print_configuration()`
Prints current runtime config: target dataset names (from `DOWNLOAD_TARGETS`), source URL, output/download paths, and timestamp.

#### `main()` — primary entry point
1. Calls `setup_logging()` to initialize logger
2. Prints banner and configuration
3. **Step 1**: Creates `EpochAIDownloader()`, calls `download_files()`. If result is empty, prints error and exits with code `1`.
4. **Step 2**: Creates `EpochAIParser()`, calls `parse_downloads(downloaded_files)`. If `extraction_results` is empty, exits with code `1`.
5. **Step 3**: Prints summary — file counts, dataset names, folder structure, output paths.
6. Returns `0` on success.
7. Catches `KeyboardInterrupt` → exits `130`. Catches any other exception → logs traceback, exits `1`.

---

### scraper.py — Class `EpochAIDownloader`

Downloads ZIP files from Epoch AI using Selenium with dynamic discovery.

#### Instance variables
- `self.driver` — Selenium Chrome WebDriver instance (None until `setup_driver()`)
- `self.download_dir` — Absolute path to timestamped download directory
- `self.logger` — Module-level logger

#### `setup_driver()`
Initializes Chrome WebDriver.
- Creates download directory from `config.DOWNLOAD_DIR`
- Sets Chrome prefs: auto-download to that directory, no prompts, safebrowsing on
- Adds flags: `--no-sandbox`, `--disable-dev-shm-usage`, `--window-size=1920,1080`
- If `config.HEADLESS_MODE`: adds `--headless` and `--disable-gpu`
- Sets page load timeout to `config.WAIT_TIMEOUT` (20s)

#### `navigate_to_page()`
Loads `config.BASE_URL` in browser, waits `config.PAGE_LOAD_DELAY` (3s) for JS to settle.

#### `handle_cookie_consent()` → `bool`
Dismisses cookie dialog using multi-tier fallback. Returns `True` if accepted, `False` if not found.
- **Tier 1**: Iterates `config.COOKIE_SELECTORS` (list of `{popup, accept}` CSS selector pairs). For each: waits for popup via `EC.presence_of_element_located`, checks `is_displayed()`, tries paired accept button CSS, falls back to `_click_accept_button_by_text()`.
- **Tier 2**: Scans ALL `<button>` elements on page, clicks first one whose `.text` contains any string from `config.COOKIE_ACCEPT_TEXTS`.
- **Tier 3**: Logs warning, returns `False` (non-blocking — pipeline continues).
- Handles `TimeoutException`, `NoSuchElementException`, `StaleElementReferenceException` gracefully.

#### `_click_accept_button_by_text(container)` → `bool`
Helper. Finds all `<button>` inside a container element, clicks first whose text matches `config.COOKIE_ACCEPT_TEXTS`. Returns `True` if clicked, `False` otherwise.

#### `scroll_to_downloads()` → `bool`
Scrolls page so download links are visible. **Non-blocking** — always returns `True`.
- **Try 1**: For each selector in `config.DOWNLOAD_LINK_SELECTORS`, find elements. If found, `scrollIntoView()` on the first one, wait 2s.
- **Try 2**: Scroll to page bottom via `window.scrollTo()`, wait 3s.
- **Try 3**: Try known section IDs (`download-our-data`, `downloads`, `data-downloads`) by `find_element(By.ID)`.

#### `_discover_zip_links()` → `list[dict]`
Finds all ZIP download links on the page. Returns list of `{element, href, title}`.
- Iterates `config.DOWNLOAD_LINK_SELECTORS`, uses first selector that returns results.
- For each `<a>` element: extracts `href`, skips if no `.zip` in it, calls `_extract_title_near()` for display title.
- Deduplicates by href. Logs count and each link at DEBUG level.

#### `_extract_title_near(link_element)` → `str`
Extracts a human-readable title near a download link by walking up the DOM.
- **Strategy 1** (current site): Walk up to 4 parent levels, look for `span.trim` elements. Return first text > 2 chars.
- **Strategy 2** (legacy): Walk up to 4 parent levels, look for `h3`, `h4`, `h2` tags. Return first non-empty text.
- **Strategy 3** (URL fallback): Parse filename from href, replace underscores with spaces, title-case it. E.g. `/data/ai_models.zip` → `"Ai Models"`.

#### `_match_link_to_target(link_info)` → `(key, target)` or `(None, None)`
Matches a discovered link to a `config.DOWNLOAD_TARGETS` entry.
- **Pass 1 (URL pattern)**: For each target, checks if `target['url_pattern']` (e.g. `ai_models.zip`) appears in the link's href. Most reliable.
- **Pass 2 (keywords)**: For each target, checks if any string in `target['keywords']` appears in the link's title or href. Catches renamed titles like "AI Capabilities" matching keyword "benchmark".

#### `download_by_clicking(element, title, filename)` → `str|None`
Clicks a Selenium element to trigger download. Returns file path or None.
- **Cache check**: If `filename` already exists in download dir and is >10KB, returns it immediately.
- Scrolls element into view, attempts `.click()`. If `ElementClickInterceptedException`, retries with `execute_script("arguments[0].click()")`.
- Polls download directory every 0.5s for up to 30s (`DOWNLOAD_WAIT_TIME * 3`).
- Skips temp files (`.crdownload`, `.tmp`, `.part`).
- If new `.zip` file appears and is >10KB: if filename doesn't match expected, renames it. Returns path.
- Returns `None` on timeout.

#### `download_file_direct(download_info)` → `str|None`
HTTP GET fallback using `requests`. Accepts dict with `title`, `filename`, and `href` or `url`.
- **Cache check**: Same as above.
- Converts relative URLs to absolute (prepends `https://epoch.ai`).
- Streams response with 60s timeout, writes in 8KB chunks.
- Validates file >10KB. Deletes if too small. Returns path or None.

#### `find_and_click_downloads()` → `list[dict]`
**Main download orchestrator**. Returns list of download info dicts.
1. Calls `_discover_zip_links()`. If empty, calls `_log_page_debug_info()` and returns `[]`.
2. Iterates discovered links, calls `_match_link_to_target()` for each. Builds `matched` dict keyed by target key (deduped — first match per target wins).
3. For each matched target: tries `download_by_clicking()`, falls back to `download_file_direct()`.
4. For any targets NOT found on page: tries direct URL fallback using `target['url']` from config.
5. Appends successful downloads to result list with keys: `title`, `key`, `filename`, `file_path`, `output_folder`.

#### `_log_page_debug_info()`
Called when no ZIP links are found. Logs (at DEBUG level):
- All `<a>` hrefs containing "zip" or "download"
- Current page title and URL
- All element IDs found on page (`section` and `div[id]`)

#### `download_files()` → `list[dict]`
**Entry point** called by orchestrator. Full browser lifecycle in a `try/finally`.
1. `setup_driver()` → `navigate_to_page()` → `handle_cookie_consent()` → `scroll_to_downloads()`
2. Calls `find_and_click_downloads()`
3. Prints download count summary
4. `finally`: quits driver, logs "Browser closed"

#### Legacy wrappers (backward compatibility)
- `scroll_to_download_section()` → calls `scroll_to_downloads()`
- `get_download_links()` → calls `_discover_zip_links()`, returns `[{title, url}]`
- `filter_target_downloads(all_downloads)` → filters by `url_pattern` in URL

#### Standalone `main()`
Test harness. Creates downloader, runs `download_files()`, prints results.

---

### parser.py — Class `EpochAIParser`

Extracts ZIP files and organizes into timestamped + latest folder structure.

#### Instance variables
- `self.debug` — `config.DEBUG_MODE` (bool)
- `self.logger` — Module-level logger

#### `create_output_directories()`
Creates the full folder tree:
```
output/{RUN_TIMESTAMP}/aimodels-mlhardware/
output/{RUN_TIMESTAMP}/benchmark/
output/latest/aimodels-mlhardware/
output/latest/benchmark/
```
Uses `config.OUTPUT_DIR`, `config.LATEST_OUTPUT_DIR`, and `config.OUTPUT_FOLDERS` keys.

#### `extract_zip_file(zip_path, output_folder_name, dataset_key=None)` → `list[str]`
Extracts one ZIP to both timestamped and latest folders. Returns list of extracted file paths.

**Parameters:**
- `zip_path` (str) — Full path to the ZIP file
- `output_folder_name` (str) — `'aimodels-mlhardware'` or `'benchmark'`
- `dataset_key` (str, optional) — `'AI_MODELS'`, `'ML_HARDWARE'`, or `'AI_BENCHMARKING'`. Used for README conflict renaming.

**README conflict logic:**
If extracting a `readme.md` and one already exists in the target folder:
- `ML_HARDWARE` → renamed to `README_ml_hardware.md`
- `AI_MODELS` → renamed to `README_ai_models.md`
- Other → renamed to `README_{key_lowercase}.md`

When renaming: extracts to a `tempfile.mkdtemp()` first, then `shutil.move()` to final path with new name.

Each file is also copied to the `latest/` mirror folder via `shutil.copy2()`.

Returns `[]` on `BadZipFile` or other errors.

#### `handle_readme_conflicts()`
Post-extraction safety net. Walks `aimodels-mlhardware/` folder looking for multiple `readme.md` files. If >1 found, renames all except the first to `README_ml_hardware.md`. Applies renaming to both timestamped and latest folders (using string path replacement).

#### `get_extraction_summary()` → `dict`
Returns `{folder_name: file_count}` for each folder in `config.OUTPUT_FOLDERS`. Counts recursively with `os.walk()`.

#### `parse_downloads(downloaded_files)` → `dict`
**Entry point** called by orchestrator.

**Parameter:** `downloaded_files` — list of dicts from scraper, each with `file_path`, `output_folder`, `title`, and optionally `key`.

**Flow:**
1. `create_output_directories()`
2. For each file: calls `extract_zip_file(zip_path, output_folder, dataset_key)`. Appends `{title, output_folder, file_count}` to `extraction_results` if successful.
3. `handle_readme_conflicts()`
4. `get_extraction_summary()`
5. Returns `{'extraction_results': [...], 'summary': {...}}`

#### Standalone `main()`
CLI test harness: `python parser.py <zip_file> [output_folder]`. Creates fake download info and runs `parse_downloads()`.

---

### config.py

All configuration in one place. No functions — just module-level variables.

#### Data Source
| Variable | Value | Purpose |
|----------|-------|---------|
| `BASE_URL` | `'https://epoch.ai/data/'` | Target page URL |
| `PROVIDER_NAME` | `'Epoch AI'` | Data provider name |
| `DATASET_NAME` | `'EPOCHAI_TRAJECTORY'` | Internal dataset identifier |
| `COUNTRY` | `'United States'` | Data source country |

#### Timestamping
| Variable | Value | Purpose |
|----------|-------|---------|
| `RUN_TIMESTAMP` | Auto-generated `YYYYMMDD_HHMMSS` | Unique run identifier |
| `USE_TIMESTAMPED_FOLDERS` | `True` | Each run gets separate output dir |

#### Cookie Selectors (ordered fallback list)
```python
COOKIE_SELECTORS = [
    {'popup': 'div.cookie-popup', 'accept': 'div.cookie-actions button.button-primary'},  # Current 2026
    {'popup': '[class*="cookie"]', 'accept': '[class*="cookie"] button'},                  # Wildcard
    {'popup': 'div#cookie-notice', 'accept': 'button#cookie-notice-accept'},               # Legacy
]
COOKIE_ACCEPT_TEXTS = ['accept all', 'accept', 'agree', 'ok', 'got it']
```

#### Download Link Selectors (ordered fallback list)
```python
DOWNLOAD_LINK_SELECTORS = [
    'a[href$=".zip"][download]',       # Best: has download attribute
    'a[href$=".zip"]',                 # Any .zip link
    'div.download a[href$=".zip"]',    # Scoped to download containers
]
```

#### Legacy SELECTORS dict
Still exists for backward compatibility. Not used by the primary scraper flow.

#### Download Targets
```python
DOWNLOAD_TARGETS = {
    'AI_MODELS': {
        'title': 'AI Models',              # Display name for logging
        'url_pattern': 'ai_models.zip',    # PRIMARY match: this string in href
        'keywords': ['ai models', 'ai_models'],  # SECONDARY match: fuzzy title
        'filename': 'ai_models.zip',       # What to save the file as
        'url': '/data/ai_models.zip',      # Direct URL fallback (last resort)
        'output_folder': 'aimodels-mlhardware'  # Extraction destination
    },
    'AI_BENCHMARKING': {
        'title': 'AI Benchmarking',
        'url_pattern': 'benchmark_data.zip',
        'keywords': ['benchmark', 'ai capabilities', 'ai_capabilities'],
        'filename': 'benchmark_data.zip',
        'url': '/data/benchmark_data.zip',
        'output_folder': 'benchmark'
    },
    'ML_HARDWARE': {
        'title': 'Machine Learning Hardware',
        'url_pattern': 'ml_hardware.zip',
        'keywords': ['machine learning hardware', 'ml_hardware', 'ml hardware'],
        'filename': 'ml_hardware.zip',
        'url': '/data/ml_hardware.zip',
        'output_folder': 'aimodels-mlhardware'
    }
}
```

Note: `AI_MODELS` and `ML_HARDWARE` share the `aimodels-mlhardware` output folder. The parser handles README.md conflicts by renaming duplicates.

Note: The site renamed "AI Benchmarking" to "AI Capabilities" — that's why `keywords` includes both. The `url_pattern` (`benchmark_data.zip`) still matches because the file URL didn't change.

#### Browser Configuration
| Variable | Value | Purpose |
|----------|-------|---------|
| `HEADLESS_MODE` | `False` | Set `True` for headless Chrome (no window) |
| `DEBUG_MODE` | `True` | Enables DEBUG-level logging |
| `WAIT_TIMEOUT` | `20` | Selenium wait timeout in seconds |
| `PAGE_LOAD_DELAY` | `3` | Wait after page load before interaction |
| `DOWNLOAD_WAIT_TIME` | `10` | Base wait for download (multiplied by 3 = 30s max) |

#### Download Configuration
| Variable | Value | Purpose |
|----------|-------|---------|
| `USE_CLICK_DOWNLOAD` | `True` | Legacy flag — click-based is now always used |
| `DOWNLOAD_DELAY` | `1.0` | Pause between downloads in seconds |
| `MAX_DOWNLOAD_RETRIES` | `3` | Max retry attempts (not yet wired into scraper) |
| `RETRY_DELAY` | `2.0` | Seconds between retries |

#### Output Directories
| Variable | Value | Purpose |
|----------|-------|---------|
| `BASE_DOWNLOAD_DIR` | `'./downloads'` | Root for downloaded ZIPs |
| `BASE_OUTPUT_DIR` | `'./output'` | Root for extracted data |
| `BASE_LOG_DIR` | `'./logs'` | Root for log files |
| `DOWNLOAD_DIR` | `'./downloads/{RUN_TIMESTAMP}'` | Timestamped download dir |
| `OUTPUT_DIR` | `'./output/{RUN_TIMESTAMP}'` | Timestamped output dir |
| `LOG_DIR` | `'./logs/{RUN_TIMESTAMP}'` | Timestamped log dir |
| `LATEST_OUTPUT_DIR` | `'./output/latest'` | Always mirrors most recent run |

#### Logging Configuration
| Variable | Value | Purpose |
|----------|-------|---------|
| `LOG_LEVEL` | `'DEBUG'` (when `DEBUG_MODE=True`) | Log verbosity |
| `LOG_FORMAT` | `'%(asctime)s - %(name)s - %(levelname)s - %(message)s'` | Log line format |
| `LOG_DATE_FORMAT` | `'%Y-%m-%d %H:%M:%S'` | Timestamp format in logs |
| `LOG_TO_CONSOLE` | `True` | Output to terminal |
| `LOG_TO_FILE` | `True` | Output to log file |
| `LOG_FILE_PATTERN` | `'epochai_trajectory_{timestamp}.log'` | Log filename template |

#### File Organization
```python
OUTPUT_FOLDERS = {
    'aimodels-mlhardware': ['AI_MODELS', 'ML_HARDWARE'],   # Combined folder
    'benchmark': ['AI_BENCHMARKING']                        # Separate folder
}
README_RENAME_PATTERN = 'README_{dataset}.md'
```

#### Error Handling
| Variable | Value | Purpose |
|----------|-------|---------|
| `CONTINUE_ON_ERROR` | `True` | Pipeline continues if some downloads fail |

---

### logger_setup.py

#### `setup_logging()` → `logging.Logger`
Initializes logging for the entire application. Called once at start by orchestrator.

**What it does:**
1. Creates `config.LOG_DIR` directory
2. Generates log filename from `config.LOG_FILE_PATTERN` with `config.RUN_TIMESTAMP`
3. Gets root logger, sets level from `config.LOG_LEVEL`
4. Clears any existing handlers (prevents duplicates on re-import)
5. Creates formatter with `config.LOG_FORMAT` and `config.LOG_DATE_FORMAT`
6. If `config.LOG_TO_CONSOLE`: adds `StreamHandler` with formatter
7. If `config.LOG_TO_FILE`: adds `FileHandler` (UTF-8) to timestamped log file
8. Silences noisy loggers: `selenium`, `selenium.webdriver`, `urllib3`, `urllib3.connectionpool` → all set to `WARNING`
9. Logs initialization message with file path, level, and timestamp
10. Returns root logger

**Log file location:** `logs/{RUN_TIMESTAMP}/epochai_trajectory_{RUN_TIMESTAMP}.log`

**All modules get their own logger via:** `logger = logging.getLogger(__name__)` — the root logger config propagates to them.

#### Standalone `main()`
Test harness: calls `setup_logging()`, logs one message at each level (debug through critical).

---

### requirements.txt

| Package | Version | Used By | Purpose |
|---------|---------|---------|---------|
| `selenium` | `>=4.0.0` | scraper.py | Browser automation (Chrome WebDriver) |
| `requests` | `>=2.31.0` | scraper.py | HTTP fallback downloads |
| `webdriver-manager` | `>=4.0.0` | (implicit) | Auto-manages ChromeDriver binary |
| `tqdm` | `>=4.65.0` | (unused) | Progress bars — available but not used |

---

### project_information/

#### informationnew.txt
Informal notes documenting the current (May 2026) site HTML structure. Contains:
- Cookie popup HTML example (`div.cookie-popup` with `div.cookie-actions`)
- Three download link HTML examples showing the new `div.download.cover-link-parent` structure with `a[href$=".zip"][download]` links
- Notes that title "AI Benchmarking" became "AI Capabilities" on the site but the URL (`benchmark_data.zip`) stayed the same
- Guidance to make scraping dynamic and context-aware

#### sample2.txt
Full raw HTML snapshot of the epoch.ai/data/ page (892 lines). Contains the complete page markup including CSS, JS, and the download section. Useful as a reference when debugging selector changes.

---

## When the Site Changes Again

If the scraper fails after another site redesign:

1. **Check the logs** — `_log_page_debug_info()` dumps all links with 'zip'/'download' in href, plus page title, URL, and section IDs
2. **Save new HTML** — open epoch.ai/data/ in browser, View Source, save to `project_information/`
3. **Update config.py**:
   - Add new selectors to the **front** of `COOKIE_SELECTORS` list (old ones remain as backup)
   - Add new selectors to the **front** of `DOWNLOAD_LINK_SELECTORS` list
   - Update `DOWNLOAD_TARGETS` keywords if dataset titles changed
   - `url_pattern` values (`ai_models.zip`, `benchmark_data.zip`, `ml_hardware.zip`) are unlikely to change — they're the most stable identifiers
4. **Update scraper.py** only if the page fundamentally changes how downloads work (e.g., switches to JavaScript-triggered API calls instead of direct `<a>` links)

The fallback chains mean old selectors remain as backup — just prepend new ones.

## Dependencies

- `selenium>=4.0.0` — browser automation
- `requests>=2.31.0` — HTTP fallback downloads
- `webdriver-manager>=4.0.0` — auto-manages ChromeDriver
- `tqdm>=4.65.0` — listed but not currently used
- **Chrome browser** must be installed on the system
