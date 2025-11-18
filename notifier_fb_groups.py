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
from FacebookBot import FacebookBot  # Import the FacebookBot class
from openai import OpenAI
from datetime import datetime
import pytz

# Initialize Firebase Admin SDK
cred_path = os.environ.get("FIREBASE_CREDENTIALS_PATH")
cred = credentials.Certificate(cred_path)
firebase_admin.initialize_app(cred)
db = firestore.client()


client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

# Initialize FacebookBot
facebookBot = FacebookBot()
facebookBot.switch_user_RoomCatchers()


city_urls = {
    "Amsterdam": "https://www.facebook.com/groups/583526741216913",
    "Utrecht": "https://www.facebook.com/groups/1880303269446612",
    "Eindhoven": "https://www.facebook.com/groups/972512441446555"
}

# Flags to track initial data load
initial_load_posts_completed = False

def generate_facebook_hashtags(city_name, text):
    """Generates relevant Facebook hashtags using ChatGPT."""
    prompt = f"""
    Generate Facebook hashtags for a housing post in {city_name}. The description is:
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
            # Generate hashtags
            hashtags = generate_facebook_hashtags(city_name, latest_text)
            
            # Make FB post with hashtags
            formatted_text = f"{latest_text}\n\nContact landlord: facebook.com/{latest_author}\n\n{hashtags}"
            facebookBot.make_a_post(city_urls[city_name], latest_images, formatted_text)

            print("At ", datetime.now(pytz.timezone('CET')))
            print("Posted in ", city_name)
            sys.stdout.flush()
            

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
