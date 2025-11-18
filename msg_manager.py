import sys
import os
import firebase_admin
from firebase_admin import credentials
from firebase_admin import firestore
import asyncio
import sys
import traceback
from openai import OpenAI
from google.cloud.firestore_v1.base_query import FieldFilter
from datetime import datetime, timedelta
import pytz
import fb_login
import time as t_module
import random
import threading
from MessengerBot import MessengerBot

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

MONITORING_LIMIT_IN_DAYS = 3
MESSAGE_FOR_APPROVERS = "Hi! Would it be okay if I shared your housing offer on roomcatchers.com? It’s designed to make things easier for both you and potential tenants. By listing it there, you'll reach more people looking for housing, and seekers won’t need to keep refreshing Facebook. I’ll take care of posting it for free – just let me know if that’s okay!"
MESSAGE_FOR_SEEKERS = "Hi"
there_are_new_authors_without_approvals = True
initial_posts_completed = False
initial_seekers_completed = False


# Lock for synchronization
lock = threading.Lock()

# Initialize Firebase app with service account
cred_path = os.environ.get("FIREBASE_CREDENTIALS_PATH")
cred = credentials.Certificate(cred_path)
app = firebase_admin.initialize_app(cred)
db = firestore.client()

messengerBot = MessengerBot()

# Callback for new seeker posts
def on_snapshot_seekers(col_snapshot, changes, read_time):
    global initial_seekers_completed
    
    # Skip handling data changes during the initial load
    if not initial_seekers_completed:
        initial_seekers_completed = True
        print('initial_seekers_completed')
        sys.stdout.flush()
        return
        
    with lock:
        # Get changes
        doc = col_snapshot[0]
        latest_author = doc.get('author')
        summary = doc.get('summary')
        post = doc.get('text')
        print('latest author: ' + latest_author)
        print('Post summary: ' + summary)
        print('Post text: ' + post)
        sys.stdout.flush()

        # Check if the author is not repeating
        query = db.collection("seekers").where(filter=FieldFilter("author", "==", latest_author))
        result_size = len(query.get())
        print("Result size: " + str(result_size))
        sys.stdout.flush()
    
        # Verify that they are indeed seeking a property for rent.
        if result_size == 1:
            # Handle changes
            print('Sending message to seeker: ' + latest_author + " at " + str(datetime.now(pytz.timezone('CET'))))
            sys.stdout.flush()
            messengerBot.send_message_return_chat_id(latest_author, MESSAGE_FOR_SEEKERS)

# Callback for new posts
def on_snapshot_posts(col_snapshot, changes, read_time):
    global initial_posts_completed
    global there_are_new_authors_without_approvals

    # Skip handling data changes during the initial load
    if not initial_posts_completed:
        initial_posts_completed = True
        print('initial_posts_completed')
        sys.stdout.flush()
        return

    with lock:
        print('New post detected')
        sys.stdout.flush()

        # Get changes
        doc = col_snapshot[0]
        latest_author = doc.get('author')
        print('Latest post author: ' + latest_author)
        sys.stdout.flush()

        # Get authors that have rejected sharing
        rejecting_authors_query = db.collection("rejecting_authors")
        rejecting_authors_col = rejecting_authors_query.get()
        rejecting_authors = []
        for rejecting_author in rejecting_authors_col:
            rejecting_authors.append(str(rejecting_author.id))

        # Get authors that have approved sharing
        approving_authors_query = db.collection("approving_authors")
        approving_authors_col = approving_authors_query.get()
        approving_authors = []
        for approving_author in approving_authors_col:
            approving_authors.append(str(approving_author.id))

        # Get authors that have not responded
        authors_without_approvals_query = db.collection("authors_without_approvals")
        authors_without_approvals_col = authors_without_approvals_query.get()
        authors_without_approvals = []
        for author_without_approval in authors_without_approvals_col:
            authors_without_approvals.append(str(author_without_approval.id))
        
        isRejecting = latest_author in rejecting_authors
        print('Latest author is rejecting: ' + str(isRejecting))
        isApproving = latest_author in approving_authors
        print('Latest author is approving: ' + str(isApproving))
        withoutApproval = latest_author in authors_without_approvals
        print('Latest author is without approval: ' + str(withoutApproval))

        if not isRejecting and not isApproving and not withoutApproval:
            print('Sending approval request to: ' + latest_author + " at " + str(datetime.now(pytz.timezone('CET'))))
            sys.stdout.flush()
            chat_id = messengerBot.send_message_return_chat_id(latest_author, MESSAGE_FOR_APPROVERS)
            db.collection("authors_without_approvals").document(latest_author).set({"datetime": datetime.now(pytz.timezone('CET')), "chat_id": chat_id})
            there_are_new_authors_without_approvals = True

