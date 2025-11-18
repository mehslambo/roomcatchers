import os
import random
from time import sleep
import time
from datetime import datetime
import requests
import shutil
import fb_login
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.webdriver.support.relative_locator import locate_with
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
import firebase_admin
from firebase_admin import credentials, firestore
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromiumService
from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.core.os_manager import ChromeType
from selenium.webdriver.firefox.service import Service as FirefoxService
from webdriver_manager.firefox import GeckoDriverManager
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.common.keys import Keys
import sys
import traceback

# Define the interval between mouse movements in seconds
MOVEMENT_INTERVAL = 60  # 1 minute
message_in_progress = False

class FacebookBot:
    def __init__(self):
        # Get DISPLAY from the environment (default to ':99' if not set)
        os.environ['DISPLAY'] = os.getenv('DISPLAY', ':99')
        print(f"✅ Using DISPLAY={os.environ['DISPLAY']}")

        # 🔹 Get WebDriver Port from Environment (Default: 4444)
        port = os.getenv("WEBDRIVER_PORT", "4444")

        # Setup browser options and driver
        options = FirefoxOptions()
        options.binary_location = '/usr/bin/firefox-esr'
        self.browser = webdriver.Firefox(options=options, service=FirefoxService(GeckoDriverManager().install(), port=int(port)))
        self.wait = WebDriverWait(self.browser, 20)

        self.browser.set_window_size(2665, 2096)
        print('script started')
        sys.stdout.flush()
        
        # Load credentials from environment variables
        self.email = os.getenv("FB_EMAIL")
        self.password = os.getenv("FB_PASSWORD")

        print("email: ", self.email)
        print("pw: ", self.password)

        if not self.email or not self.password:
            raise ValueError("❌ Missing Facebook credentials! Please set FB_EMAIL and FB_PASSWORD.")
        
        self.log_into_facebook()

    def log_into_facebook(self):
        """Logs into Facebook Messenger."""
        sleep_duration_Loading_account = random.randint(7, 12)
        self.browser.get('https://www.facebook.com/')
        sleep(sleep_duration_Loading_account)


        #Accpet cookies
        try:
            self.browser.find_element(By.XPATH, "/html/body/div[3]/div[2]/div/div/div/div/div[3]/div[2]/div/div[2]/div[1]").click()
        except:
            print("no cookies to accept")
            sys.stdout.flush()

        
        self.browser.save_screenshot("screenshot1.png")
        # Enter email and password and log in
        username = self.browser.find_element(By.ID, "email")
        password = self.browser.find_element(By.ID, "pass")
        username.send_keys(self.email)
        password.send_keys(self.password)
        sleep(5)
        
          # Save HTML content to a file
        html_content = self.browser.page_source
        with open('page.html', 'w', encoding='utf-8') as file:
            file.write(html_content)
        print("wrote to file")
        sys.stdout.flush()
        
        self.browser.save_screenshot("screenshot2.png")
        login_button_xpaths = ["//*[@id='loginbutton']", "//*[@data-testid='royal-login-button']"]
        for login_button_xpath in login_button_xpaths:    
            try:
                submit = self.browser.find_element(By.XPATH, login_button_xpath).click()
                print("login button xpath worked: ", login_button_xpath)
                sys.stdout.flush()
            except:
                print("login button xpath didnt work: ", login_button_xpath)
                sys.stdout.flush()
        print("login button clicked, time to approve login")
        sys.stdout.flush()
        sleep(20)
        # Save HTML content to a file
        html_content = self.browser.page_source
        with open('page.html', 'w', encoding='utf-8') as file:
            file.write(html_content)
        print("wrote to file")
        sys.stdout.flush()
        self.browser.save_screenshot("screenshot3.png")
        self.browser.get('https://www.facebook.com/')
        sleep(5)
        self.browser.save_screenshot("screenshot4.png")
        
    def get_page(self, url):
        self.browser.switch_to.window(self.browser.window_handles[-1])
        start_time = time.time()  # Start timing the page load
        self.browser.get(url)
        load_time = time.time() - start_time  # Calculate load time
        print(f"Page loaded in {load_time:.2f} seconds")
        sys.stdout.flush()
        sleep_duration_Loading_account = random.randint(7, 12)
        sleep(sleep_duration_Loading_account)
        html_content = self.browser.page_source
        sys.stdout.flush()
        return html_content

    def switch_user_RoomCatchers(self):
        try:
            # Step 1: Click the "Your profile" button
            profile_button = self.wait.until(EC.element_to_be_clickable((By.XPATH, "//div[@aria-label='Your profile' and @role='button']")))
            profile_button.click()
            print("✅ Clicked on 'Your profile' button.")
    
            # Step 2: Click the "Switch to RoomCatchers" button
            roomcatchers_button = self.wait.until(EC.element_to_be_clickable((By.XPATH, "//div[@aria-label='Switch to RoomCatchers' and @role='button']")))
            roomcatchers_button.click()
            print("✅ Clicked on 'Switch to RoomCatchers' button.")
        except Exception as e:
            print(f"Error: {e}")

    def make_a_post(self, group_url, image_urls, text):
        """Posts in a Facebook group and handles errors properly."""
        
        try:
            sleep(5)
            self.browser.get(group_url)
    
            # 🔹 Step 3: Click the "Write something..." text box
            write_something_box = self.wait.until(
                EC.element_to_be_clickable((By.XPATH, "//span[contains(text(), 'Write something...')]"))
            )
            self.browser.save_screenshot("screenshot5.png")
             # Save HTML content to a file
            html_content = self.browser.page_source
            with open('page.html', 'w', encoding='utf-8') as file:
                file.write(html_content)
            print("wrote to file")
            sys.stdout.flush()
            write_something_box.click()
            print("✅ Clicked on 'Write something...' text box.")

            sleep(5)
            self.browser.save_screenshot("clicked_on_write_something_box.png")
    
            # 🔹 Inputs text one character at a time to avoid reordering issues.
            actions = ActionChains(self.browser)
            text = text + "\n" # add an enter to accept the last hashtag when a list appears
            for char in text:
                if char == "\n":  
                    actions.send_keys(Keys.SHIFT, Keys.ENTER)  # Simulate new line
                else:
                    actions.send_keys(char)
                actions.perform()
                sleep(0.02)  # Small delay for stability
            print("✅ Text was input successfully.")
    
            sleep(5)
            sys.stdout.flush()

            self.browser.save_screenshot("text_was_input.png")
            
            if image_urls:
                # 🔹 Step 4: Click the 'Photo/video' button
                write_something_box = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[@aria-label='Photo/video' and @role='button']"))
                )
                write_something_box.click()
                print("✅ Clicked on 'Photo/video' button.")
        
                # 🔹 Make a new directory for images
                download_dir = os.path.join(os.getcwd(), "downloaded_images")
                os.makedirs(download_dir, exist_ok=True)
        
                file_paths = self.download_images(image_urls, download_dir)
        
                # 🔹 Wait for the file input field
                file_input = WebDriverWait(self.browser, 10).until(
                    EC.presence_of_element_located((By.XPATH, "//input[@type='file' and contains(@accept, 'matroska')]"))
                )
        
                sleep(5)
        
                # 🔹 Upload Multiple Files
                file_input.send_keys("\n".join(file_paths))
        
                sleep(5)
        
                print("✅ Multiple images uploaded successfully!")
        
                sleep(5)

                self.browser.save_screenshot("images_uploaded.png")
        
                # 🔹 Delete the directory after uploading all files
                print(f"🗑️ Deleting directory: {download_dir}")
                shutil.rmtree(download_dir)
                print("✅ Directory deleted successfully.")
    
            # 🔹 Click the 'Post' button
            post_button = self.wait.until(
                EC.element_to_be_clickable((By.XPATH, "//div[@aria-label='Post' and @role='button']"))
            )
            post_button.click()
            print("✅ Clicked on 'Post' button.")
            sys.stdout.flush()
            self.browser.save_screenshot("post_button_clicked.png")
    
        except Exception as e:
            # Error Handling: Capture Exception Details
            exception_type = type(e).__name__
            error_message = str(e)
            stack_trace = traceback.format_exc()
    
            print("❌ Exception Type:", exception_type)
            print("❌ Error Message:", error_message)
            print("❌ Stack Trace:", stack_trace)
            sys.stdout.flush()
    
            # 🔹 Send an email notification
            fb_login.sendMail("Post failed", f"Error: {error_message}\n\n{stack_trace}")
            
            # Ensure the browser is closed properly
            self.browser.quit()
            print("🚪 Browser closed.")
            
    
    def download_images(self, image_urls, download_dir):
        """Downloads multiple images and ensures filenames have .png extension."""
        
        os.makedirs(download_dir, exist_ok=True)  # Ensure directory exists
        file_paths = []
        
        for index, url in enumerate(image_urls, start=1):
            try:
                # 🔹 Ensure a valid filename with .png extension
                filename = f"image_{index:03d}.png"  # Example: image_001.png
                file_path = os.path.abspath(os.path.join(download_dir, filename))  # Absolute path
    
                # 🔹 Download image
                response = requests.get(url, timeout=10)
                response.raise_for_status()
    
                with open(file_path, "wb") as file:
                    file.write(response.content)
    
                file_paths.append(file_path)  # Store absolute path for upload
                print(f"✅ Image {index} downloaded: {file_path}")
    
            except requests.exceptions.RequestException as e:
                print(f"❌ Error downloading image {index}: {e}")
        
        return file_paths
