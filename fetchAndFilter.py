import re
import sys
import time
import random
import fb_login
import asyncio
from telegram import Bot
from openai import OpenAI
from datetime import datetime, time, timedelta
import time as t_module
import codecs
import tenacity
import urllib3.exceptions
import json
import pytz
import firebase_admin
from firebase_admin import credentials
from firebase_admin import firestore
import traceback
import os
from http.cookies import SimpleCookie
import group_activity_parser
from FacebookBot import FacebookBot  # Import the FacebookBot class

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))


# Get CITY from command-line argument
if len(sys.argv) != 2:
    print("Usage: python your_script.py <CITY>")
    sys.exit(1)
CITY = sys.argv[1]
WAITING_TIME_IN_SECS = 600
ERROR_IN_MINS = 1
RETRY_THRESHOLD = 10
print(CITY)
sys.stdout.flush()

# Use a service account.
cred_path = os.environ.get("FIREBASE_CREDENTIALS_PATH")
cred = credentials.Certificate(cred_path)
app = firebase_admin.initialize_app(cred)
db = firestore.client()

# Initialize FacebookBot
facebookBot = FacebookBot()

def random_sleep(min_seconds=2, max_seconds=5):
    """Sleep for a random duration between min_seconds and max_seconds."""
    sleep_time = random.uniform(min_seconds, max_seconds)
    print(f"Sleeping for {sleep_time:.2f} seconds to mimic human behavior.")
    t_module.sleep(sleep_time)

def getContent(url, i):
    """
    Fetches the Facebook page content for a given URL.
    - Retries up to 5 times if content cannot be retrieved
    - Saves page to output.html on failure
    - Sends email notification on repeated failures
    """
    if i == 5:
        fb_login.sendMail('Exited after 5 retries', " in " + CITY)
        sys.exit()  # Terminate the script

    try:
        content = facebookBot.get_page(url + "?sorting_setting=CHRONOLOGICAL")
        random_sleep()  # Add random sleep after getting the page
        pattern = r'content_owner_id_new\\":([^,]+)'
        match = re.search(pattern, content)
        if match is None:
            print('Could not get the content from: ' + url)
            sys.stdout.flush()
            fb_login.sendMail('check: ' + url, " in " + CITY)
            with open('output.html', 'w', encoding='utf-8') as file:
                file.write(content)
            return getContent(url, i + 1)
        return content
    except Exception as e:
        print(f"Error occurred: {e}")
        sys.stdout.flush()
        return getContent(url, i + 1)  # Retry the request

def getAuthor(content):
    """
    Extracts the author ID from page content.
    - Cleans non-numeric characters
    - Sends email and saves page if author cannot be found
    """
    pattern = r'content_owner_id_new\\":([^,]+)'
    match = re.search(pattern, content)
    if match is None:
        print(content)
        print('Couldn\'t find an authorID')
        sys.stdout.flush()
        fb_login.sendMail('Error: ', 'Couldn\'t find an author' + " in " + CITY)
        with open('output.html', 'w', encoding='utf-8') as file:
            file.write(content)
    id = match.group(1)
    cleaned_id = re.sub(r'\D', '', id)
    return cleaned_id

def truncate_string(text, max_length=4000):
    """
    Truncates a string to max_length characters.
    - Adds ellipsis if truncated
    - Truncates at the last space to avoid cutting words
    """
    if len(text) > max_length:
        last_space_index = text.rfind(' ', 0, max_length)
        if last_space_index != -1:
            return text[:last_space_index] + '...'
        else:
            return text[:max_length] + '...'
    else:
        return text

def getPost(content):
    """
    Extracts post text from Facebook page content.
    - Handles multiple potential JSON patterns
    - Appends attachment title if present
    - Truncates result to avoid overly long strings
    """
    pattern = r'"above_message".*?"translation".*?"text"\s*:\s*"([^"]*)"\s*}'
    match = re.search(pattern, content)
    if match is None:
        pattern = r'"above_message"[^}]*?.*?"text"\s*:\s*"([^"]*)",\s*"__typename"\s*:\s*"TextWithEntities"'
        match = re.search(pattern, content)
    if match is None:
        pattern = r'"above_message"[^}]*?.*?"text"\s*:\s*"([^"]*)'
        match = re.search(pattern, content)
    if match is None:
        pattern = r'"__typename":\s*"TextWithEntities",\s*"text"\s*:\s*"([^"]*)'
        match = re.search(pattern, content)
    if match is None:
        print('Couldn\'t find a post')
        with open('output.html', 'w', encoding='utf-8') as file:
            file.write(content)
    post = match.group(1).strip('"')
    pattern = r'"above_message"[^}]*?.*?"attachment"\s*:\s*{\s*"title_with_entities"\s*:\s*{\s*"text"\s*:\s*"([^"]*)'
    match = re.search(pattern, content)
    if match is not None:
        post = post + ' ' + match.group(1).strip('"')
    return truncate_string(post.strip('"'))

