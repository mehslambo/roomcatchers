import os
import asyncio
import firebase_admin
from firebase_admin import credentials
from firebase_admin import firestore
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from tenacity import retry, wait_exponential, stop_after_delay
from google.cloud.firestore_v1.base_query import FieldFilter
import sys
from telegram.error import TelegramError, Forbidden
import threading
import os
import fb_login
from google.cloud.firestore_v1.field_path import FieldPath
import requests
import time
from datetime import datetime, timedelta
import pytz
from openai import OpenAI

# Initialize Firebase Admin SDK
cred_path = os.environ.get("FIREBASE_CREDENTIALS_PATH")
cred = credentials.Certificate(cred_path)
db = firestore.client()

# Initialize Telegram Bot
bot = Bot(token=os.environ.get("TELEGRAM_BOT_TOKEN"))

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

# Constants
FEEDBACK_REQUEST_DAYS = 1  # Set the number of days after which feedback is requested

city_urls = {
    "Amsterdam": "https://www.facebook.com/groups/583526741216913",
    "Utrecht": "https://www.facebook.com/groups/1880303269446612",
    "Eindhoven": "https://www.facebook.com/groups/972512441446555"
}

# Flags to track initial data load
initial_load_posts_completed = False
initial_load_authors_completed = False

# Create a callback on_snapshot function to capture changes in posts
def on_snapshot_posts(col_snapshot, changes, read_time):
    global initial_load_posts_completed
    
    # Skip handling data changes during the initial load
    if not initial_load_posts_completed:
        initial_load_posts_completed = True
        print('initial_load_posts_completed')
        sys.stdout.flush()
        return
        
    # Get changes
    for doc in col_snapshot:
        latest_images = doc.get('img')
        latest_text = doc.get('text')
        # Latest (post) id
        latest_id = str(doc.id)
        latest_author = doc.get('author')
        print('latest author: ' + latest_author)
        print('facebook.com/' + latest_id)
        sys.stdout.flush()

        doc_path = doc.reference.path

        # Split the path by "/"
        path_parts = doc_path.split("/")

        # Extract the city name (it's the second part of the path)
        city_name = path_parts[1]

        # Handle changes
        scammers_query = db.collection("scammers")
        scammers_col = scammers_query.get()
        scammers = [str(scammer.id) for scammer in scammers_col]
        
        if latest_author in scammers: 
            print('The author was a scammer')
            sys.stdout.flush()
        else:
            asyncio.run_coroutine_threadsafe(notify_users(city = city_name, post_id=latest_id, text=latest_text, images=latest_images, author=latest_author), loop).result()


             # If there are images, post to Instagram
            if latest_images and len(latest_images) > 0:

                # Instagram caption
                instagram_caption = f"{latest_text}\n\n" \
                                    f"Looking for a room in {city_name}?\n\n" \
                                    f"Visit RoomCatchers.com to find more listings, contact the landlord and get instant room alerts!\n\n"
                                    
                post_to_instagram(latest_images, instagram_caption, city_name)

# Function to post on Instagram

INSTAGRAM_ACCESS_TOKEN = os.environ.get("INSTAGRAM_ACCESS_TOKEN")
INSTAGRAM_USER_ID = os.environ.get("INSTAGRAM_USER_ID")
INSTAGRAM_MEDIA_UPLOAD_URL = f"https://graph.instagram.com/v22.0/{INSTAGRAM_USER_ID}/media"
INSTAGRAM_MEDIA_PUBLISH_URL = f"https://graph.instagram.com/v22.0/{INSTAGRAM_USER_ID}/media_publish"

FREEIMAGE_API_KEY = os.environ.get("FREEIMAGE_API_KEY")  # API Key from FreeImage.host

def download_and_upload_images(image_urls):
    """Downloads images and rehosts them using FreeImage.host."""
    uploaded_urls = []

    for image_url in image_urls:
        if not isinstance(image_url, str) or not image_url.startswith("http"):
            print(f"❌ Skipping invalid URL: {image_url}")
            continue

        try:
            print(f"📥 Downloading image from: {image_url}")
            response = requests.get(image_url, timeout=10)
            response.raise_for_status()

            # Save locally
            timestamp = int(time.time())
            local_filename = f"temp_image_{timestamp}.jpg"
            with open(local_filename, "wb") as file:
                file.write(response.content)

            print(f"✅ Image downloaded: {local_filename}")

            # Upload to FreeImage.host
            with open(local_filename, "rb") as file:
                upload_response = requests.post(
                    "https://freeimage.host/api/1/upload",
                    data={"key": FREEIMAGE_API_KEY, "action": "upload", "format": "json"},
                    files={"source": file}
                )

            upload_data = upload_response.json()
            if "image" in upload_data and "url" in upload_data["image"]:
                hosted_url = upload_data["image"]["url"]
                print(f"✅ Image rehosted: {hosted_url}")
                uploaded_urls.append(hosted_url)
            else:
                print("❌ Failed to rehost:", upload_data)

            # Remove temp file
            os.remove(local_filename)

        except Exception as e:
            print(f"❌ Error processing {image_url}: {e}")

    return uploaded_urls

