# scraper.py
# Downloads ZIP files from Epoch AI website
# Dynamic approach: adapts to site structure changes by using
# multiple selector strategies and URL-pattern matching.

import os
import time
import logging
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    ElementClickInterceptedException,
    StaleElementReferenceException,
)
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

    # ------------------------------------------------------------------
    # Browser setup
    # ------------------------------------------------------------------

    def setup_driver(self):
        """Initialize Chrome driver with download preferences"""

        self.download_dir = os.path.abspath(config.DOWNLOAD_DIR)
        os.makedirs(self.download_dir, exist_ok=True)

        chrome_options = Options()

        prefs = {
            "download.default_directory": self.download_dir,
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True,
        }
        chrome_options.add_experimental_option("prefs", prefs)

        if config.HEADLESS_MODE:
            chrome_options.add_argument("--headless")
            chrome_options.add_argument("--disable-gpu")

        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--window-size=1920,1080")

        self.driver = webdriver.Chrome(options=chrome_options)
        self.driver.set_page_load_timeout(config.WAIT_TIMEOUT)

        self.logger.info("Chrome driver initialized")
        self.logger.info(f"Download directory: {self.download_dir}")

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    def navigate_to_page(self):
        """Navigate to the Epoch AI data page"""

        self.logger.info(f"Navigating to {config.BASE_URL}")
        self.driver.get(config.BASE_URL)
        time.sleep(config.PAGE_LOAD_DELAY)
        self.logger.info("Page loaded successfully")

    # ------------------------------------------------------------------
    # Dynamic cookie consent handling
    # ------------------------------------------------------------------

    def handle_cookie_consent(self):
        """
        Dismiss cookie dialog dynamically.

        Tries multiple strategies in order:
        1. Config-defined selector pairs (popup + accept button)
        2. Find any visible button whose text matches accept-like words
        3. Gracefully continue if no cookie dialog found
        """

        self.logger.info("Handling cookie consent...")

        wait = WebDriverWait(self.driver, config.WAIT_TIMEOUT)

        # Strategy 1: Try each configured selector pair
        for idx, sel in enumerate(config.COOKIE_SELECTORS):
            try:
                popup = wait.until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, sel["popup"]))
                )
                if not popup.is_displayed():
                    continue

                self.logger.debug(f"Cookie popup found with selector set {idx}")

                # Try the paired accept button selector
                try:
                    btn = popup.find_element(By.CSS_SELECTOR, sel["accept"])
                    if btn.is_displayed():
                        btn.click()
                        time.sleep(2)
                        self.logger.info("Cookie consent accepted (selector match)")
                        return True
                except NoSuchElementException:
                    pass

                # Fallback: search buttons inside popup by text
                if self._click_accept_button_by_text(popup):
                    return True

            except TimeoutException:
                continue
            except Exception as e:
                self.logger.debug(f"Cookie selector set {idx} failed: {e}")
                continue

        # Strategy 2: Broad search for any cookie-like overlay
        try:
            buttons = self.driver.find_elements(By.TAG_NAME, "button")
            for btn in buttons:
                try:
                    text = btn.text.strip().lower()
                    if any(t in text for t in config.COOKIE_ACCEPT_TEXTS) and btn.is_displayed():
                        btn.click()
                        time.sleep(2)
                        self.logger.info(f"Cookie consent accepted (broad text match: '{btn.text.strip()}')")
                        return True
                except StaleElementReferenceException:
                    continue
        except Exception as e:
            self.logger.debug(f"Broad cookie button search failed: {e}")

        self.logger.warning("Cookie consent dialog not found (may have been accepted previously)")
        return False

    def _click_accept_button_by_text(self, container):
        """Find and click an accept-like button inside a container by text content."""
        try:
            buttons = container.find_elements(By.TAG_NAME, "button")
            for btn in buttons:
                try:
                    text = btn.text.strip().lower()
                    if any(t in text for t in config.COOKIE_ACCEPT_TEXTS) and btn.is_displayed():
                        btn.click()
                        time.sleep(2)
                        self.logger.info(f"Cookie consent accepted (text match: '{btn.text.strip()}')")
                        return True
                except StaleElementReferenceException:
                    continue
        except Exception as e:
            self.logger.debug(f"Button text search failed: {e}")
        return False

    # ------------------------------------------------------------------
    # Scroll to downloads area (best-effort, non-blocking)
    # ------------------------------------------------------------------

    def scroll_to_downloads(self):
        """
        Scroll the page so download links are in view.

        Instead of relying on a specific section ID, scrolls to
        wherever the first ZIP download link is found.  If none
        is found, scrolls to the bottom of the page as a fallback.
        """

        self.logger.info("Scrolling to download area...")

        # Try to find a ZIP link and scroll to it
        for selector in config.DOWNLOAD_LINK_SELECTORS:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    # Scroll to the first download link
                    self.driver.execute_script(
                        "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});",
                        elements[0],
                    )
                    time.sleep(2)
                    self.logger.info(f"Scrolled to download area ({len(elements)} links found)")
                    return True
            except Exception as e:
                self.logger.debug(f"Scroll selector '{selector}' failed: {e}")
                continue

        # Fallback: scroll to bottom of page
        self.logger.info("No download links found yet, scrolling to page bottom")
        self.driver.execute_script("window.scrollTo({top: document.body.scrollHeight, behavior: 'smooth'});")
        time.sleep(3)

        # Try known section IDs as a last resort
        for section_id in ["download-our-data", "downloads", "data-downloads"]:
            try:
                section = self.driver.find_element(By.ID, section_id)
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});",
                    section,
                )
                time.sleep(2)
                self.logger.info(f"Scrolled to section #{section_id}")
                return True
            except NoSuchElementException:
                continue

        return True  # Non-blocking: we continue even if scrolling didn't find anything

    # ------------------------------------------------------------------
    # Dynamic download discovery and matching
    # ------------------------------------------------------------------

    def _discover_zip_links(self):
        """
        Find all ZIP download links on the page.
        Returns list of dicts: {element, href, title}
        """

        discovered = []

        for selector in config.DOWNLOAD_LINK_SELECTORS:
            try:
                links = self.driver.find_elements(By.CSS_SELECTOR, selector)
                for link in links:
                    href = link.get_attribute("href") or ""
                    if not href or ".zip" not in href.lower():
                        continue

                    # Extract title from nearby text elements
                    title = self._extract_title_near(link)

                    discovered.append({
                        "element": link,
                        "href": href,
                        "title": title,
                    })

                if discovered:
                    self.logger.info(
                        f"Discovered {len(discovered)} ZIP links with selector '{selector}'"
                    )
                    break  # Use the first selector that found results
            except Exception as e:
                self.logger.debug(f"Selector '{selector}' discovery failed: {e}")
                continue

        # Deduplicate by href
        seen_hrefs = set()
        unique = []
        for item in discovered:
            if item["href"] not in seen_hrefs:
                seen_hrefs.add(item["href"])
                unique.append(item)

        self.logger.info(f"Total unique ZIP links found: {len(unique)}")
        for item in unique:
            self.logger.debug(f"  -> {item['href']} (title: '{item['title']}')")

        return unique

    def _extract_title_near(self, link_element):
        """
        Extract a human-readable title near a download link.
        Walks up to the parent container and looks for text.
        """

        # Strategy 1: look for span.trim (current site structure)
        try:
            parent = link_element.find_element(By.XPATH, "./..")
            # Go up a couple levels to find the download container
            for _ in range(4):
                try:
                    trims = parent.find_elements(By.CSS_SELECTOR, "span.trim")
                    for t in trims:
                        text = t.text.strip()
                        if text and len(text) > 2:
                            return text
                except Exception:
                    pass
                try:
                    parent = parent.find_element(By.XPATH, "./..")
                except Exception:
                    break
        except Exception:
            pass

        # Strategy 2: look for h3 or h4 nearby (legacy)
        try:
            parent = link_element.find_element(By.XPATH, "./..")
            for _ in range(4):
                for tag in ["h3", "h4", "h2"]:
                    try:
                        heading = parent.find_element(By.TAG_NAME, tag)
                        text = heading.text.strip()
                        if text:
                            return text
                    except NoSuchElementException:
                        continue
                try:
                    parent = parent.find_element(By.XPATH, "./..")
                except Exception:
                    break
        except Exception:
            pass

        # Strategy 3: derive from URL
        try:
            href = link_element.get_attribute("href") or ""
            filename = href.split("/")[-1].replace(".zip", "").replace("_", " ").title()
            if filename:
                return filename
        except Exception:
            pass

        return ""

    def _match_link_to_target(self, link_info):
        """
        Match a discovered ZIP link to one of our DOWNLOAD_TARGETS.
        Returns (target_key, target_config) or (None, None).

        Matching priority:
        1. URL pattern (filename in href) - most reliable
        2. Keyword match against title text - secondary
        """

        href = link_info["href"].lower()
        title = link_info["title"].lower()

        for key, target in config.DOWNLOAD_TARGETS.items():
            # Primary: match by URL pattern (e.g., 'ai_models.zip' in href)
            url_pattern = target.get("url_pattern", target["filename"]).lower()
            if url_pattern in href:
                return key, target

        for key, target in config.DOWNLOAD_TARGETS.items():
            # Secondary: keyword matching against the visible title
            keywords = target.get("keywords", [])
            for kw in keywords:
                if kw.lower() in title or kw.lower() in href:
                    return key, target

        return None, None

    # ------------------------------------------------------------------
    # Download by clicking
    # ------------------------------------------------------------------

    def download_by_clicking(self, element, title, filename):
        """
        Download file by clicking a link/button.
        Waits for file to appear in download directory.
        Returns the local file path if successful.
        """

        expected_file = os.path.join(self.download_dir, filename)

        # Check cache
        if os.path.exists(expected_file) and os.path.getsize(expected_file) > 10000:
            self.logger.info(f"Cached: {title} - {filename}")
            return expected_file

        self.logger.info(f"Clicking download for {title}")

        try:
            files_before = set(os.listdir(self.download_dir)) if os.path.exists(self.download_dir) else set()

            # Scroll element into view before clicking
            self.driver.execute_script(
                "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});",
                element,
            )
            time.sleep(0.5)

            # Try direct click, then JS click as fallback
            try:
                element.click()
            except ElementClickInterceptedException:
                self.logger.debug("Direct click intercepted, using JS click")
                self.driver.execute_script("arguments[0].click();", element)

            self.logger.debug(f"Clicked download for {title}")

            # Wait for file to appear
            max_wait = config.DOWNLOAD_WAIT_TIME * 3  # 30 seconds
            wait_interval = 0.5
            elapsed = 0

            while elapsed < max_wait:
                time.sleep(wait_interval)
                elapsed += wait_interval

                if os.path.exists(self.download_dir):
                    files_after = set(os.listdir(self.download_dir))
                    new_files = files_after - files_before

                    for new_file in new_files:
                        if new_file.endswith((".crdownload", ".tmp", ".part")):
                            continue

                        new_file_path = os.path.join(self.download_dir, new_file)

                        if new_file.endswith(".zip") and os.path.getsize(new_file_path) > 10000:
                            if new_file != filename:
                                final_path = os.path.join(self.download_dir, filename)
                                os.rename(new_file_path, final_path)
                                self.logger.info(f"Downloaded and renamed: {new_file} -> {filename}")
                                return final_path
                            else:
                                self.logger.info(
                                    f"Downloaded: {title} - {os.path.getsize(new_file_path)} bytes"
                                )
                                return new_file_path

            self.logger.error(f"Download timeout for {title}")
            return None

        except Exception as e:
            self.logger.error(f"Click download failed for {title}: {e}")
            return None

    # ------------------------------------------------------------------
    # Direct URL download (fallback)
    # ------------------------------------------------------------------

    def download_file_direct(self, download_info):
        """
        Download file directly using requests.
        Used as a fallback when click-based download fails.
        """

        title = download_info["title"]
        url = download_info.get("href") or download_info.get("url", "")
        filename = download_info["filename"]

        expected_file = os.path.join(self.download_dir, filename)

        # Cache check
        if os.path.exists(expected_file) and os.path.getsize(expected_file) > 10000:
            self.logger.info(f"Cached: {title} - {filename}")
            return expected_file

        self.logger.info(f"Direct downloading {title} from {url}")

        try:
            if url.startswith("/"):
                url = "https://epoch.ai" + url

            response = requests.get(url, timeout=60, stream=True)
            response.raise_for_status()

            with open(expected_file, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            if os.path.getsize(expected_file) > 10000:
                self.logger.info(f"Downloaded: {title} - {os.path.getsize(expected_file)} bytes")
                return expected_file
            else:
                os.remove(expected_file)
                self.logger.error(f"Download failed - file too small: {title}")
                return None

        except Exception as e:
            self.logger.error(f"Direct download failed for {title}: {e}")
            return None

    # ------------------------------------------------------------------
    # Primary download method: dynamic discovery + click
    # ------------------------------------------------------------------

    def find_and_click_downloads(self):
        """
        Dynamically discover ZIP download links, match them to our targets,
        and click to download.

        This is resilient to site redesigns because it:
        - Finds links by href pattern (a[href$='.zip']) not container IDs
        - Matches by filename in URL, not exact title text
        - Falls back to keyword matching if URL pattern changes
        - Falls back to direct HTTP download if clicking fails
        """

        target_count = len(config.DOWNLOAD_TARGETS)
        self.logger.info(f"Looking for {target_count} target downloads")

        # Discover all ZIP links on the page
        all_links = self._discover_zip_links()

        if not all_links:
            self.logger.error("No ZIP download links found on the page")
            self._log_page_debug_info()
            return []

        # Match discovered links to our targets
        matched = {}
        for link_info in all_links:
            key, target = self._match_link_to_target(link_info)
            if key and key not in matched:
                matched[key] = {**link_info, **target, "key": key}
                self.logger.info(
                    f"Matched: {target['title']} <- {link_info['href']} (page title: '{link_info['title']}')"
                )

        if not matched:
            self.logger.error("No ZIP links matched our target datasets")
            self.logger.error(f"Available links: {[l['href'] for l in all_links]}")
            return []

        self.logger.info(f"Matched {len(matched)}/{target_count} targets")

        # Download each matched target
        downloaded_files = []
        for idx, (key, info) in enumerate(matched.items(), 1):
            title = info["title"]
            filename = info["filename"]
            element = info["element"]

            print(f"[{idx}/{len(matched)}] {title}")

            # Try click-based download first
            file_path = self.download_by_clicking(element, title, filename)

            # Fallback to direct download
            if not file_path:
                self.logger.warning(f"Click download failed for {title}, trying direct download")
                file_path = self.download_file_direct(info)

            if file_path:
                downloaded_files.append({
                    "title": title,
                    "key": key,
                    "filename": filename,
                    "file_path": file_path,
                    "output_folder": info["output_folder"],
                })
                print(f"  [OK] Downloaded\n")
            else:
                print(f"  [FAILED]\n")

            time.sleep(config.DOWNLOAD_DELAY)

        # Report any targets we couldn't find
        missing = set(config.DOWNLOAD_TARGETS.keys()) - set(matched.keys())
        if missing:
            self.logger.warning(f"Targets not found on page: {missing}")
            # Try direct URL fallback for missing targets
            for key in missing:
                target = config.DOWNLOAD_TARGETS[key]
                url = target.get("url", "")
                if url:
                    self.logger.info(f"Attempting direct URL fallback for {target['title']}")
                    info = {
                        "title": target["title"],
                        "filename": target["filename"],
                        "url": url,
                        "output_folder": target["output_folder"],
                    }
                    file_path = self.download_file_direct(info)
                    if file_path:
                        downloaded_files.append({
                            "title": target["title"],
                            "key": key,
                            "filename": target["filename"],
                            "file_path": file_path,
                            "output_folder": target["output_folder"],
                        })
                        print(f"  [OK] Downloaded (direct fallback)\n")

        return downloaded_files

    def _log_page_debug_info(self):
        """Log useful debug information about the page when discovery fails."""
        try:
            # Log all links on the page that contain 'zip' or 'download'
            all_links = self.driver.find_elements(By.TAG_NAME, "a")
            zip_links = []
            for link in all_links:
                href = link.get_attribute("href") or ""
                if "zip" in href.lower() or "download" in href.lower():
                    zip_links.append(href)

            if zip_links:
                self.logger.debug(f"Potential download links found: {zip_links}")
            else:
                self.logger.debug("No links with 'zip' or 'download' in href found")

            # Log page title and URL for debugging
            self.logger.debug(f"Current page title: {self.driver.title}")
            self.logger.debug(f"Current URL: {self.driver.current_url}")

            # Log a summary of major page sections
            sections = self.driver.find_elements(By.CSS_SELECTOR, "section, div[id]")
            ids = [s.get_attribute("id") for s in sections if s.get_attribute("id")]
            if ids:
                self.logger.debug(f"Page section IDs: {ids}")

        except Exception as e:
            self.logger.debug(f"Debug info collection failed: {e}")

    # ------------------------------------------------------------------
    # Legacy method wrappers (kept for backward compatibility)
    # ------------------------------------------------------------------

    def scroll_to_download_section(self):
        """Legacy wrapper - calls scroll_to_downloads()"""
        return self.scroll_to_downloads()

    def get_download_links(self):
        """Legacy: extract download links via discovery."""
        links = self._discover_zip_links()
        return [{"title": l["title"], "url": l["href"]} for l in links]

    def filter_target_downloads(self, all_downloads):
        """Legacy: filter discovered links to target datasets."""
        filtered = []
        for download in all_downloads:
            for key, target in config.DOWNLOAD_TARGETS.items():
                url_pattern = target.get("url_pattern", target["filename"]).lower()
                if url_pattern in download.get("url", "").lower():
                    download["key"] = key
                    download["filename"] = target["filename"]
                    download["output_folder"] = target["output_folder"]
                    filtered.append(download)
                    break
        self.logger.info(f"Filtered to {len(filtered)} target downloads")
        return filtered

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    def download_files(self):
        """
        Main method to download target files.
        Uses dynamic discovery + click-based downloads.
        Falls back to direct URL downloads if click fails.
        """

        try:
            self.setup_driver()
            self.navigate_to_page()

            # Handle cookie consent
            self.handle_cookie_consent()

            # Scroll to download area
            self.scroll_to_downloads()

            target_count = len(config.DOWNLOAD_TARGETS)

            print(f"\n{'=' * 60}")
            print(f"Downloading {target_count} file(s) - Dynamic discovery")
            print(f"{'=' * 60}\n")

            downloaded_files = self.find_and_click_downloads()

            print(f"\n{'=' * 60}")
            print(f"Download complete: {len(downloaded_files)} of {target_count} successful")
            print(f"{'=' * 60}\n")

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


if __name__ == "__main__":
    main()