def noExternalLinks(content):
    """
    Checks if the post contains external web links.
    - Returns False if any external link is found
    """
    pattern = r'"__typename":\s*"StoryAttachmentGenericLinkRenderer",\s*"attachment":\s*{\s*"web_link":\s*{\s*"__typename":\s*"ExternalWebLink",'
    match = re.search(pattern, content)
    if match is not None:
        print('attachment contains external url')
        sys.stdout.flush()
        return False
    return True

def notSpam(post, author, post_summary):
    """
    Determines if a post is not spam.
    - Delegates to postIsNotSpam which checks links, search intent, and property availability
    """
    return postIsNotSpam(post, author, post_summary) 

def notSearch(post, summary):
    """
    Uses ChatGPT to determine if the post is not actively seeking a property.
    - Returns True if author is offering property or otherwise, False if searching
    """
    completion = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {
                "role": "user",
                "content": "Summarize the following post. \"" + post + "\""
            },
            {
                "role": "assistant",
                "content": summary
            },
            {
                "role": "user",
                "content": "Based on the summary, does the author appear to be offering a property for rent, looking for a tenant or actively seeking a property to rent or buy? Respond with '1' if the summary implies the author is actively seeking property and '0' if it suggests otherwise."
            }
        ],
        temperature=0,
        max_tokens=1,
        top_p=0,
        frequency_penalty=0,
        presence_penalty=0
    )
    print('Search: ' + completion.choices[0].message.content)
    return completion.choices[0].message.content == '0'

def propertyAvailable(post, summary):
    """
    Uses ChatGPT to check if a property is available for rent in the post.
    - Returns True if property availability is detected
    """
    completion = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {
                "role": "user",
                "content": "Summarize the following post. \"" + post + "\""
            },
            {
                "role": "assistant",
                "content": summary
            },
            {
                "role": "user",
                "content": "Does the summary indicate that a residential property is available for rent? Reply with '1' if the summary mentions the availability of a residential property, and '0' if it does not."
            }
        ],
        temperature=0,
        max_tokens=1,
        top_p=0,
        frequency_penalty=0,
        presence_penalty=0
    )
    print('propertyAvailable: ' + completion.choices[0].message.content)
    return completion.choices[0].message.content == '1'

def noLinks(post):
    """
    Checks if a post contains any links.
    - Returns True if no links are found
    """
    link = True
    if 'www' in post or 'https' in post or 'http' in post:
        link = False
    if link:
        print('Link: 0')
    else:
        print('Link: 1')
    return link

def searchingForProperty(post, summary):
    """
    Uses ChatGPT to check if author is actively searching for a property.
    - Returns True if searching for property, False otherwise
    """
    completion = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {
                "role": "user",
                "content": "Summarize the following post. " + post
            },
            {
                "role": "assistant",
                "content": summary
            },
            {
                "role": "user",
                "content": "Based on the summary, is the author actively seeking a property for rent? Respond with '1' if the summary implies the author is actively seeking property for rent and '0' if it suggests otherwise."
            }
        ],
        temperature=0,
        max_tokens=1,
        top_p=0,
        frequency_penalty=0,
        presence_penalty=0
    )
    print('Search: ' + completion.choices[0].message.content)
    return completion.choices[0].message.content == '1'

