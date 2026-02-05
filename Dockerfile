FROM ubuntu:latest

# Add the Mozilla Team PPA for Firefox (optional)
RUN apt-get update && apt-get install -y software-properties-common && \
    add-apt-repository ppa:mozillateam/ppa

# Install necessary packages
RUN apt-get update && apt-get install -y \
    firefox \
    openvpn \
    wget \
    unzip \
    iproute2 \
    git \
    python3 \
    python3-pip \
    python3-venv \
    nano \
    file \
    firefox-esr \
    xvfb \
    nginx


# Create a virtual environment
RUN python3 -m venv /opt/venv

# Activate the virtual environment and install Python libraries
RUN /opt/venv/bin/pip install \
    requests \
    python-telegram-bot \
    openai \
    tenacity \
    urllib3 \
    pytz \
    firebase_admin \
    selenium \
    webdriver_manager \
    beautifulsoup4 \
    apscheduler \
    memory_profiler \
    pyperclip \
    flask

# Copy the scripts into the container
COPY fetch_from_git.sh /usr/local/bin/fetch_from_git.sh
RUN chmod +x /usr/local/bin/fetch_from_git.sh
COPY start_notifier_services.sh /usr/local/bin/start_notifier_services.sh
RUN chmod +x /usr/local/bin/start_notifier_services.sh

# Set the virtual environment path
ENV VIRTUAL_ENV=/opt/venv
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

# Run the script and start a bash session
CMD ["/usr/local/bin/fetch_from_git.sh"]
