# parser.py
# Unzips and organizes downloaded Epoch AI data files

import os
import zipfile
import shutil
import logging
import config

logger = logging.getLogger(__name__)


class EpochAIParser:
    """Extracts and organizes ZIP files into proper folder structure"""

    def __init__(self):
        self.debug = config.DEBUG_MODE
        self.logger = logger

    def create_output_directories(self):
        """Create output directories for timestamped and latest folders"""

        # Create timestamped output directory
        os.makedirs(config.OUTPUT_DIR, exist_ok=True)

        # Create latest output directory
        os.makedirs(config.LATEST_OUTPUT_DIR, exist_ok=True)

        # Create subfolders in both timestamped and latest
        for folder_name in config.OUTPUT_FOLDERS.keys():
            timestamped_folder = os.path.join(config.OUTPUT_DIR, folder_name)
            latest_folder = os.path.join(config.LATEST_OUTPUT_DIR, folder_name)

            os.makedirs(timestamped_folder, exist_ok=True)
            os.makedirs(latest_folder, exist_ok=True)

        self.logger.info("Output directories created")

    def extract_zip_file(self, zip_path, output_folder_name, dataset_key=None):
        """
        Extract a ZIP file to the appropriate output folder.

        Args:
            zip_path: Path to the ZIP file
            output_folder_name: Name of the output folder (e.g., 'aimodels-mlhardware' or 'benchmark')
            dataset_key: Dataset identifier (e.g., 'AI_MODELS', 'ML_HARDWARE') for README renaming

        Returns:
            List of extracted file paths
        """

        self.logger.info(f"Extracting {os.path.basename(zip_path)}...")

        try:
            # Determine output paths
            timestamped_output = os.path.join(config.OUTPUT_DIR, output_folder_name)
            latest_output = os.path.join(config.LATEST_OUTPUT_DIR, output_folder_name)

            extracted_files = []

            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                # Get list of files in ZIP
                file_list = zip_ref.namelist()
                self.logger.info(f"  Found {len(file_list)} files in ZIP")

                # Extract all files
                for file_name in file_list:
                    # Check if this is a README and if one already exists
                    actual_file_name = file_name
                    if file_name.lower() == 'readme.md' and dataset_key:
                        # Check if README already exists in target folder
                        readme_path = os.path.join(timestamped_output, 'README.md')
                        if os.path.exists(readme_path):
                            # Rename this README to avoid conflict
                            if dataset_key == 'ML_HARDWARE':
                                actual_file_name = 'README_ml_hardware.md'
                            elif dataset_key == 'AI_MODELS':
                                actual_file_name = 'README_ai_models.md'
                            else:
                                actual_file_name = f'README_{dataset_key.lower()}.md'

                            self.logger.info(f"  README conflict detected - renaming to {actual_file_name}")

                    # Extract to timestamped folder
                    if actual_file_name != file_name:
                        # Need to rename: extract to temp location first to avoid overwriting
                        import tempfile
                        temp_dir = tempfile.mkdtemp()
                        zip_ref.extract(file_name, temp_dir)
                        temp_path = os.path.join(temp_dir, file_name)
                        final_path = os.path.join(timestamped_output, actual_file_name)
                        shutil.move(temp_path, final_path)
                        os.rmdir(temp_dir)
                        extracted_path = final_path
                    else:
                        zip_ref.extract(file_name, timestamped_output)
                        extracted_path = os.path.join(timestamped_output, file_name)

                    # Also copy to latest folder
                    latest_path = os.path.join(latest_output, actual_file_name)

                    # Create parent directory if needed
                    os.makedirs(os.path.dirname(latest_path), exist_ok=True)

                    # Copy to latest
                    if os.path.isfile(extracted_path):
                        shutil.copy2(extracted_path, latest_path)

                    extracted_files.append(extracted_path)

                    self.logger.debug(f"  Extracted: {actual_file_name}")

            self.logger.info(f"  Extraction complete: {len(extracted_files)} files")
            return extracted_files

        except zipfile.BadZipFile:
            self.logger.error(f"Invalid ZIP file: {zip_path}")
            return []
        except Exception as e:
            self.logger.error(f"Error extracting ZIP file: {e}")
            return []

    def handle_readme_conflicts(self):
        """
        Handle README.md conflicts when multiple ZIPs have README files.
        Renames README files to be dataset-specific.
        """

        self.logger.info("Checking for README conflicts...")

        # Check aimodels-mlhardware folder (has 2 READMEs)
        aimodels_folder = os.path.join(config.OUTPUT_DIR, 'aimodels-mlhardware')
        aimodels_latest = os.path.join(config.LATEST_OUTPUT_DIR, 'aimodels-mlhardware')

        readme_files = []
        for root, dirs, files in os.walk(aimodels_folder):
            for file in files:
                if file.lower() == 'readme.md':
                    readme_files.append(os.path.join(root, file))

        if len(readme_files) > 1:
            self.logger.warning(f"Found {len(readme_files)} README.md files in aimodels-mlhardware")
            self.logger.info("Renaming README files to avoid conflicts...")

            # Rename the second README to README_ml_hardware.md
            # (Assuming first is from ai_models, second is from ml_hardware)
            for i, readme_path in enumerate(readme_files):
                if i > 0:  # Keep first one as is, rename others
                    new_name = 'README_ml_hardware.md'
                    new_path = os.path.join(os.path.dirname(readme_path), new_name)

                    # Rename in timestamped folder
                    os.rename(readme_path, new_path)
                    self.logger.info(f"  Renamed: README.md -> {new_name}")

                    # Also rename in latest folder
                    latest_readme = readme_path.replace(config.OUTPUT_DIR, config.LATEST_OUTPUT_DIR)
                    latest_new_path = new_path.replace(config.OUTPUT_DIR, config.LATEST_OUTPUT_DIR)

                    if os.path.exists(latest_readme):
                        os.rename(latest_readme, latest_new_path)

    def get_extraction_summary(self):
        """
        Generate a summary of extracted files.
        Returns dict with folder names and file counts.
        """

        summary = {}

        for folder_name in config.OUTPUT_FOLDERS.keys():
            folder_path = os.path.join(config.OUTPUT_DIR, folder_name)

            # Count files (recursively)
            file_count = 0
            for root, dirs, files in os.walk(folder_path):
                file_count += len(files)

            summary[folder_name] = file_count

        return summary

    def parse_downloads(self, downloaded_files):
        """
        Main method to extract and organize all downloaded files.

        Args:
            downloaded_files: List of dicts with 'file_path', 'output_folder', etc.

        Returns:
            Dict with extraction summary
        """

        self.logger.info(f"\nProcessing {len(downloaded_files)} ZIP file(s)")

        # Create output directories
        self.create_output_directories()

        # Extract each ZIP file
        extraction_results = []

        for i, file_info in enumerate(downloaded_files, 1):
            zip_path = file_info['file_path']
            output_folder = file_info['output_folder']
            title = file_info['title']
            dataset_key = file_info.get('key')  # Get dataset key for README renaming

            print(f"[{i}/{len(downloaded_files)}] Extracting {title}")

            extracted_files = self.extract_zip_file(zip_path, output_folder, dataset_key)

            if extracted_files:
                extraction_results.append({
                    'title': title,
                    'output_folder': output_folder,
                    'file_count': len(extracted_files)
                })
                print(f"  [OK] {len(extracted_files)} files extracted\n")
            else:
                print(f"  [FAILED] Extraction failed\n")

        # Handle README conflicts
        self.handle_readme_conflicts()

        # Generate summary
        summary = self.get_extraction_summary()

        self.logger.info("All extractions complete")

        return {
            'extraction_results': extraction_results,
            'summary': summary
        }


def main():
    """Test the parser with sample data"""
    import sys

    if len(sys.argv) < 2:
        print("Usage: python parser.py <zip_file> <output_folder>")
        sys.exit(1)

    zip_file = sys.argv[1]
    output_folder = sys.argv[2] if len(sys.argv) > 2 else 'test_output'

    parser = EpochAIParser()

    # Create fake download info
    download_info = [{
        'title': 'Test File',
        'file_path': zip_file,
        'output_folder': output_folder
    }]

    result = parser.parse_downloads(download_info)

    print("\nExtraction Summary:")
    for folder, count in result['summary'].items():
        print(f"  {folder}: {count} files")


if __name__ == '__main__':
    main()