def postIsNotSpam(post, author, summary):
    """
    Determines if a post is valid (not spam).
    - Checks links, search intent, and property availability
    - Saves seekers to Firestore if searching for property
    - Returns True if post is valid
    """
    print('Summary: ' + summary)
    isNotSearch = notSearch(post, summary)
    hasNoLinks = noLinks(post)
    if not isNotSearch and hasNoLinks and searchingForProperty(post, summary):
        post_full = {"datetime": datetime.now(pytz.timezone('CET')), "author": author, "summary": summary, "text": post}
        update_time, city_ref = db.collection("seekers").add(post_full)
        print(f"Added seeker with id {city_ref.id}")
    validPost = propertyAvailable(post, summary) and hasNoLinks and isNotSearch
    if validPost:
        print('not Spam: ')
        print(post)
        print(datetime.now(pytz.timezone('CET')))
        sys.stdout.flush()
        return True
    else:
        print('Spam: ')
        print(post)
        print(datetime.now(pytz.timezone('CET')))
        sys.stdout.flush()
        return False

def decode_escape_sequences(input_string):
    """
    Decodes JSON escape sequences from a string.
    - Returns a clean Python object
    """
    if not input_string:
        return input_string
    input_string = input_string.replace('\\/', '/')
    input_string = input_string.replace('\\ ', '')
    input_string = input_string.replace('\\"', '')
    input_string = input_string.replace('"', '')
    if input_string.endswith('\\'):
        input_string += '""'
    if not input_string.startswith('"'):
        input_string = '"' + input_string
    if not input_string.endswith('"'):
        input_string += '"'
    return json.loads(input_string)

def get_groups():
    """
    Returns all Facebook group URLs for the logged-in user.
    """
    content = facebookBot.get_page("https://facebook.com/groups")
    (group_urls, _) = group_activity_parser.extract_group_activity(content)
    return group_urls

def get_group_activity():
    """
    Returns activity timestamps for all Facebook groups.
    """
    content = facebookBot.get_page("https://www.facebook.com/groups")
    (_, group_activity) = group_activity_parser.extract_group_activity(content)
    return group_activity

def summarize(post):
    """
    Summarizes a post using ChatGPT.
    - Returns a short summary string
    """
    completion = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {
                "role": "user",
                "content": "Summarize the following post. \"" + post + "\""
            }
        ],
        temperature=0,
        max_tokens=40,
        top_p=0,
        frequency_penalty=0,
        presence_penalty=0
    )
    summary = completion.choices[0].message.content
    return summary

