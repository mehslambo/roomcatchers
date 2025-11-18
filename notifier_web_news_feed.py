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
import json
from openai import OpenAI
from datetime import datetime
from datetime import timedelta

# If you're using Firebase Admin, import & initialize as in notifier.py:
# import firebase_admin
# from firebase_admin import credentials
# firebase_admin.initialize_app(...)

# Initialize Firebase Admin SDK
cred_path = os.environ.get("FIREBASE_CREDENTIALS_PATH")
cred = credentials.Certificate(cred_path)
db = firestore.client()

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

TILDA_URL = "https://feeds.tilda.cc/submit/"
TILDA_FEEDUID = os.environ.get("TILDA_FEEDUID")
TILDA_PROJECTID = os.environ.get("TILDA_PROJECTID")
TILDA_COOKIE = os.environ.get("TILDA_COOKIE")

CITY_PARTS_MAP = {
    "Amsterdam": "938732276351",
    "Eindhoven": "414815596241"
}

# Flags to track initial data load
initial_load_posts_completed = False

def get_parts_for_city(city: str) -> str:
    """Return the Tilda 'parts' parameter based on the city name."""
    return CITY_PARTS_MAP.get(city, "")
    
def create_tilda_headers():
    """
    Returns headers for Tilda feed requests, including necessary cookies and request metadata.
    """
    return {
        "Host": "feeds.tilda.cc",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:135.0) Gecko/20100101 Firefox/135.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Referer": f"https://feeds.tilda.cc/?projectid={TILDA_PROJECTID}",
        "Connection": "keep-alive",
        "Cookie": TILDA_COOKIE,
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-User": "?1",
        "Priority": "u=0, i",
        "Pragma": "no-cache",
        "Cache-Control": "no-cache"
    }


def feed_post_add(title: str) -> str:
    """
    Step 1: Call Tilda feedpostadd to get 'postuid'.
    Return the 'postuid' if successful, else None.
    """
    payload = {
        "feeduid": TILDA_FEEDUID,
        "partuid": "",         # empty by default
        "title": title,
        "action": "feedpostadd",
    }
    try:
        resp = requests.post(
            TILDA_URL, 
            headers=create_tilda_headers(),
            data=payload
        )
        print("📩 Raw Response Status Code:", resp.status_code)  # Debugging status
        print("📩 Raw Response Text:", resp.text)  # Debugging response body

        # Try to parse JSON only if response is not empty
        if resp.text.strip():  
            resp_json = resp.json()
            print("✅ feedpostadd response:", resp_json)
            return resp_json.get("data", {}).get("uid")
        else:
            print("❌ Empty response from Tilda API.")
            return None




        resp_json = resp.json()
        print("feedpostadd response:", resp_json)



        # Typically the response might include something like {"status":"ok","postuid":"ij3l58a5d1"}

        print("uid: ", resp_json.get("data", {}).get("uid"))
        return resp_json.get("data", {}).get("uid")
    except Exception as e:
        print(f"❌ feed_post_add error: {e}")
    return None

    

def feed_post_edit_single(
    postuid: str,
    city: str,
    title: str,
    descr: str,
    text: str,
    rehosted_urls: str,
    date: str,
    seo_title: str = "",
    seo_descr: str = "",
    seo_keywords: str = "",
    alt_text: str = ""  # New parameter for alt text
):
    """
    Edit a Tilda feed post with a single image.
    Includes city-based 'parts', rehosting image_url via FreeImage, and alt text.
    """
    final_image = rehosted_urls[0]

    # 2) Choose the parts param based on the city
    parts_param = get_parts_for_city(city)

    payload = {
        "postuid": postuid,
        "projectid": TILDA_PROJECTID,
        "title": title,
        "descr": descr,
        "mediatype": "image",
        "mediadata": final_image,   # Tilda wants the single image in mediadata
        "image": final_image,       # Tilda's "main image" field
        "imagealt": alt_text,
        "date": date,
        "parts": parts_param,
        "visibility": "y",
        "action": "feedpostedit",
        # SEO fields
        "seo_title": seo_title,
        "seo_descr": seo_descr,
        "seo_keywords": seo_keywords,
        # Optional text block → Just an example
        "text": text
    }

    try:
        resp = requests.post(
            TILDA_URL,
            headers=create_tilda_headers(),
            data=payload
        )
        print("feedpostedit single image response:", resp.json())
        sys.stdout.flush()
    except Exception as e:
        print(f"❌ feed_post_edit_single error: {e}")


