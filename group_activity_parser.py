import re
from bs4 import BeautifulSoup
from datetime import datetime, timedelta

def parse_last_active_time(time_str):
    # This function will attempt to parse the time string into a datetime object
    if not time_str:
        raise ValueError("Empty time string provided")
    try:
        # Handle common phrases like "a week ago", "3 days ago", etc.
        if "ago" in time_str:
            parts = time_str.split()
            if len(parts) >= 2:
                # Handle "about an hour ago" or "an hour ago"
                if "about" in parts:
                    parts.remove("about")
                if "an" in parts or "a" in parts:
                    parts[0] = "1"
                
                number = int(parts[0])
                unit = parts[1]
                
                if "day" in unit:
                    return datetime.now() - timedelta(days=number)
                elif "week" in unit:
                    return datetime.now() - timedelta(weeks=number)
                elif "hour" in unit:
                    return datetime.now() - timedelta(hours=number)
                elif "minute" in unit:
                    return datetime.now() - timedelta(minutes=number)
                elif "second" in unit:
                    return datetime.now() - timedelta(seconds=number)
    except Exception as e:
        print(f"Error parsing time: {e}")
    return None

def extract_group_activity(html_content):
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Define a regex pattern to identify potential 'Last active' phrases
    last_activity_pattern = re.compile(
        r'\b(?:Last active|Laatst actief|Última actividad|Dernière activité|Zuletzt aktiv)\b',
        re.IGNORECASE
    )
    
    # Define a regex pattern to extract group name before 'Last active'
    group_name_pattern = re.compile(
        r'^(.+?)(?=\s+(?:Last active|Laatst actief|Última actividad|Dernière activité|Zuletzt aktiv))',
        re.IGNORECASE
    )
    
    # Find all strings that match the 'Last active' pattern
    matches = soup.find_all(string=last_activity_pattern)
    
    if not matches:
        print("No 'Last active' tags found in the HTML.")
        return [], {}
    
    group_urls = []
    url_to_last_active = {}
    
    for idx, match in enumerate(matches, start=1):
        parent = match.find_parent()
        if parent:
            # Traverse up the DOM to find the nearest <a> tag with '/groups/' in href
            group_name = None
            group_href = None
            last_active_time = None
            
            # Extract the last active time from the match
            # Find the next sibling span or div that contains the time
            time_span = match.find_next('span')
            if time_span:
                last_active_time = time_span.get_text(strip=True)
            else:
                time_div = match.find_next('div')
                if time_div:
                    last_active_time = time_div.get_text(strip=True)
            
            # Convert the last active time to a datetime object
            last_active_datetime = parse_last_active_time(last_active_time)
            
            ancestor = parent
            while ancestor:
                a_tag = ancestor.find('a', href=re.compile(r'/groups/'))
                if a_tag:
                    # Extract the full text from the <a> tag
                    full_text = a_tag.get_text(separator=' ', strip=True)
                    
                    # Use regex to extract text before 'Last active'
                    match_name = group_name_pattern.search(full_text)
                    if match_name:
                        group_name = match_name.group(1).strip()
                    else:
                        # If 'Last active' not found in <a> tag, use the full text
                        group_name = full_text.strip()
                    
                    # Extract the group URL
                    group_href = a_tag.get('href', '')
                    
                    # Handle relative URLs
                    if group_href.startswith('/'):
                        group_href = f'https://www.facebook.com{group_href}'
                    
                    # Add to the list and map
                    group_urls.append(group_href)
                    url_to_last_active[group_href] = last_active_datetime if last_active_datetime else 'Unknown'
                    
                    break  # Stop searching once the group link is found
                ancestor = ancestor.find_parent()
    
    return group_urls, url_to_last_active