def check_for_updates():
    """
    Continuously monitors Facebook groups for new posts.
    - Tracks author IDs and group activity
    - Detects new posts and time changes
    - Extracts post content, images, and summary
    - Filters posts (spam, external links)
    - Stores valid posts and spam posts in Firestore
    """

    authors = {}  # Track the latest author for each group
    group_activity = get_group_activity()  # Fetch initial group activity timestamps
    groups = get_groups()  # Get list of groups to monitor
    print("nr of groups: " + str(len(groups)))
    print("groups: " + str(groups))
    print("initial estimate: " + str(group_activity))

    # Get the latest post author for each group
    for group in groups:
        content = getContent(group, 0)
        author = getAuthor(content)
        authors[group] = author

    print("authors" + str(list(authors.values())))
    cycles = 0

    # Validate group activity and ensure datetime objects
    group_activity = get_valid_group_activity(group_activity, groups, RETRY_THRESHOLD)
    group_activity = ensure_datetime_objects(group_activity)
    
    while True:
        t_module.sleep(WAITING_TIME_IN_SECS)  # Wait before next check

        # Fetch updated group activity
        new_group_activity = get_group_activity()
        new_group_activity = get_valid_group_activity(new_group_activity, groups, RETRY_THRESHOLD)
        new_group_activity = ensure_datetime_objects(new_group_activity)

        print("new estimate time: " + str(datetime.now(pytz.timezone('CET'))))
        print("new estimate: " + str(new_group_activity))
        sys.stdout.flush()

        for group in new_group_activity:
            time_now = datetime.now()

            # Skip if group not found in previous activity
            if group not in group_activity:
                print(f"Warning: Group {group} not found in group_activity.")
                continue

            # Detect significant time changes or new posts
            if (time_now - new_group_activity[group] < timedelta(hours=1) and
                not (-ERROR_IN_MINS <= (group_activity[group] - new_group_activity[group]).total_seconds() / 60 <= ERROR_IN_MINS)):
                
                print("time changed for group " + str(group))
                print("old time estimate " + str(group_activity[group]))
                print("new time estimate" + str(new_group_activity[group]))
                print("how long ago it happened " + str(time_now - new_group_activity[group]))
                print("difference between last two estimates" + str((group_activity[group] - new_group_activity[group]).total_seconds() / 60))
                
                content = getContent(group, 0)  # Fetch latest content
                random_sleep()  # Mimic human browsing
                author = getAuthor(content)  # Extract author ID
                post = getPost(content)  # Extract post text
                
                # Only proceed if the author changed
                if author != authors[group]:
                    print('---')
                    print("group:" + group)
                    print("previous author:" + authors[group])
                    print("current author:" + author)
                    print('All authors before ' + str(authors))
                    authors[group] = author
                    print('All authors after' + str(authors))
                    sys.stdout.flush()
                    
                    # Ensure no duplicate authors interfere with processing
                    pseudoauthors = authors.copy()
                    pseudoauthors[group] = "test"
                    
                    if len(set(authors.values())) == len(set(pseudoauthors.values())):
                        # Extract image URLs from post
                        pattern = r'viewer_image":\s*{[^}]*?"uri":\s*"([^"]*)'
                        match = re.findall(pattern, content)
                        images = []
                        for url in match:
                            url = decode_escape_sequences(url)
                            images.append(url)
                            print(url)
                        
                        # Decode post text safely
                        try:
                            parsed_post = decode_escape_sequences(post)
                        except Exception as e: 
                            with open('output.html', 'w', encoding='utf-8') as file:
                                file.write(content)
                            raise

                        # Generate post summary
                        post_summary = summarize(post)
                        
                        # Determine if post is valid or spam
                        if notSpam(post, author, post_summary) and noExternalLinks(content) and getAuthor(getContent(group, 0)) == author:
                            print(author + group)
                            sys.stdout.flush()
                            post_full = {
                                "datetime": datetime.now(pytz.timezone('CET')),
                                "author": author,
                                "text": parsed_post,
                                "summary": post_summary,
                                "img": images,
                                "report_count": 0,
                                "group": group
                            }
                            update_time, city_ref = db.collection("cities").document(CITY).collection("posts").add(post_full)
                            print(f"Added unapproved post with id {city_ref.id}")
                        else:
                            post_full = {
                                "datetime": datetime.now(pytz.timezone('CET')),
                                "author": author,
                                "text": parsed_post,
                                "img": images
                            }
                            update_time, city_ref = db.collection("cities").document(CITY).collection("spam").add(post_full)
                            print(f"Added spam post with id {city_ref.id}")
                    print('---')
        
        group_activity = new_group_activity  # Update activity state
        cycles += 1
        
        # Periodically log cycles for monitoring
        if cycles % 6 == 0:
            print('++++++++++')
            print(datetime.now(pytz.timezone('CET')))
            print('6 cycles')
            print('++++++++++')
            sys.stdout.flush()

def ensure_datetime_objects(activity_dict):
    """
    Ensures all values in activity_dict are datetime objects.
    - Re-fetches activity if any value is 'Unknown'
    """
    while any(value == 'Unknown' for value in activity_dict.values()):
        print("Found 'Unknown' values, re-fetching activity...")
        activity_dict = get_group_activity()
        print("Updated activity: " + str(activity_dict))
        sys.stdout.flush()
    return activity_dict

def get_valid_group_activity(group_activity, groups, RETRY_THRESHOLD):
    """
    Ensures group_activity contains all group keys.
    - Re-fetches up to RETRY_THRESHOLD times if missing groups
    """
    retries = 0
    while not set(group_activity.keys()) == set(groups):
        print("Set of group activity keys does not match the set of groups")
        print("Refetching group activity")
        group_activity = get_group_activity()
        retries += 1
        if retries > RETRY_THRESHOLD:
            raise Exception("Refetching group activity exceeded the retry threshold")
    return group_activity

if __name__ == "__main__":
    fb_login.sendMail("Fetch and filter started", " in " + CITY)
    try:
        check_for_updates()
    except Exception as e:
        exception_type = type(e).__name__
        error_message = str(e)
        stack_trace = traceback.format_exc()
    
        print("Exception Type:", exception_type)
        print("Error Message:", error_message)
        print("Stack Trace:", stack_trace)
        sys.stdout.flush()
        fb_login.sendMail("Program stopped", " in " + CITY)
    finally:
        facebookBot.browser.quit()  # Ensure the browser is closed
