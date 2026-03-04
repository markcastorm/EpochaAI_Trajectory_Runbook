# scraper.py
# Downloads ZIP files from Epoch AI website

import os
import time
import logging
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import config
import requests

# Setup logging
logger = logging.getLogger(__name__)


class EpochAIDownloader:
    """Downloads ZIP files from Epoch AI data page"""

    def __init__(self):
        self.driver = None
        self.download_dir = None
        self.logger = logger

    def setup_driver(self):
        """Initialize Chrome driver with download preferences"""

        # Create download directory with timestamp
        self.download_dir = os.path.abspath(config.DOWNLOAD_DIR)
        os.makedirs(self.download_dir, exist_ok=True)

        chrome_options = Options()

        # Set download directory
        prefs = {
            "download.default_directory": self.download_dir,
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True
        }
        chrome_options.add_experimental_option("prefs", prefs)

        if config.HEADLESS_MODE:
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--disable-gpu')

        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--window-size=1920,1080')

        self.driver = webdriver.Chrome(options=chrome_options)
        self.driver.set_page_load_timeout(config.WAIT_TIMEOUT)

        self.logger.info(f"Chrome driver initialized")
        self.logger.info(f"Download directory: {self.download_dir}")

    def navigate_to_page(self):
        """Navigate to the Epoch AI data page"""

        self.logger.info(f"Navigating to {config.BASE_URL}")

        self.driver.get(config.BASE_URL)
        time.sleep(config.PAGE_LOAD_DELAY)

        self.logger.info("Page loaded successfully")

    def handle_cookie_consent(self):
        """Click 'Accept all' on cookie consent dialog"""

        self.logger.info("Handling cookie consent...")

        try:
            # Wait for cookie consent button to appear
            wait = WebDriverWait(self.driver, config.WAIT_TIMEOUT)

            # Check if cookie notice is displayed
            cookie_notice = wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, config.SELECTORS['cookie_notice']))
            )

            # Check if it's visible
            if cookie_notice.is_displayed():
                consent_button = wait.until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, config.SELECTORS['cookie_accept_button']))
                )

                self.logger.info("Cookie consent dialog found")
                consent_button.click()
                time.sleep(2)  # Wait for dialog to close

                self.logger.info("Cookie consent accepted")
                return True
            else:
                self.logger.info("Cookie consent already accepted")
                return True

        except TimeoutException:
            self.logger.warning("Cookie consent dialog not found (may have been accepted previously)")
            return False
        except Exception as e:
            self.logger.error(f"Error handling cookie consent: {e}")
            return False

    def scroll_to_download_section(self):
        """Scroll down to download section"""

        self.logger.info("Scrolling to download section...")

        try:
            # Find the download section
            download_section = self.driver.find_element(By.CSS_SELECTOR, config.SELECTORS['download_section'])

            # Scroll element into view
            self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", download_section)
            time.sleep(2)

            self.logger.info("Scrolled to download section")
            return True

        except NoSuchElementException:
            self.logger.error("Download section not found")
            return False

    def get_download_links(self):
        """
        Extract download links from the page.
        Returns list of dicts with title, url, and filename.
        """

        self.logger.info("Extracting download links...")

        try:
            # Find all download items
            download_items = self.driver.find_elements(
                By.CSS_SELECTOR,
                f"{config.SELECTORS['download_section']} {config.SELECTORS['download_items']}"
            )

            self.logger.info(f"Found {len(download_items)} download items")

            downloads = []

            for item in download_items:
                try:
                    # Find the link element
                    link_element = item.find_element(By.CSS_SELECTOR, config.SELECTORS['download_link'])
                    url = link_element.get_attribute('href')

                    # Get title from h3
                    title_element = link_element.find_element(By.TAG_NAME, 'h3')
                    title = title_element.text.strip()

                    if title and url:
                        downloads.append({
                            'title': title,
                            'url': url
                        })
                        self.logger.debug(f"Found: {title} - {url}")

                except Exception as e:
                    self.logger.warning(f"Error extracting download info: {e}")
                    continue

            self.logger.info(f"Extracted {len(downloads)} download links")
            return downloads

        except Exception as e:
            self.logger.error(f"Error getting download links: {e}")
            return []

    def filter_target_downloads(self, all_downloads):
        """
        Filter downloads to only include our target datasets.
        Returns list of downloads matching config.DOWNLOAD_TARGETS.
        """

        target_titles = [target['title'] for target in config.DOWNLOAD_TARGETS.values()]

        filtered = []
        for download in all_downloads:
            if download['title'] in target_titles:
                # Find the matching target config
                for key, target in config.DOWNLOAD_TARGETS.items():
                    if target['title'] == download['title']:
                        download['key'] = key
                        download['filename'] = target['filename']
                        download['output_folder'] = target['output_folder']
                        filtered.append(download)
                        break

        self.logger.info(f"Filtered to {len(filtered)} target downloads: {[d['title'] for d in filtered]}")
        return filtered

    def download_file_direct(self, download_info):
        """
        Download file directly using requests.
        Returns the local file path if successful.
        """

        title = download_info['title']
        url = download_info['url']
        filename = download_info['filename']

        expected_file = os.path.join(self.download_dir, filename)

        # Check if file already exists (caching)
        if os.path.exists(expected_file) and os.path.getsize(expected_file) > 10000:
            self.logger.info(f"Cached: {title} - {filename}")
            return expected_file

        self.logger.info(f"Downloading {title}")

        try:
            # Make URL absolute if relative
            if url.startswith('/'):
                base_domain = 'https://epoch.ai'
                url = base_domain + url

            # Download with requests
            response = requests.get(url, timeout=60, stream=True)
            response.raise_for_status()

            # Save file
            with open(expected_file, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            # Verify file size
            if os.path.getsize(expected_file) > 10000:
                self.logger.info(f"Downloaded: {title} - {os.path.getsize(expected_file)} bytes")
                return expected_file
            else:
                os.remove(expected_file)
                self.logger.error(f"Download failed - file too small: {title}")
                return None

        except Exception as e:
            self.logger.error(f"Download failed for {title}: {e}")
            return None

    def download_by_clicking(self, download_element, title, filename):
        """
        Download file by clicking the download button (more dynamic approach).
        Waits for file to appear in download directory.
        Returns the local file path if successful.
        """

        expected_file = os.path.join(self.download_dir, filename)

        # Check if file already exists (caching)
        if os.path.exists(expected_file) and os.path.getsize(expected_file) > 10000:
            self.logger.info(f"Cached: {title} - {filename}")
            return expected_file

        self.logger.info(f"Clicking download for {title}")

        try:
            # Get list of files before clicking
            files_before = set(os.listdir(self.download_dir)) if os.path.exists(self.download_dir) else set()

            # Click the download button
            download_element.click()
            self.logger.debug(f"Clicked download button for {title}")

            # Wait for download to complete
            max_wait = config.DOWNLOAD_WAIT_TIME * 3  # 30 seconds max
            wait_interval = 0.5
            elapsed = 0

            while elapsed < max_wait:
                time.sleep(wait_interval)
                elapsed += wait_interval

                # Check for new files in download directory
                if os.path.exists(self.download_dir):
                    files_after = set(os.listdir(self.download_dir))
                    new_files = files_after - files_before

                    # Look for the expected file or any new zip file
                    for new_file in new_files:
                        # Skip temp files (.crdownload, .tmp, etc.)
                        if new_file.endswith(('.crdownload', '.tmp', '.part')):
                            continue

                        new_file_path = os.path.join(self.download_dir, new_file)

                        # Check if it's a zip file and has reasonable size
                        if new_file.endswith('.zip') and os.path.getsize(new_file_path) > 10000:
                            # Rename if filename doesn't match expected
                            if new_file != filename:
                                final_path = os.path.join(self.download_dir, filename)
                                os.rename(new_file_path, final_path)
                                self.logger.info(f"Downloaded and renamed: {new_file} -> {filename}")
                                return final_path
                            else:
                                self.logger.info(f"Downloaded: {title} - {os.path.getsize(new_file_path)} bytes")
                                return new_file_path

            self.logger.error(f"Download timeout for {title}")
            return None

        except Exception as e:
            self.logger.error(f"Click download failed for {title}: {e}")
            return None

    def find_and_click_downloads(self):
        """
        Find download buttons by title and click them directly.
        More dynamic approach - no hardcoded URLs needed!
        Returns list of downloaded file paths and metadata.
        """

        target_titles = [target['title'] for target in config.DOWNLOAD_TARGETS.values()]

        self.logger.info(f"Looking for download buttons: {target_titles}")

        try:
            # Find all download items
            download_items = self.driver.find_elements(
                By.CSS_SELECTOR,
                f"{config.SELECTORS['download_section']} {config.SELECTORS['download_items']}"
            )

            self.logger.info(f"Found {len(download_items)} download items on page")

            downloaded_files = []
            found_count = 0

            for item in download_items:
                try:
                    # Find the title
                    title_element = item.find_element(By.TAG_NAME, 'h3')
                    title = title_element.text.strip()

                    # Check if this is one of our target datasets
                    if title in target_titles:
                        found_count += 1
                        print(f"[{found_count}/{len(target_titles)}] {title}")

                        # Find the matching config
                        for key, target in config.DOWNLOAD_TARGETS.items():
                            if target['title'] == title:
                                filename = target['filename']
                                output_folder = target['output_folder']

                                # Find the clickable link
                                link_element = item.find_element(By.CSS_SELECTOR, config.SELECTORS['download_link'])

                                # Download by clicking
                                file_path = self.download_by_clicking(link_element, title, filename)

                                if file_path:
                                    downloaded_files.append({
                                        'title': title,
                                        'key': key,
                                        'filename': filename,
                                        'file_path': file_path,
                                        'output_folder': output_folder
                                    })
                                    print(f"  [OK] Downloaded\n")
                                else:
                                    print(f"  [FAILED]\n")

                                break

                except Exception as e:
                    self.logger.warning(f"Error processing download item: {e}")
                    continue

            return downloaded_files

        except Exception as e:
            self.logger.error(f"Error finding and clicking downloads: {e}")
            return []

    def download_files(self):
        """
        Main method to download target files.
        Uses click-based downloads by default (more dynamic).
        Set USE_CLICK_DOWNLOAD=False in config to use direct URL downloads.
        Returns list of downloaded file paths and metadata.
        """

        try:
            self.setup_driver()
            self.navigate_to_page()

            # Handle cookie consent
            self.handle_cookie_consent()

            # Scroll to download section
            if not self.scroll_to_download_section():
                self.logger.error("Failed to scroll to download section")
                return []

            print(f"\n{'='*60}")
            print(f"Downloading 3 file(s) - Click-based method")
            print(f"{'='*60}\n")

            # Use click-based download (more dynamic)
            if hasattr(config, 'USE_CLICK_DOWNLOAD') and not config.USE_CLICK_DOWNLOAD:
                # Fallback to URL extraction method
                self.logger.info("Using URL extraction method")

                all_downloads = self.get_download_links()
                if not all_downloads:
                    self.logger.error("No download links found")
                    return []

                target_downloads = self.filter_target_downloads(all_downloads)
                if not target_downloads:
                    self.logger.error("No target downloads found")
                    return []

                downloaded_files = []
                for i, download in enumerate(target_downloads, 1):
                    print(f"[{i}/{len(target_downloads)}] {download['title']}")
                    file_path = self.download_file_direct(download)
                    if file_path:
                        downloaded_files.append({
                            'title': download['title'],
                            'key': download['key'],
                            'filename': download['filename'],
                            'file_path': file_path,
                            'output_folder': download['output_folder']
                        })
                        print(f"  [OK] Downloaded\n")
                    else:
                        print(f"  [FAILED]\n")
                    time.sleep(config.DOWNLOAD_DELAY)
            else:
                # Default: Click-based download (fully dynamic)
                self.logger.info("Using click-based download (fully dynamic)")
                downloaded_files = self.find_and_click_downloads()

            print(f"\n{'='*60}")
            print(f"Download complete: {len(downloaded_files)} of 3 successful")
            print(f"{'='*60}\n")

            return downloaded_files

        finally:
            if self.driver:
                self.driver.quit()
                self.logger.info("Browser closed")


def main():
    """Test the downloader"""
    downloader = EpochAIDownloader()
    results = downloader.download_files()

    print("\nDownloaded files:")
    for result in results:
        print(f"  {result['title']}: {result['file_path']}")


if __name__ == '__main__':
    main()
