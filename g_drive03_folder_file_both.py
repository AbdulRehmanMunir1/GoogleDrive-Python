"""
Chrome Profile Manager with Playwright
This script helps manage Chrome browser profiles and launch them with Playwright automation.
"""

"""
Steps:
1. Get user input for folder name and file path to upload
2. Terminate any existing Chrome processes
3. Load Chrome profiles from JSON file or extract them if not found
4. Let user select a Chrome profile to use
5. Launch Chrome browser with selected profile using Playwright
6. Navigate to Google Drive and open My Drive
7. Check if specified folder exists:
   - If exists: Open the folder
   - If not exists: Create new folder and open it
8. If file path provided:
   - Upload the file to the opened folder
   - Handle file overwrite if needed
9. Wait for user to press Enter before closing browser
10. Log all operations and handle any errors
"""

import os
import json
import subprocess
from pathlib import Path
import sys
from datetime import datetime
import asyncio
from playwright.async_api import async_playwright

# ==============================================
# Constants
# ==============================================
CHROME_EXECUTABLE_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
CHROME_USER_DATA_DIR = r"C:\Users\Tech Planet 3rd  84a\AppData\Local\Google\Chrome\User Data"
LOG_FILE = "chrome_profile_manager.log"

# ==============================================
# User Input Functions
# ==============================================
def get_user_input():
    """Get all required inputs from the user."""
    print("\n=== Google Drive Automation Setup ===")
    
    # Display operation menu
    print("\nSelect operation to perform:")
    print("1. Upload file")
    print("2. Download file")
    print("3. Upload folder")
    print("4. Download folder")
    
    while True:
        try:
            operation = int(input("\nEnter operation number (1-4): "))
            if 1 <= operation <= 4:
                break
            print("Invalid operation number. Please choose between 1-4.")
        except ValueError:
            print("Invalid input. Please enter a number.")
    
    # Get folder name
    folder_name = input("\nEnter the folder name to create/open: ")
    
    # Get file/folder path based on operation
    if operation in [1, 3]:  # Upload operations
        path_prompt = "Enter the full path of the file/folder to upload: "
    else:  # Download operations
        path_prompt = "Enter the name of the file/folder to download: "
    
    path = input(path_prompt)
    
    return operation, folder_name, path

# ==============================================
# Logging Functions
# ==============================================
def log_event(message):
    """Log events to the log file."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(LOG_FILE, "a") as f:
            f.write(f"{timestamp} - {message}\n")
    except Exception as e:
        print(f"Error writing to log: {e}")

# ==============================================
# Profile Management Functions
# ==============================================
def get_profile_name_by_display(base_path, display_name):
    """Find Chrome profile directory by display name."""
    local_state_path = os.path.join(base_path, "Local State")
    try:
        with open(local_state_path, "r", encoding="utf-8") as f:
            local_state = json.load(f)
        profiles = local_state.get("profile", {}).get("info_cache", {})
        for dir_name, profile_info in profiles.items():
            if profile_info.get("name") == display_name:
                return dir_name
        return None
    except Exception as e:
        print(f"Error reading profile info: {e}")
        return None

def extract_chrome_profiles():
    """Extract Chrome profiles and save them to a JSON file."""
    user_data_dir = Path(os.path.expanduser("~")) / "AppData" / "Local" / "Google" / "Chrome" / "User Data"

    if not user_data_dir.exists():
        print("Chrome user data directory not found")
        return []

    profiles = []
    for entry in user_data_dir.iterdir():
        if entry.is_dir() and (entry.name == "Default" or entry.name.startswith("Profile")):
                profile_path = str(entry.resolve())
                profiles.append({
                        "Drive": os.path.splitdrive(profile_path)[0],
                        "Path": profile_path,
                "Name": entry.name,
                "DirectoryName": entry.name,
            })

    with open("chrome_profiles_list.json", "w") as f:
        json.dump(profiles, f, indent=4)

    print(f"Successfully saved {len(profiles)} profiles to chrome_profiles_list.json")
    return profiles

def select_profile(profiles):
    """Display available profiles and let user select one."""
    print("\nAvailable Chrome Profiles:")
    print("0. Default Profile (if available)")
    for i, profile in enumerate(profiles):
        print(f"{i+1}. {profile['Name']} (Path: {profile['Path']})")

    while True:
        try:
            choice = int(input("Enter the number of the profile you want to use: "))
            if 0 <= choice <= len(profiles):
                break
                print("Invalid profile number. Please choose from the list.")
        except ValueError:
            print("Invalid input. Please enter a number.")

    if choice == 0:
        default_profile = next((p for p in profiles if p["Name"] == "Default"), None)
        if not default_profile:
            print("Default profile not found. Please select another profile.")
            return select_profile(profiles)
        return default_profile
    return profiles[choice - 1]

# ==============================================
# Google Drive Operations
# ==============================================
async def check_folder_exists(page, folder_name):
    """Check if the folder already exists."""
    try:
        folder_locator = page.locator(f'div[aria-label="Google Drive Folder: {folder_name}"]')
        await folder_locator.wait_for(timeout=2000)
        return True
    except:
        return False

async def create_folder(page, folder_name):
    """Create a new folder if it doesn't exist."""
    try:
        # Click the New button
        await page.locator('button[guidedhelpid="new_menu_button"]').click()
        await page.wait_for_timeout(1000)
        
        # Click on "New Folder" in the dropdown
        await page.locator('div[role="menuitem"]:has-text("New Folder")').click()
        await page.wait_for_timeout(1000)
        
        # Type the folder name and press Enter
        await page.locator('input[value="Untitled folder"]').fill(folder_name)
        await page.keyboard.press('Enter')
        await page.wait_for_timeout(2000)
        print(f"Created new folder: {folder_name}")
    except Exception as e:
        print(f"Error creating folder: {e}")