def generate_instagram_tags(city_name, text):
    """Generates relevant Instagram hashtags using ChatGPT."""
    prompt = f"""
    Generate Instagram hashtags for a housing post in {city_name}. The description is:
    "{text}"
    Include keywords like apartment, studio, housing, student housing, rent, and the city name.
    Output only hashtags, separated by spaces.
    """

    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
    )
    
    hashtags = response.choices[0].message.content.strip()
    return hashtags

def post_to_instagram(image_urls, caption, city_name):
    """Uploads images to Instagram with ChatGPT-generated hashtags."""
    
    # Step 1: Generate hashtags
    hashtags = generate_instagram_tags(city_name, caption)
    caption_with_tags = f"{caption}\n\n{hashtags}"
    
    # Step 2: Download and rehost images
    rehosted_urls = download_and_upload_images(image_urls)
    if not rehosted_urls:
        print("❌ No valid images to upload.")
        return None
    
    print("📸 Uploading images to Instagram...")
    
    # Step 3: Upload each image to Instagram to get container IDs
    container_ids = []
    for img_url in rehosted_urls:
        payload = {
            "image_url": img_url,
            "caption": caption_with_tags,
            "access_token": INSTAGRAM_ACCESS_TOKEN
        }
        response = requests.post(INSTAGRAM_MEDIA_UPLOAD_URL, data=payload)
        response_data = response.json()
        
        if "id" in response_data:
            container_ids.append(response_data["id"])
            print(f"✅ Uploaded to IG container: {response_data['id']}")
        else:
            print(f"❌ Error uploading image to Instagram: {response_data}")
    
    if not container_ids:
        print("❌ No images successfully uploaded to Instagram.")
        return None
    
    # Step 4: If multiple images, create a carousel container
    if len(container_ids) > 1:
        payload = {
            "media_type": "CAROUSEL",
            "children": ",".join(container_ids),
            "caption": caption_with_tags,
            "access_token": INSTAGRAM_ACCESS_TOKEN
        }
        response = requests.post(INSTAGRAM_MEDIA_UPLOAD_URL, data=payload)
        response_data = response.json()
        
        if "id" in response_data:
            creation_id = response_data["id"]
            print(f"✅ Created Instagram carousel container: {creation_id}")
        else:
            print(f"❌ Error creating carousel: {response_data}")
            return None
    else:
        creation_id = container_ids[0]
    
    # Step 5: Publish the post
    publish_payload = {
        "creation_id": creation_id,
        "access_token": INSTAGRAM_ACCESS_TOKEN
    }
    publish_response = requests.post(INSTAGRAM_MEDIA_PUBLISH_URL, data=publish_payload)
    publish_data = publish_response.json()
    
    if "id" in publish_data:
        print(f"🎉 Successfully posted to Instagram! Post ID: {publish_data['id']}")
        return publish_data["id"]
    else:
        print(f"❌ Error publishing Instagram post: {publish_data}")
        return None
            


async def notify_users(city, post_id, text, images, author):
   print(f"City inferred from post: {city}")
    # Get users in the inferred city
   users_query = db.collection("users").where(filter=FieldFilter("city", "==", city)).where(filter=FieldFilter("receiving_notifications", "==", True))
   users = users_query.get()
   
   for user in users:
        chat_id = user.get('chat_id')
        print(f"Attempting to send messages to chat ID: {chat_id}")
        for url in images:
           print(f"Sending image to user {chat_id}: {url}")
           try:
               await bot.send_photo(chat_id=chat_id, photo=url)
           except Forbidden as e:
               print(f"Forbidden error: {e}. User {chat_id} has blocked the bot.")
           except TelegramError as e:
               print(f"Error occurred: {e}, processing user {chat_id} and post {post_id} in {city}")
               fb_login.sendMail(f"Error occurred: {e}", f"processing user {chat_id} and post {post_id} in {city}")
       
       # Send post
        print(f"Sending post to user {chat_id}")
        keyboard = [
           [InlineKeyboardButton("Contact landlord", callback_data=f"contact_owner_btn:{chat_id}:{author}")],
           [InlineKeyboardButton("Report scam", callback_data=f"report_btn:{post_id}:{city}")]
       ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        try:
           await bot.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup)
        except Forbidden as e:
           print(f"Forbidden error: {e}. User {chat_id} has blocked the bot.")
        except TelegramError as e:
           print(f"Error occurred: {e}, processing user {chat_id} and post {post_id} in {city}")
           fb_login.sendMail(f"Error occurred: {e}", f"processing user {chat_id} and post {post_id} in {city}")

async def main():
    # Watch all posts across all cities
    col_query = db.collection_group("posts").order_by("datetime", direction=firestore.Query.DESCENDING).limit(1)
    query_watch = col_query.on_snapshot(on_snapshot_posts)
    
    # Keep the main thread alive
    while True:
        await asyncio.sleep(1)

if __name__ == "__main__":
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:  # No running loop
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    loop.run_until_complete(main())
