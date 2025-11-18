This is code from the project Roomcatchers.com

fetchAndFilter.py module is responsible for iterating over Facebook groups and adding new posts to the collection of spam, housing seekers or valid housing offerings in the DB, using ChatGPT.

fetchAndFilter.py uses FacebookBot.py, which provides APIs for interacting with the Facebook groups. FacebookBot.py, in turn, interacts with the browser driver using Selenium.

If a new housing offer is added to the DB by fetchAndFilter.py, msg_manager.py sends a message to the landlord asking for approval to re-publish the post on roomcatchers.com. If the landlord approves, it is reflected in the corresponding DB entry.

When a landlord’s approval for the post is received, notifier_fb_groups.py, notifier_ig_and_telegram.py and notifier_web_news_feed.py modules make a new post in a Facebook group, on Instagram and news feed on the website, and Telegram, respectively. 

Because Facebook started blocking my accounts by using more sophisticated automation detection mechanisms, and my messages to landlords started to be treated as spam, I had to shut down the project.

Dependency graph:
<img width="964" height="1082" alt="image" src="https://github.com/user-attachments/assets/6d6991b4-307e-4aa9-9afe-d9448f895e66" />
