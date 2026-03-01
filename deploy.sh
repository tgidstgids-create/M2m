#!/bin/bash

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}🚀 Heroku Deploy Script${NC}"

# Check if git is initialized
if [ ! -d .git ]; then
    echo -e "${YELLOW}Initializing git...${NC}"
    git init
fi

# Check if heroku CLI is installed
if ! command -v heroku &> /dev/null; then
    echo -e "${RED}Heroku CLI not found!${NC}"
    echo "Install karne ke liye:"
    echo "curl https://cli-assets.heroku.com/install.sh | sh"
    exit 1
fi

# Login if needed
heroku whoami &> /dev/null
if [ $? -ne 0 ]; then
    echo -e "${YELLOW}Please login to Heroku${NC}"
    heroku login
fi

# Get app name
read -p "Enter Heroku app name (new/existing): " APP_NAME

# Create app if new
heroku apps:info $APP_NAME &> /dev/null
if [ $? -ne 0 ]; then
    echo -e "${YELLOW}Creating new app: $APP_NAME${NC}"
    heroku create $APP_NAME
fi

# Set git remote
git remote remove heroku 2>/dev/null
heroku git:remote -a $APP_NAME

# Add all files
git add .
git commit -m "Deploy to Heroku" 2>/dev/null || echo -e "${YELLOW}No changes to commit${NC}"

# Deploy
echo -e "${GREEN}Deploying to Heroku...${NC}"
git push heroku main

# Scale worker
echo -e "${GREEN}Starting worker...${NC}"
heroku ps:scale worker=1 -a $APP_NAME

# Show logs
echo -e "${GREEN}Showing logs (Ctrl+C to exit)...${NC}"
heroku logs --tail -a $APP_NAME