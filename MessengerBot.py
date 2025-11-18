import os
import random
from time import sleep
from datetime import datetime
import pytz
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
from bs4 import BeautifulSoup

# Define the interval between mouse movements in seconds
MOVEMENT_INTERVAL = 60  # 1 minute
message_in_progress = False

class MessengerBot:
    def __init__(self):
        os.environ['DISPLAY'] = ':99'

        # Setup browser options and driver
        options = FirefoxOptions()
        options.binary_location = '/usr/bin/firefox-esr'
        self.browser = webdriver.Firefox(options=options, service=FirefoxService(GeckoDriverManager().install()))
        self.wait = WebDriverWait(self.browser, 20)

        self.browser.set_window_size(2665, 1096)
        print('script started')
        sys.stdout.flush()

        
        self.log_into_messenger()
        self.browser.save_screenshot("before_login.png")
        self.log_into_messenger()
        self.browser.save_screenshot("after_login.png")
        #self.handle_pin_and_focus_in_chatbox()

    def log_into_messenger(self):
        """Logs into Facebook Messenger."""
        sleep_duration_Loading_account = random.randint(7, 12)
        self.browser.get('https://www.messenger.com/t/')
        sleep(sleep_duration_Loading_account)

        # Enter email and password and log in
        username = self.browser.find_element(By.ID, "email")
        password = self.browser.find_element(By.ID, "pass")
        username.send_keys(os.environ.get("FB_EMAIL"))
        password.send_keys(os.environ.get("FB_PASSWORD"))
        sleep(5)
        submit = self.browser.find_element(By.XPATH, "//*[@id='loginbutton']").click()
        sleep(20)
        #self.browser.get('https://www.messenger.com/t/')
        sleep(5)

        # Save HTML content to a file
        html_content = self.browser.page_source
        with open('page.html', 'w', encoding='utf-8') as file:
            file.write(html_content)
        #print("wrote to file")
        sys.stdout.flush()

        # Handle "continue as login" buttons
        try:
            continue_as_login = self.wait.until(EC.element_to_be_clickable((By.XPATH, '/html/body/div/div/div/div[1]/div[1]/div/div[2]/div/button')))
            continue_as_login.click()
        except TimeoutException:
            print("continue as login type 1 not found")
            sys.stdout.flush()

        try:
            continue_as_login = self.wait.until(EC.element_to_be_clickable((By.XPATH, '/html/body/div/div/div[1]/div/div/div/div/div[1]/div/div[2]/div/div[7]/div[1]/div/div[1]/div/button')))
            continue_as_login.click()
        except TimeoutException:
            print("continue as login type 2 not found")
            sys.stdout.flush()
        
    def send_message_return_chat_id(self, fb_id, msg):
        """Sends a message to a Facebook Messenger user."""
        self.browser.switch_to.window(self.browser.window_handles[-1])
        sleep_duration_Loading_account = random.randint(7, 12)
        self.wait = WebDriverWait(self.browser, 20)
    
        self.browser.get(f'https://www.messenger.com/t/{fb_id}')
    
        handle_pin_and_focus_in_chatbox_sucess = False
        retry_count = 0
        max_retries = 3
        #send an email and exit after 3 unsuccessful tries.
        while not handle_pin_and_focus_in_chatbox_sucess and retry_count < max_retries:
            handle_pin_and_focus_in_chatbox_sucess = self.handle_pin_and_focus_in_chatbox()
            if not handle_pin_and_focus_in_chatbox_sucess:
                print(f"handle_pin_and_focus_in_chatbox unsuccessful for author {fb_id}, retrying ({retry_count + 1}/{max_retries})")
                retry_count += 1
                self.browser.get(f'https://www.messenger.com/t/{fb_id}')
    
        if not handle_pin_and_focus_in_chatbox_sucess:
            print("Max retries reached. Sending email and exiting.")
            fb_login.sendMail("AdSender Stopped", f"Failed to handle pin and focus in chatbox for author {fb_id} after {max_retries} retries.")
            sys.exit(1)

        sleep(sleep_duration_Loading_account)



        # Send the message
        actions = ActionChains(self.browser)
        actions.send_keys(msg)
        actions.perform()
        print("about to press send button")
        sleep(2)
        sys.stdout.flush()
        self.browser.save_screenshot("screenshot6.png")

        # Save HTML content to a file
        html_content = self.browser.page_source
        with open('page1.html', 'w', encoding='utf-8') as file:
            file.write(html_content)
        print("wrote to file")

        send_btn_xpaths = [
            "//*[@aria-label='Press Enter to send']",
            "/html/body/div[1]/div/div/div/div/div[2]/div/div/div[1]/div[1]/div/div[3]/div/div[2]/div[2]/div/div/div[2]/span[2]/div",
            "/html/body/div[1]/div/div/div/div/div[2]/div/div/div[1]/div[1]/div/div[3]/div/div/div[1]/div/div/div/div[1]/div/div[2]/div/div/div/div[2]/div/span[2]/div",
            "/html/body/div[1]/div/div/div/div[2]/div/div/div[1]/div[1]/div[3]/div/div[2]/div[2]/div/div/div/span[2]/div",
            "/html/body/div[1]/div/div/div/div[2]/div/div/div[1]/div[1]/div[3]/div/div/div/div/div/div/div[1]/div/div[2]/div/div/div/div[2]/div/span[2]/div",
            "/html/body/div[1]/div/div/div/div/div[2]/div/div/div[1]/div[1]/div[3]/div/div[2]/div[2]/div/div/div/span[2]/div",
            "/html/body/div[1]/div/div/div/div/div[2]/div/div/div[1]/div[1]/div[3]/div/div/div/div/div/div/div[1]/div/div[2]/div/div/div/div[2]/div/span[2]/div"
        ]

        for xpath in send_btn_xpaths:
            try:
                self.wait.until(EC.presence_of_element_located((By.XPATH, xpath))).click()
                break
            except TimeoutException as e:
                print(f"Send_btn with XPath {xpath} was not found: {e}")
                sys.stdout.flush()

        sleep(5)
        self.browser.save_screenshot("screenshot7.png")
        
        print("Message sent at " + str(datetime.now(pytz.timezone('CET'))))
        print('---')
        sys.stdout.flush()

        
        
        # Retry logic for extracting chat ID
        chat_id = None
        retry_count = 0
        while chat_id is None and retry_count < max_retries:
            current_url = self.browser.current_url
            print("current URL: " + current_url)
            if '/e2ee/t/' in current_url:
                chat_id = current_url.split('/e2ee/t/')[1].split('/')[0]
            elif '/t/' in current_url:
                chat_id = current_url.split('/t/')[1].split('/')[0]
            else:
                print("Chat ID could not be extracted from the URL, retrying...")
                retry_count += 1
                
                #reload the page
                self.browser.get(f'https://www.messenger.com/t/{fb_id}')
                self.handle_pin_and_focus_in_chatbox()
                
                sleep(2)  # Wait a bit before retrying
    
        if chat_id is None:
            print("Max retries reached for extracting chat ID. Sending email and exiting.")
            fb_login.sendMail("AdSender Stopped", f"Failed to extract chat ID for author {fb_id} after {max_retries} retries.")
            sys.exit(1)
    
        print("chat_id: " + chat_id)
        return chat_id
            


    def handle_pin_and_focus_in_chatbox(self):
        try:
            pin_exit_xpaths = [
                "/html/body/div[1]/div/div/div/div[3]/div/div/div[1]/div/div[2]/div/div/div/div/div/div[1]/div[1]/div",
                "/html/body/div[1]/div/div/div/div/div[3]/div/div/div[1]/div/div[2]/div/div/div/div/div/div[1]/div[1]/div"
            ]
            for xpath in pin_exit_xpaths:
                try:
                    self.wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
                    break
                except TimeoutException as e:
                    print(f"Pin exit with XPath {xpath} was not found: {e}")
                    sys.stdout.flush()

            # Handle pin exit prompts
            try:
                self.browser.find_element(By.XPATH, "//*[@id='mw-numeric-code-input-prevent-composer-focus-steal']").click()
                print('about to simulate pin')
                actions = ActionChains(self.browser)
                actions.send_keys(os.environ.get("FB_PIN"))
                actions.perform()
            except (TimeoutException, NoSuchElementException):
                print("Exit pin was not found")
                self.browser.save_screenshot("screenshot4.png")
                sys.stdout.flush()

            # Handle exit confirmation prompts
            try:
                confirm_exit = self.wait.until(EC.element_to_be_clickable((By.XPATH, "/html/body/div[1]/div/div/div/div[3]/div/div/div[1]/div/div[2]/div/div/div/div/div/div[2]/div/div/div/div[2]/div/div/div[2]/div/div/div[2]/div/div")))
                confirm_exit.click()
            except TimeoutException:
                print("Confirm exit was not found")
                self.browser.save_screenshot("screenshot5.png")
                sys.stdout.flush()

            # Handle "continuation" button
            continue_btn_xpaths = [
                "/html/body/div[1]/div/div/div/div/div[2]/div/div/div[1]/div[1]/div[3]/div/div/div/div/div/div/div[1]/div/div[2]/div/div/div/div[2]/div/div[2]/div/div/div/div",
                "/html/body/div[1]/div/div/div/div[2]/div/div/div[1]/div[1]/div[3]/div/div/div/div/div/div/div[1]/div/div[2]/div/div/div/div[2]/div/div[2]/div/div/div/div",
                "/html/body/div[1]/div/div/div/div/div[2]/div/div/div[1]/div[1]/div[3]/div/div/div/div/div/div/div[1]/div/div[2]/div/div/div/div[2]/div/div[2]/div/div/div/div/div[1]/div/span/span/span",
                "/html/body/div[1]/div/div/div/div/div[2]/div/div/div[1]/div[1]/div/div[3]/div/div/div[1]/div/div/div/div[1]/div/div[2]/div/div/div/div[2]/div/div[2]/div/div/div/div"
            ]
            for xpath in continue_btn_xpaths:
                try:
                    html_content = self.browser.page_source
                    with open('page.html', 'w', encoding='utf-8') as file:
                        file.write(html_content)
                    print("wrote to file")
                    print('about to find continue btn')
                    self.browser.save_screenshot("just_before_continuation_btn_press.png")
                    continue_btn = self.wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
                    continue_btn.click()
                    sleep(5)
                    self.browser.save_screenshot("just_after_continuation_btn_press.png")
                    sys.stdout.flush()
                    break
                except TimeoutException as e:
                    self.browser.save_screenshot("screenshot5.png")
                    print(f"Continue btn with XPath {xpath} was not found: {e}")
                    sys.stdout.flush()

            # Find and click the textbox element
            textbox_xpaths = [
                "//*[@role='textbox']",
                "/html/body/div[1]/div/div/div/div[2]/div/div/div[1]/div[1]/div[3]/div/div[2]/div[2]/div/div/div/div/div[4]/div[2]/div/div[1]/div[1]",
                "/html/body/div[1]/div/div/div/div[2]/div/div/div[1]/div[1]/div[3]/div/div/div/div/div/div/div[1]/div/div[2]/div/div/div/div[2]/div/div/div[4]/div[2]/div/div[1]/div[1]"
            ]

            for xpath in textbox_xpaths:
                try:
                    self.wait.until(EC.presence_of_element_located((By.XPATH, xpath))).click()
                    return True  # Return True if a textbox is successfully clicked
                except TimeoutException as e:
                    print(f"textbox with XPath {xpath} was not found: {e}")
                    sys.stdout.flush()

            return False  # Return False if no textbox was successfully clicked

        except NoSuchElementException as e:
            print("Element not found:", e)
            sys.stdout.flush()
            return False
        except Exception as e:
            print("An unexpected error occurred:", e)
            traceback.print_exc()
            sys.stdout.flush()
            return False
    
    def get_last_msg(self):
        """Returns the last message from a given message container."""
        self.browser.switch_to.window(self.browser.window_handles[-1])
        sleep_duration_Loading_account = random.randint(7, 12)
        self.wait = WebDriverWait(self.browser, 20)
        # Locate all message elements
        try:
            messages = self.browser.find_elements(By.XPATH, "//div[@role='gridcell']//div[@dir='auto']")
            if messages:
                last_message_element = messages[-1]
                last_message = last_message_element.text
                print("Last message:", last_message)
                return last_message
            else:
                print("No messages found in the chat.")
                return None
        except NoSuchElementException as e:
            print("Element not found while retrieving the last message:", e)
            sys.stdout.flush()
        except TimeoutException:
            print("Timeout while waiting for messages to load.")
            sys.stdout.flush()
        except Exception as e:
            print("An unexpected error occurred while retrieving the last message:", e)
            traceback.print_exc()
            sys.stdout.flush()

    def get_new_message_chat_ids(self, html_file_path=None):
        """Checks for new messages and returns a list of chat ids."""
        try:
            if html_file_path:
                # Load the HTML content from the file
                with open(html_file_path, 'r', encoding='utf-8') as file:
                    html_content = file.read()
            else:
                # Load the page content from the live website
                #self.browser.get('https://www.messenger.com/t/')
                sleep(random.randint(7, 12))
                html_content = self.browser.page_source

            # Parse the HTML content
            soup = BeautifulSoup(html_content, 'html.parser')

            # Find all message containers
            message_containers = soup.find_all('a', href=True)

            new_message_chat_ids = []

            for container in message_containers:
                # Check if the container has a blue dot indicating a new message
                blue_dot = container.find('div', {'aria-hidden': 'true', 'role': 'button'})
                if blue_dot:
                    # Extract the author ID from the href attribute
                    href = container['href']
                    if '/e2ee/t/' in href:
                        author_id = href.split('/e2ee/t/')[1].split('/')[0]
                    elif '/t/' in href:
                        author_id = href.split('/t/')[1].split('/')[0]
                    else:
                        continue

                    if author_id not in new_message_chat_ids:
                        new_message_chat_ids.append(author_id)

            return new_message_chat_ids

        except Exception as e:
            print("An unexpected error occurred while checking for new messages:", e)
            traceback.print_exc()
            return []
        
    def switch_message_window(self, chat_id):
        # Click on the message container to open the chat
        try:
            # Try to find the element with the '/e2ee/t/' pattern
            element = WebDriverWait(self.browser, 10).until(
                EC.visibility_of_element_located((By.CSS_SELECTOR, f"a[href='/e2ee/t/{chat_id}/']"))
            )
            print(f"Element a[href='/e2ee/t/{chat_id}/'] is visible and ready to interact with.")
        except TimeoutException:
            try:
                # If not found, try the '/t/' pattern
                element = WebDriverWait(self.browser, 10).until(
                    EC.visibility_of_element_located((By.CSS_SELECTOR, f"a[href='/t/{chat_id}/']"))
                )
                print(f"Element a[href='/t/{chat_id}/'] is visible and ready to interact with.")
            except TimeoutException as e:
                print(f"Message container with selector a[href='/t/{chat_id}/'] was not found: {e}")
                sys.stdout.flush()
                return

        # If the element is found, click it
        element.click()
        sleep(5)