async def open_folder(page, folder_name):
    """Open the folder by double-clicking."""
    try:
        folder_locator = page.locator(f'div[aria-label="Google Drive Folder: {folder_name}"]')
        await folder_locator.dblclick()
        await page.wait_for_timeout(2000)
        print(f"Opened folder: {folder_name}")
    except Exception as e:
        print(f"Error opening folder: {e}")

async def upload_file(page, file_path):
    """Upload a file from the local system using set_input_files method."""
    # Step 1: Validate input
    if not file_path:
        print("No file path provided. Skipping upload.")
        return
        
    try:
        # Step 2: Check if file exists
        if not os.path.exists(file_path):
            print(f"File not found: {file_path}")
            return

        # Step 3: Get file name for logging
        file_name = os.path.basename(file_path)
        print(f"Step 8.1: Preparing to upload: {file_name}")

        # Step 4: Click the New button to open upload menu
        print("Step 8.2: Clicking New button...")
        await page.locator('button[guidedhelpid="new_menu_button"]').click()
        await page.wait_for_timeout(1000)
        
        # Step 5: Select File upload option from dropdown using the more specific selector
        print("Step 8.3: Selecting File upload option...")
        # Use the more specific selector for the second File upload menu item
        await page.locator('div[role="menuitem"][aria-label="File upload Alt+C then U"]').click()
        await page.wait_for_timeout(1000)
        
        # Step 6: Wait for file input element to be ready
        print("Step 8.4: Waiting for file input to be ready...")
        # Wait for the file input to be present in the DOM and attached to the page
        await page.wait_for_selector('input[type="file"]', state='attached')
        await page.wait_for_timeout(1000)
        
        # Step 7: Upload the file using set_input_files
        print("Step 8.5: Setting file to upload...")
        # Use Playwright's set_input_files method to upload the file
        # This method directly sets the file to the input element
        await page.set_input_files('input[type="file"]', file_path)
        
        # Step 8: Handle file overwrite dialog if it appears
        print("Step 8.6: Checking for file overwrite dialog...")
        try:
            # Wait for the overwrite dialog to appear (timeout after 3 seconds)
            overwrite_button = await page.wait_for_selector('button:has-text("Upload")', timeout=3000)
            if overwrite_button:
                print("File already exists. Clicking Upload to overwrite...")
                await overwrite_button.click()
        except:
            print("No overwrite dialog appeared, proceeding with upload...")
        
        # Step 9: Wait for upload to complete
        print("Step 8.7: Waiting for upload to complete...")
        # Wait for the upload process to complete
        await page.wait_for_timeout(5000)
        
        # Step 10: Verify upload success
        # Check if the file name appears on the page to confirm upload
        try:
            await page.wait_for_selector(f'text="{file_name}"', timeout=5000)
            print(f"Successfully uploaded file: {file_name}")
        except:
            print("Warning: Could not verify file upload. Please check manually.")
        
    except Exception as e:
        # Step 11: Handle any errors during the upload process
        print(f"\nError in file upload: {e}")
        log_event(f"Error uploading file: {e}")

