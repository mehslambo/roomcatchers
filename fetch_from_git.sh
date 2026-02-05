#!/bin/bash
set -e

# Define variables
REPO_URL="https://$GITHUB_USERNAME:$GITHUB_TOKEN@github.com/mehslambo/roomcatchers.git"
CLONE_DIR="/path/to/clone"

# Check if the directory already exists and contains a .git folder
if [ -d "$CLONE_DIR/.git" ]; then
  echo "Directory $CLONE_DIR already exists and is a Git repository. Pulling latest changes."
  cd "$CLONE_DIR"
  git pull
else
  echo "Directory $CLONE_DIR does not exist or is not a Git repository. Cloning repository."
  rm -rf "$CLONE_DIR" # Remove the directory if it exists and is not a git repository
  git clone "$REPO_URL" "$CLONE_DIR"
fi

echo "Repository has been updated."

# Remove the lock file if it exists
if [ -f /tmp/.X99-lock ]; then
  echo "Removing stale X99 lock file."
  rm -f /tmp/.X99-lock
fi

# Use the DISPLAY variable from Docker or default to :99
DISPLAY_ID=${DISPLAY:-:99}

# Extract only the numeric part (e.g., from ":99" to "99")
DISPLAY_NUM=${DISPLAY_ID#:}

# Start Xvfb if not already running on the given display
if ! pgrep -x "Xvfb" > /dev/null; then
  echo "Starting Xvfb on display $DISPLAY_NUM."
  Xvfb $DISPLAY_ID -screen 0 2665x1096x24 &
else
  echo "Xvfb is already running."
fi

# Export the display variable
export DISPLAY=$DISPLAY_ID

# Confirm the setup
echo "✅ Xvfb running on DISPLAY=$DISPLAY_ID"