def feed_post_edit_multiple(
    postuid: str,
    city: str,
    title: str,
    descr: str,
    text: str,
    rehosted_urls: list,
    date: str,
    seo_title: str = "",
    seo_descr: str = "",
    seo_keywords: str = "",
    gallery: list = None  # New parameter for gallery with alt text
):
    """
    Edit a Tilda feed post with multiple images (gallery).
    Includes city-based 'parts' and rehosting all images via FreeImage.
    """

    # 2) Use the provided gallery data or build it
    if gallery is None:
        gallery = [{"img": url, "alt": ""} for url in rehosted_urls]  # Default if no alt text

    mediadata_str = json.dumps(gallery)   # Tilda often wants raw JSON in 'mediadata'

    # Use the first image as the "main" image for Tilda
    main_image = rehosted_urls[0]

    # 3) Choose the parts param based on city
    parts_param = get_parts_for_city(city)

    payload = {
        "postuid": postuid,
        "projectid": TILDA_PROJECTID,
        "title": title,
        "descr": descr,
        "mediatype": "gallery",
        "mediadata": mediadata_str,
        "image": main_image,
        "date": date,
        "parts": parts_param,
        "visibility": "y",
        "action": "feedpostedit",
        # SEO fields
        "seo_title": seo_title,
        "seo_descr": seo_descr,
        "seo_keywords": seo_keywords,
        # Optional text block
        "text": text
    }

    try:
        resp = requests.post(
            TILDA_URL,
            headers=create_tilda_headers(),
            data=payload
        )
        print("feedpostedit multiple images response:", resp.json())
        sys.stdout.flush()
    except Exception as e:
        print(f"❌ feed_post_edit_multiple error: {e}")
        sys.stdout.flush()

def extract_seo_fields(post_text, image_urls):
    """
    Uses ChatGPT to extract title, SEO title, description, keywords, and alt text for images.
    """
    # Construct a prompt that includes the post text and rehosted image URLs
    prompt = f"""
    Extract the following fields from this real estate post:
    - Title
    - SEO Title
    - SEO Description
    - SEO Keywords
    - Alt text for each image (based on the post context)

    Post:
    "{post_text}"

    Image URLs:
    {image_urls}

    Format the response as JSON:
    {{
        "title": "...",
        "seo_descr": "...",
        "seo_keywords": "...",
        "alt_text": [
            {{"img": "image_url1", "alt": "alt_text1"}},
            {{"img": "image_url2", "alt": "alt_text2"}},
            ...
        ]
    }}
    """

    completion = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        #max_tokens=300,  # Increase tokens to accommodate alt text
        top_p=1,
        frequency_penalty=0,
        presence_penalty=0
    )

    # Parse JSON response
    response_text = completion.choices[0].message.content.strip()
    
    try:
        seo_data = json.loads(response_text)
    except json.JSONDecodeError:
        print("❌ Error parsing AI response:", response_text)
        return {}
        sys.stdout.flush()

    return seo_data

