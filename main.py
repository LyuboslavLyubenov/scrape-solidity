import requests
import json
import time
import logging
from pathlib import Path
from datetime import datetime, timedelta
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraping.log'),
        logging.StreamHandler()
    ]
)

# Use environment variable for token (more secure)
TOKEN = os.getenv('GITHUB_TOKEN')
HEADERS = {"Authorization": f"token {TOKEN}"}
OUTPUT_FILE = Path("solidity_repos.jsonl")

# Track processed repositories to avoid duplicates
processed_repos = set()

def search_solidity_repos(query, page=1):
    """Search for Solidity repositories with better error handling and rate limiting"""
    url = f"https://api.github.com/search/repositories?q={query}&sort=stars&order=desc&per_page=100&page={page}"
    
    logging.info(f"Requesting page {page} with query: {query}")
    start_time = time.time()
    
    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
        response_time = time.time() - start_time
        logging.info(f"Page {page} response received in {response_time:.2f}s with status {response.status_code}")
        
        # Check rate limits
        remaining_requests = int(response.headers.get('X-RateLimit-Remaining', 0))
        if remaining_requests < 10:
            logging.warning(f"Only {remaining_requests} requests remaining in current rate limit window")
        
        if response.status_code == 200:
            data = response.json()
            total_count = data.get('total_count', 0)
            items = data.get('items', [])
            logging.info(f"Page {page}: Found {len(items)} repositories (Total matches: {total_count})")
            return items, total_count
            
        elif response.status_code == 422:
            logging.warning(f"422 error - likely reached GitHub's 1000-result limit for query: {query}")
            return [], 0
            
        elif response.status_code == 403:
            reset_time = int(response.headers.get('X-RateLimit-Reset', 0))
            current_time = time.time()
            sleep_time = max(reset_time - current_time, 60)
            logging.warning(f"Rate limit hit. Waiting {sleep_time:.0f} seconds")
            time.sleep(sleep_time)
            return [], 0
            
        else:
            logging.error(f"Error {response.status_code}: {response.text}")
            time.sleep(60)
            return [], 0
            
    except requests.exceptions.RequestException as e:
        logging.error(f"Request failed: {e}")
        time.sleep(30)
        return [], 0

def save_repository(repo_data, file_handle):
    """Save repository data to file if not already processed"""
    repo_name = repo_data["name"]
    if repo_name not in processed_repos:
        file_handle.write(json.dumps(repo_data) + "\n")
        processed_repos.add(repo_name)
        return True
    return False

def get_date_ranges():
    """Generate date ranges to break search into smaller chunks and avoid 1000-result limit"""
    current_date = datetime.now()
    start_date = datetime(2020, 1, 1) 
    
    dates = []
    temp_date = start_date
    
    while temp_date <= current_date:
        next_date = temp_date + timedelta(days=30)
        if next_date > current_date:
            next_date = current_date
        
        date_range = {
            'start': temp_date.strftime('%Y-%m-%d'),
            'end': next_date.strftime('%Y-%m-%d')
        }
        dates.append(date_range)
        temp_date = next_date + timedelta(days=1)
    
    return dates

def main():
    logging.info("Starting comprehensive Solidity repository scraping")
    start_time = time.time()
    total_repos = 0
    
    # Load existing repositories to avoid duplicates
    if OUTPUT_FILE.exists():
        logging.info(f"Loading existing repositories from {OUTPUT_FILE}")
        with OUTPUT_FILE.open('r') as f:
            for line in f:
                try:
                    repo_data = json.loads(line.strip())
                    processed_repos.add(repo_data["name"])
                except json.JSONDecodeError:
                    continue
        logging.info(f"Loaded {len(processed_repos)} existing repositories")
    
    try:
        with OUTPUT_FILE.open("a") as f:
            search_strategies = [
                "language:Solidity",
            ]
            
            for strategy in search_strategies:
                logging.info(f"Using search strategy: {strategy}")
                page = 1
                strategy_repos = 0
                
                while page <= 10:
                    repos, total_count = search_solidity_repos(strategy, page)
                    
                    if not repos:
                        break
                    
                    page_repos = 0
                    for repo in repos:
                        repo_data = {
                            "name": repo["full_name"],
                            "url": repo["html_url"],
                            "clone_url": repo["clone_url"],
                            "stars": repo["stargazers_count"],
                            "forks": repo["forks_count"],
                            "description": repo["description"],
                            "created_at": repo["created_at"],
                            "updated_at": repo["updated_at"],
                            "size": repo["size"],
                            "language": repo.get("language", "Solidity")
                        }
                        
                        if save_repository(repo_data, f):
                            page_repos += 1
                            total_repos += 1
                    
                    logging.info(f"Strategy '{strategy}' Page {page}: Saved {page_repos} new repositories")
                    strategy_repos += page_repos
                    
                    if page_repos == 0: 
                        break
                    
                    page += 1
                    time.sleep(2)
                
                logging.info(f"Strategy '{strategy}' completed: {strategy_repos} new repositories")
            
            logging.info("Starting date-based search strategy")
            date_ranges = get_date_ranges()
            
            for date_range in date_ranges:
                date_query = f"language:Solidity+created:{date_range['start']}..{date_range['end']}"
                logging.info(f"Searching date range: {date_range['start']} to {date_range['end']}")
                
                page = 1
                date_range_repos = 0
                
                while page <= 10:
                    repos, total_count = search_solidity_repos(date_query, page)
                    
                    if not repos:
                        break
                    
                    page_repos = 0
                    for repo in repos:
                        repo_data = {
                            "name": repo["full_name"],
                            "url": repo["html_url"],
                            "clone_url": repo["clone_url"],
                            "stars": repo["stargazers_count"],
                            "forks": repo["forks_count"],
                            "description": repo["description"],
                            "created_at": repo["created_at"],
                            "updated_at": repo["updated_at"],
                            "size": repo["size"],
                            "language": repo.get("language", "Solidity")
                        }
                        
                        if save_repository(repo_data, f):
                            page_repos += 1
                            total_repos += 1
                    
                    logging.info(f"Date range {date_range['start']} Page {page}: Saved {page_repos} new repositories")
                    date_range_repos += page_repos
                    
                    if page_repos == 0:
                        break
                    
                    page += 1
                    time.sleep(2)
                
                logging.info(f"Date range {date_range['start']}-{date_range['end']}: {date_range_repos} new repositories")
                
    except Exception as e:
        logging.error(f"Unexpected error in main loop: {e}")
        raise
    
    finally:
        total_time = time.time() - start_time
        logging.info(
            f"Scraping completed: {total_repos} new repositories saved in {total_time/60:.1f} minutes "
            f"({total_repos/(total_time/60) if total_time > 0 else 0:.1f} repos/minute)"
        )
        logging.info(f"Total unique repositories in database: {len(processed_repos)}")

if __name__ == "__main__":
    main()