# ==============================================
# Main Browser Operations
# ==============================================
async def launch_browser_with_playwright(profile_name, folder_name, file_path):
    """Launch Chrome browser using Playwright with the specified profile."""
    async with async_playwright() as p:
        try:
            print("\n=== Starting Browser Operations ===")
            print("Step 1: Launching Chrome browser...")
            browser = await p.chromium.launch_persistent_context(
                user_data_dir=CHROME_USER_DATA_DIR,
                headless=False,
                executable_path=CHROME_EXECUTABLE_PATH,
                args=[
                    f"--profile-directory={profile_name}",
                    "--disable-blink-features=AutomationControlled",
                    "--disable-features=IsolateOrigins,site-per-process",
                    "--disable-site-isolation-trials"
                ],
                ignore_default_args=["--enable-automation"]
            )
            
            print("Step 2: Creating new page...")
            page = await browser.new_page()
            
            # Additional settings to prevent detection
            await page.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });
            """)
            
            print("Step 3: Navigating to Google Drive...")
            await page.goto("https://drive.google.com/drive/home")
            await page.wait_for_timeout(2000)
            
            print("Step 4: Opening My Drive...")
            await page.locator('span[aria-label="My Drive"]').click()
            await page.wait_for_timeout(1000)

            print("\n=== Folder Operations ===")
            print("Step 5: Checking if folder exists...")
            folder_exists = await check_folder_exists(page, folder_name)
            
            if folder_exists:
                print(f"Step 6: Folder '{folder_name}' found, opening...")
                await open_folder(page, folder_name)
            else:
                print(f"Step 6: Folder '{folder_name}' not found, creating new folder...")
                await create_folder(page, folder_name)
                print("Step 7: Opening newly created folder...")
                await open_folder(page, folder_name)
            
            if file_path:
                print("\n=== File Upload Operations ===")
                print("Step 8: Starting file upload process...")
                await upload_file(page, file_path)
            
            print("\n=== Operation Complete ===")
            print("All operations completed successfully!")
            print("You can now interact with the browser manually.")
            input("\nPress Enter to close the browser...")
            
            print("Closing browser...")
            await browser.close()
            print("Browser closed successfully!")
            
        except Exception as e:
            print(f"\nError in browser operations: {e}")
            log_event(f"Error launching browser with Playwright: {e}")

# ==============================================
# Main Program
# ==============================================
def main():
    """Main entry point for the script."""
    try:
        print("\n=== Google Drive Automation Setup ===")
        print("Step 1: Getting user inputs...")
        operation, folder_name, path = get_user_input()
        
        print("\nStep 2: Terminating existing Chrome processes...")
        subprocess.run(["taskkill", "/F", "/IM", "chrome.exe"], shell=True, check=False)
        
        print("\nStep 3: Loading Chrome profiles...")
        try:
            with open("chrome_profiles_list.json", "r") as f:
                profiles = json.load(f)
        except FileNotFoundError:
            print("Profiles file not found - extracting profiles...")
            profiles = extract_chrome_profiles()
            if not profiles:
                print("No profiles found. Exiting.")
                return
        
        print("\nStep 4: Selecting Chrome profile...")
        selected_profile = select_profile(profiles)
        print(f"Selected profile: {selected_profile['Name']}")
        
        print("\nStep 5: Starting browser operations...")
        asyncio.run(launch_browser_with_playwright(
            selected_profile['DirectoryName'],
            folder_name,
            path if operation in [1, 3] else None  # Only pass path for upload operations
        ))
        
        print("\n=== Operation Summary ===")
        print(f"Operation: {['Upload file', 'Download file', 'Upload folder', 'Download folder'][operation-1]}")
        print(f"Folder: {folder_name}")
        if path:
            print(f"Path: {path}")
        print(f"Profile used: {selected_profile['Name']}")
        
        log_event(f"Completed {['upload file', 'download file', 'upload folder', 'download folder'][operation-1]} operation with profile: {selected_profile['Name']}")
        
    except Exception as e:
        print(f"\nError in main program: {e}")
        log_event(f"Error in main program: {e}")

if __name__ == "__main__":
    main()
