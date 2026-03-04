# config.py
# Epoch AI Data Collection Configuration

import os
from datetime import datetime

# =============================================================================
# DATA SOURCE CONFIGURATION
# =============================================================================

BASE_URL = 'https://epoch.ai/data/'
PROVIDER_NAME = 'Epoch AI'
DATASET_NAME = 'EPOCHAI_TRAJECTORY'
COUNTRY = 'United States'

# =============================================================================
# TIMESTAMPED FOLDERS CONFIGURATION
# =============================================================================

# Generate timestamp for this run (format: YYYYMMDD_HHMMSS)
RUN_TIMESTAMP = datetime.now().strftime('%Y%m%d_%H%M%S')

# Use timestamped folders to avoid conflicts between runs
USE_TIMESTAMPED_FOLDERS = True

# =============================================================================
# WEB SCRAPING SELECTORS
# =============================================================================

SELECTORS = {
    # Cookie consent
    'cookie_notice': 'div#cookie-notice',
    'cookie_accept_button': 'button#cookie-notice-accept',

    # Download section
    'download_section': 'div#download-our-data',
    'download_items': 'div.download-item',
    'download_link': 'a.download-item-top',
}

# =============================================================================
# DOWNLOAD TARGETS
# =============================================================================

# Specific datasets to download (title matching)
DOWNLOAD_TARGETS = {
    'AI_MODELS': {
        'title': 'AI Models',
        'filename': 'ai_models.zip',
        'url': '/data/ai_models.zip',
        'output_folder': 'aimodels-mlhardware'
    },
    'AI_BENCHMARKING': {
        'title': 'AI Benchmarking',
        'filename': 'benchmark_data.zip',
        'url': '/data/benchmark_data.zip',
        'output_folder': 'benchmark'
    },
    'ML_HARDWARE': {
        'title': 'Machine Learning Hardware',
        'filename': 'ml_hardware.zip',
        'url': '/data/ml_hardware.zip',
        'output_folder': 'aimodels-mlhardware'
    }
}

# =============================================================================
# BROWSER CONFIGURATION
# =============================================================================

HEADLESS_MODE = False
DEBUG_MODE = True
WAIT_TIMEOUT = 20
PAGE_LOAD_DELAY = 3
DOWNLOAD_WAIT_TIME = 10  # Wait time for ZIP download

# =============================================================================
# DOWNLOAD CONFIGURATION
# =============================================================================

# Download method selection
# True: Click download buttons (fully dynamic, no hardcoded URLs)
# False: Extract URLs and use requests (faster, requires URL structure)
USE_CLICK_DOWNLOAD = True

# Download delay between requests (seconds)
DOWNLOAD_DELAY = 1.0

# Maximum retries for download failures
MAX_DOWNLOAD_RETRIES = 3
RETRY_DELAY = 2.0  # Seconds between retries

# =============================================================================
# OUTPUT CONFIGURATION
# =============================================================================

# Base directories
BASE_DOWNLOAD_DIR = './downloads'
BASE_OUTPUT_DIR = './output'
BASE_LOG_DIR = './logs'

# Apply timestamping if enabled
if USE_TIMESTAMPED_FOLDERS:
    DOWNLOAD_DIR = os.path.join(BASE_DOWNLOAD_DIR, RUN_TIMESTAMP)
    OUTPUT_DIR = os.path.join(BASE_OUTPUT_DIR, RUN_TIMESTAMP)
    LOG_DIR = os.path.join(BASE_LOG_DIR, RUN_TIMESTAMP)
else:
    DOWNLOAD_DIR = BASE_DOWNLOAD_DIR
    OUTPUT_DIR = BASE_OUTPUT_DIR
    LOG_DIR = BASE_LOG_DIR

# Latest folder (always contains most recent extraction)
LATEST_OUTPUT_DIR = os.path.join(BASE_OUTPUT_DIR, 'latest')

# Log file naming
LOG_FILE_PATTERN = 'epochai_trajectory_{timestamp}.log'

# =============================================================================
# LOGGING CONFIGURATION
# =============================================================================

# Log levels: DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_LEVEL = 'DEBUG' if DEBUG_MODE else 'INFO'

# Log format
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
LOG_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'

# Console output
LOG_TO_CONSOLE = True
LOG_TO_FILE = True

# =============================================================================
# FILE ORGANIZATION RULES
# =============================================================================

# Folder structure in output directory
OUTPUT_FOLDERS = {
    'aimodels-mlhardware': ['AI_MODELS', 'ML_HARDWARE'],  # Combined folder
    'benchmark': ['AI_BENCHMARKING']  # Separate folder
}

# Handle README.md conflicts (rename if multiple)
README_RENAME_PATTERN = 'README_{dataset}.md'

# =============================================================================
# ERROR HANDLING
# =============================================================================

# Continue processing even if some downloads fail
CONTINUE_ON_ERROR = True