def on_snapshot_posts(col_snapshot, changes, read_time):
    global initial_load_posts_completed

    print("works")
    
    # Skip handling data changes during the initial load
    if not initial_load_posts_completed:
        initial_load_posts_completed = True
        print('initial_load_posts_completed')
        sys.stdout.flush()
        return

    for doc in col_snapshot:
        """
        Process a Firestore document and extract SEO fields.
        """
        doc_path = doc.reference.path

        # Split the path by "/"
        path_parts = doc_path.split("/")

        # Extract the city name (it's the second part of the path)
        city_name = path_parts[1]

        city = city_name
        descr = doc.get("summary")
        text = doc.get("text") + '<br /><br /><br /><strong>To contact the landlord, start a conversation with </strong><strong style="color: rgb(81, 153, 255);"><a href="https://t.me/roomcatchersbot" style="color: rgb(81, 153, 255);">@RoomCatchers</a></strong><strong> on Telegram.</strong>'
        images = doc.get('img')       # list of original image URLs
        print("datetime: ", doc.get("datetime"))
        date_str = (doc.get("datetime") + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M")
        print(date_str)

        # 1. Rehost images before proceeding
        rehosted_urls = []
        if images: 
            rehosted_urls = download_and_upload_images(images)
            if not rehosted_urls:
                print("❌ No valid images after rehosting. Skipping.")
                sys.stdout.flush()
                continue

        # 2. Use ChatGPT to generate SEO metadata and alt text for the rehosted URLs
        seo_fields = extract_seo_fields(text, rehosted_urls)  # Pass rehosted URLs
        title = seo_fields.get("title", "No Title")
        seo_title = title  # Default SEO title = title
        seo_descr = seo_fields.get("seo_descr", descr)  # Default SEO description = summary
        seo_keywords = seo_fields.get("seo_keywords", "")
        alt_text_data = seo_fields.get("alt_text", [])  # List of {"img": "url", "alt": "text"}

        # 3. Create the Tilda Post & get postuid
        postuid = feed_post_add(title)  # feed_post_add is from earlier snippet
        sys.stdout.flush()
        if not postuid:
            print("❌ Failed to create post on Tilda.")
            sys.stdout.flush()
            continue

        # 4. Single or multi images
        if len(rehosted_urls) == 0:
            feed_post_edit_single(
                postuid=postuid,
                city=city,
                title=title,
                descr=descr,
                text=text,
                rehosted_urls=["https://upload.wikimedia.org/wikipedia/commons/1/14/No_Image_Available.jpg"],
                date=date_str,
                seo_title=seo_title,
                seo_descr=seo_descr,
                seo_keywords=seo_keywords,
                alt_text="No image available"  # Default alt text
            )
        elif len(rehosted_urls) == 1:
            # Use the alt text for the single rehosted URL
            alt_text = alt_text_data[0]["alt"] if alt_text_data else ""
            feed_post_edit_single(
                postuid=postuid,
                city=city,
                title=title,
                descr=descr,
                text=text,
                rehosted_urls=[rehosted_urls[0]],
                date=date_str,
                seo_title=seo_title,
                seo_descr=seo_descr,
                seo_keywords=seo_keywords,
                alt_text=alt_text  # Pass the alt text
            )
        else:
            # Build the gallery with rehosted URLs and their alt text
            gallery = [{"img": url, "alt": item["alt"]} for url, item in zip(rehosted_urls, alt_text_data)]
            feed_post_edit_multiple(
                postuid=postuid,
                city=city,
                title=title,
                descr=descr,
                text=text,
                rehosted_urls=rehosted_urls,  # Use rehosted URLs
                date=date_str,
                seo_title=seo_title,
                seo_descr=seo_descr,
                seo_keywords=seo_keywords,
                gallery=gallery  # Pass the gallery with alt text
            )

def download_and_upload_images(image_urls):
    """Downloads images and uploads them to Tilda's CDN."""
    uploaded_urls = []
    HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:137.0) Gecko/20100101 Firefox/137.0",
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.5",
    "Cache-Control": "no-cache",
    "X-Requested-With": "XMLHttpRequest",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "cross-site",
    "Pragma": "no-cache",
    "Referer": "https://feeds.tilda.cc/",
}
    
    # Tilda API config
    UPLOAD_URL = "https://upload.tildacdn.com/api/upload/"
    PUBLIC_KEY = os.environ.get("TILDA_PUBLIC_KEY")
    UPLOAD_KEY = os.environ.get("TILDA_UPLOAD_KEY")

    for image_url in image_urls:
        if not isinstance(image_url, str) or not image_url.startswith("http"):
            print(f"❌ Skipping invalid URL: {image_url}")
            continue

        local_filename = None
        try:
            # Download image
            print(f"📥 Downloading: {image_url}")
            response = requests.get(image_url, timeout=10)
            response.raise_for_status()
            
            # Save to temp file
            local_filename = f"temp_{int(time.time())}.jpg"
            with open(local_filename, "wb") as f:
                f.write(response.content)
            
            # Upload to Tilda
            with open(local_filename, "rb") as f:
                upload_response = requests.post(
                    UPLOAD_URL,
                    headers=HEADERS,
                    files={
                        "publickey": (None, PUBLIC_KEY),
                        "uploadkey": (None, UPLOAD_KEY),
                        "file": (local_filename, f, "image/jpeg")
                    }
                )
            
            if upload_response.status_code == 200:
                json_response = upload_response.json()
                cdn_url = json_response['result'][0]['cdnUrl']
                uploaded_urls.append(cdn_url)
                print(f"✅ Uploaded: {cdn_url}")
            else:
                print(f"❌ Upload failed ({upload_response.status_code}): {upload_response.text}")

        except Exception as e:
            print(f"❌ Error processing {image_url}: {e}")
        finally:
            # Clean up temp file if it exists
            if local_filename and os.path.exists(local_filename):
                os.remove(local_filename)
            sys.stdout.flush()

    return uploaded_urls

async def main():
    """
    Attach the Firestore on_snapshot listener for "posts" collection,
    or similar. 
    """
    # Watch all posts across all cities
    col_query = db.collection_group("posts").order_by("datetime", direction=firestore.Query.DESCENDING).limit(1)
    query_watch = col_query.on_snapshot(on_snapshot_posts)

    # Keep the script alive
    while True:
        await asyncio.sleep(1)

if __name__ == "__main__":
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    loop.run_until_complete(main())
