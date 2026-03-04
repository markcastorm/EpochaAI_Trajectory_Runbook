# Epoch AI Trajectory Runbook

Automated data collection system for Epoch AI datasets including AI Models, Benchmarking data, and Machine Learning Hardware specifications.

## Overview

This runbook downloads and organizes data from [Epoch AI](https://epoch.ai/data/) into structured folders with timestamped runs and a "latest" folder for easy access.

## Architecture

The runbook follows a modular architecture inspired by the CHEF_NOVARTIS project:

```
EpochaAI_Trajectory_Runbook/
├── config.py              # Central configuration
├── logger_setup.py        # Logging configuration
├── scraper.py            # Web scraping & downloads
├── parser.py             # ZIP extraction & organization
├── orchestrator.py       # Main coordinator
├── requirements.txt      # Python dependencies
├── downloads/            # Downloaded ZIP files (timestamped)
├── output/               # Extracted & organized data (timestamped + latest)
└── logs/                 # Execution logs (timestamped)
```

## Features

- **Fully Dynamic Downloads**: Click-based downloads - no hardcoded URLs!
  - Finds download buttons by title and clicks them
  - Resilient to URL structure changes
  - Falls back to direct URL method if needed
- **Automated Web Scraping**: Scrapes Epoch AI website and downloads target datasets
- **Cookie Handling**: Automatically accepts cookie consent
- **Timestamped Runs**: Each run creates timestamped folders to avoid conflicts
- **Latest Folder**: Always maintains a "latest" folder with most recent data
- **Professional Logging**: Comprehensive logging with both console and file output
- **Error Handling**: Robust error handling with retry logic
- **Organized Structure**: Intelligently organizes files based on dataset type

## Target Datasets

1. **AI Models** (`ai_models.zip`)
   - Notable AI models
   - Frontier AI models
   - Large scale AI models
   - All AI models

2. **AI Benchmarking** (`benchmark_data.zip`)
   - Multiple benchmark datasets
   - GPQA, MATH, SWE-Bench, and more
   - Additional ECI data

3. **Machine Learning Hardware** (`ml_hardware.zip`)
   - ML hardware specifications

## Output Structure

```
output/
├── YYYYMMDD_HHMMSS/              # Timestamped run
│   ├── aimodels-mlhardware/      # Combined: AI Models + ML Hardware
│   │   ├── README.md
│   │   ├── notable_ai_models.csv
│   │   ├── frontier_ai_models.csv
│   │   ├── large_scale_ai_models.csv
│   │   ├── all_ai_models.csv
│   │   ├── README_ml_hardware.md (renamed to avoid conflict)
│   │   └── ml_hardware.csv
│   └── benchmark/                # Benchmarking data
│       ├── README.md
│       ├── gpqa_diamond.csv
│       ├── ... (46 other files)
│       └── additional_eci_data/
└── latest/                       # Always current
    ├── aimodels-mlhardware/
    └── benchmark/
```

## Installation

1. **Clone or navigate to the repository:**
   ```bash
   cd D:\Projects\SIMBA-RUNBOOKS\EpochaAI_Trajectory_Runbook
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Install Chrome WebDriver:**
   - Selenium requires Chrome and ChromeDriver
   - ChromeDriver should match your Chrome version
   - Or use webdriver-manager for automatic management

## Usage

### Basic Usage

Run the orchestrator to execute the complete workflow:

```bash
python orchestrator.py
```

This will:
1. Download all 3 target datasets from Epoch AI
2. Extract and organize files into proper folders
3. Create timestamped folders for this run
4. Update the "latest" folder with current data
5. Generate detailed logs

### Individual Components

You can also run components individually for testing:

**Test downloader only:**
```bash
python scraper.py
```

**Test parser only (with existing ZIP):**
```bash
python parser.py <zip_file> <output_folder>
```

## Configuration

Edit [config.py](config.py) to customize:

### Download Method

**`USE_CLICK_DOWNLOAD` (default: True)**
- **True**: Click-based downloads (recommended)
  - ✅ Fully dynamic - no hardcoded URLs
  - ✅ Resilient to URL structure changes
  - ✅ Works even if Epoch AI reorganizes their data
  - ⚠️ Slightly slower (waits for browser downloads)

- **False**: Direct URL downloads
  - ✅ Faster (uses requests library)
  - ✅ Caching support
  - ⚠️ Requires stable URL structure
  - ⚠️ May break if URLs change

**Recommendation**: Keep `USE_CLICK_DOWNLOAD = True` for maximum reliability!

### Other Settings

- `BASE_URL`: Source URL (default: https://epoch.ai/data/)
- `HEADLESS_MODE`: Run browser in headless mode (default: False)
- `DEBUG_MODE`: Enable debug logging (default: True)
- `DOWNLOAD_TARGETS`: Datasets to download (by title, not URL!)
- Output directory paths
- Browser settings
- Logging configuration

## Logs

Logs are stored in timestamped folders:

```
logs/
└── YYYYMMDD_HHMMSS/
    └── epochai_trajectory_YYYYMMDD_HHMMSS.log
```

Each log contains:
- Execution timestamps
- Download progress
- Extraction details
- Any errors or warnings

## Error Handling

- **Failed Downloads**: Retries up to 3 times with delay
- **Cookie Issues**: Handles missing cookie dialogs gracefully
- **ZIP Errors**: Reports extraction failures without stopping
- **README Conflicts**: Automatically renames duplicate README files

## Troubleshooting

**Issue: Chrome driver not found**
- Solution: Install ChromeDriver or use webdriver-manager

**Issue: Downloads fail**
- Check internet connection
- Verify BASE_URL is accessible
- Check firewall/proxy settings

**Issue: Extraction fails**
- Verify ZIP files are not corrupted
- Check disk space
- Review logs for specific errors

## Architecture Inspiration

This runbook follows the proven architecture from the CHEF_NOVARTIS project with adaptations for:
- ZIP file downloads instead of PDFs
- File organization instead of data parsing
- Simplified output structure (no Excel generation)

## Author

Built with the same professional quality as CHEF_NOVARTIS runbook.

## License

Internal use only.