def main():
    print('Starting monitoring...')
    sys.stdout.flush()

    # Watch out for new seekers
    col_query = db.collection("seekers").order_by("datetime", direction=firestore.Query.DESCENDING).limit(1)
    query_watch = col_query.on_snapshot(on_snapshot_seekers)

    # Watch out for new unapproved posts
    latest_post_query = db.collection_group("posts").order_by("datetime", direction=firestore.Query.DESCENDING).limit(1)
    latest_post_watch = latest_post_query.on_snapshot(on_snapshot_posts)

def days_ago(n):
    return datetime.now(pytz.timezone('CET')) - timedelta(days=n)

# Check if a message implies approval
def isApproval(msg):
    completion = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {
                "role": "user",
                "content": "Consider the following response and respond with '1' if it suggests an approval, whether explicit or implicit, and '0' if it suggests otherwise. Look for any language that indicates agreement, acceptance, or lack of objection. The message: " + msg + "\""
            }
        ],
        temperature=0,
        max_tokens=10,
        top_p=0,
        frequency_penalty=0,
        presence_penalty=0
    )
    approved = completion.choices[0].message.content
    print('Approved: ' + approved)
    sys.stdout.flush()
    return approved == '1'

def check_latest_msg(new_message_chat_ids):
    global there_are_new_authors_without_approvals

    for chat_id in new_message_chat_ids:
        # Pick a random waiting period
        random_integer = random.randint(5, 15)
        print(f'Waiting for {random_integer} seconds before checking last message for chat_id {chat_id}')
        sys.stdout.flush()
        t_module.sleep(random_integer)

        # Click on the message container to open the chat
        messengerBot.switch_message_window(chat_id)

        # Check the last message
        last_msg = messengerBot.get_last_msg()
        print('Last message from chat: ' + str(last_msg))
        sys.stdout.flush()

        # If there is no new message
        if last_msg == MESSAGE_FOR_APPROVERS or not last_msg:
            print('No new message or waiting for approval response.')
            sys.stdout.flush()
            pass
        elif isApproval(last_msg): 
            # Add an entry to approving authors and delete the entry from authors_without_approvals
            # Get a reference to the document
            # Query the collection to find the document with the specific chat_id
            query = db.collection("authors_without_approvals").where("chat_id", "==", chat_id).limit(1)
            results = query.get()

            # Check if the document exists and retrieve it
            if results:
                author_without_approval_ref = results[0].reference
                print("Document found:", author_without_approval_ref.id)
                print("author with approval: ", author_without_approval_ref)
                print(f'Approval received. Adding author to approving_authors ' + "at" + str(datetime.now(pytz.timezone('CET'))))
                sys.stdout.flush()
                # Add the resulting document to the collection "approving_authors"
                db.collection('approving_authors').document(results[0].id).set({"datetime": datetime.now(pytz.timezone('CET'))})
                # Delete author_requiring_approval from authors_without_approvals
                # Delete the document
                author_without_approval_ref.delete()
            else:
                print("No document found with chat_id:", chat_id)
        else:
            query = db.collection("authors_without_approvals").where("chat_id", "==", chat_id).limit(1)
            results = query.get()

            # Check if the document exists and retrieve it
            if results:
                author_without_approval_ref = results[0].reference
                print("Document found:", author_without_approval_ref.id)
                # Add the author to the list of rejecting authors
                print(f'Rejection received from {results[0].id}. Adding to rejecting authors at ' + str(datetime.now(pytz.timezone('CET'))))
                sys.stdout.flush()
                rejecting_authors_ref = db.collection('rejecting_authors').document(results[0].id).set({"datetime": datetime.now(pytz.timezone('CET')), "chat_id": chat_id})
                db.collection("authors_without_approvals").document(results[0].id).delete()
            else:
                print("No document found with chat_id:", chat_id)

        there_are_new_authors_without_approvals = True



def check_for_new_approvals():
    global there_are_new_authors_without_approvals

    while True:
        # Pick a random waiting period
        random_integer = random.randint(20, 30)
        print(f'Waiting for {random_integer} seconds before checking blue dot')
        sys.stdout.flush()
        t_module.sleep(random_integer)

        with lock: 
            # a[href='https://www.messenger.com/e2ee/t/7801225146637685/']" is msg container selector for my fb profile
            messengerBot.switch_message_window("7801225146637685")
            # Checks for new messages and returns a list of chat ids if any.
            new_message_chat_ids = messengerBot.get_new_message_chat_ids()
            print("new_message_chat_ids" + str(new_message_chat_ids))
            if new_message_chat_ids:
                check_latest_msg(new_message_chat_ids)

        

if __name__ == "__main__":
    try:
        print('Script started.')
        sys.stdout.flush()
        main()
        check_for_new_approvals()
    except Exception as e:
        # Extract information from the exception
        exception_type = type(e).__name__
        error_message = str(e)
        stack_trace = traceback.format_exc()  # Use traceback module

        # Print or handle the extracted information
        print("Exception Type:", exception_type)
        print("Error Message:", error_message)
        print("Stack Trace:", stack_trace)
        sys.stdout.flush()
        fb_login.sendMail("AdSender Stopped", "")
