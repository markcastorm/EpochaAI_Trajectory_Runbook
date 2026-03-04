#!/usr/bin/env python3
# orchestrator.py
# Main orchestrator for Epoch AI data collection

import os
import sys
from datetime import datetime
import config
from logger_setup import setup_logging
from scraper import EpochAIDownloader
from parser import EpochAIParser
import logging

logger = logging.getLogger(__name__)


def print_banner():
    """Print a welcome banner"""
    print("\n" + "="*70)
    print(" Epoch AI Trajectory Data Collection System")
    print(" AI Models, Benchmarking & ML Hardware")
    print("="*70 + "\n")


def print_configuration():
    """Print current configuration"""
    print("Configuration:")
    print("-" * 70)

    target_datasets = [target['title'] for target in config.DOWNLOAD_TARGETS.values()]

    print(f"  Target Datasets: {', '.join(target_datasets)}")
    print(f"  Source: {config.BASE_URL}")
    print(f"  Output: {config.OUTPUT_DIR}")
    print(f"  Downloads: {config.DOWNLOAD_DIR}")
    print(f"  Timestamp: {config.RUN_TIMESTAMP}")
    print("-" * 70 + "\n")


def main():
    """Main execution flow"""

    try:
        # Setup logging
        setup_logging()

        print_banner()
        print_configuration()

        # Step 1: Download ZIP files
        print("STEP 1: Downloading ZIP files from Epoch AI")
        print("="*70)

        downloader = EpochAIDownloader()
        downloaded_files = downloader.download_files()

        if not downloaded_files:
            logger.error("No files were downloaded")
            print("\n[ERROR] No files were downloaded. Exiting.")
            sys.exit(1)

        print(f"\n[SUCCESS] Downloaded {len(downloaded_files)} file(s)\n")
        logger.info(f"Downloaded {len(downloaded_files)} files")

        # Step 2: Extract and organize files
        print("\nSTEP 2: Extracting and organizing files")
        print("="*70 + "\n")

        parser = EpochAIParser()
        extraction_result = parser.parse_downloads(downloaded_files)

        if not extraction_result['extraction_results']:
            logger.error("No files were extracted")
            print("\n[ERROR] No files were extracted. Exiting.")
            sys.exit(1)

        print(f"[SUCCESS] Successfully extracted all files\n")
        logger.info(f"Successfully extracted files to output folders")

        # Step 3: Summary
        print("\n" + "="*70)
        print(" EXECUTION COMPLETE")
        print("="*70 + "\n")

        print("Summary:")
        print(f"  Files downloaded: {len(downloaded_files)}")
        print(f"  Datasets processed: {len(extraction_result['extraction_results'])}")
        print()

        print("Downloaded datasets:")
        for file_info in downloaded_files:
            print(f"  - {file_info['title']}")
        print()

        print("Extracted files by folder:")
        for folder_name, file_count in extraction_result['summary'].items():
            print(f"  {folder_name}: {file_count} files")
        print()

        print("Output directories:")
        print(f"  Timestamped: {config.OUTPUT_DIR}")
        print(f"  Latest: {config.LATEST_OUTPUT_DIR}")
        print()

        print("Folder structure:")
        for folder_name in config.OUTPUT_FOLDERS.keys():
            timestamped_path = os.path.join(config.OUTPUT_DIR, folder_name)
            latest_path = os.path.join(config.LATEST_OUTPUT_DIR, folder_name)
            print(f"  - {folder_name}/")
            print(f"      Timestamped: {timestamped_path}")
            print(f"      Latest: {latest_path}")
        print()

        print("="*70 + "\n")

        logger.info("Orchestrator completed successfully")

        return 0

    except KeyboardInterrupt:
        print("\n\n[INTERRUPTED] Process interrupted by user")
        logger.warning("Process interrupted by user")
        sys.exit(130)

    except Exception as e:
        print(f"\n[ERROR] An unexpected error occurred: {e}")
        logger.exception("Unexpected error in orchestrator")
        sys.exit(1)


if __name__ == '__main__':
    sys.exit(main())
