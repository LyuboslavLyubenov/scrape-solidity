# Solidity Repository Scraper (2020-Present)

A python program for scraping Solidity repositories from GitHub from 2020 onwards.

## Features

- **Focused Time Range**: Specifically collects Solidity repositories from 2020 to present
- **Duplicate Prevention**: Tracks processed repositories to avoid duplicates
- **Rate Limit Handling**: Automatically handles GitHub API rate limits
- **Parallel Cloning**: Clone multiple repositories simultaneously
- **Date-based Sorting**: Sort repositories by creation date
- **Progress Tracking**: Resume cloning from where you left off
- **Comprehensive Logging**: Detailed logging for monitoring and debugging

## Project Structure

```
scrape-solidity/
├── main.py                 # Main scraping script
├── clone_repos.py          # Repository cloning utility
├── requirements.txt        # Python dependencies
├── solidity_repos.jsonl    # Scraped repository data (generated)
├── scraping.log           # Scraping logs (generated)
├── cloning.log            # Cloning logs (generated)
└── repos/                 # Cloned repositories (generated)
```

## Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd scrape-solidity
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up GitHub Token:**
   - Create a GitHub Personal Access Token with `public_repo` scope
   - Set it as an environment variable:
     ```bash
     export GITHUB_TOKEN="your_token_here"
     ```
   - Or modify the `TOKEN` variable in `main.py` (not recommended for security)

## Usage

### 1. Scrape Solidity Repositories (2020-Present)

Run the main scraping script to collect repository data:

```bash
python main.py
```

This will:
- Search for Solidity repositories created from January 2020 to present
- Use multiple strategies to bypass GitHub's 1000-result limit
- Handle rate limits automatically
- Save results to `solidity_repos.jsonl`
- Generate detailed logs in `scraping.log`

### 2. Clone Repositories

After scraping, clone the repositories:

```bash
python clone_repos.py
```

## Output Files

### Repository Data (JSONL Format)
Each line contains a JSON object with repository information:
```json
{
  "name": "owner/repo-name",
  "url": "https://github.com/owner/repo-name",
  "clone_url": "https://github.com/owner/repo-name.git",
  "stars": 123,
  "forks": 45,
  "description": "Repository description",
  "created_at": "2020-01-01T00:00:00Z",
  "updated_at": "2023-01-01T00:00:00Z",
  "size": 1024,
  "language": "Solidity"
}
```

### Log Files
- `scraping.log`: Detailed logs from the scraping process
- `cloning.log`: Detailed logs from the cloning process

### Progress Tracking
- `repos/cloning_progress.json`: Tracks cloned and failed repositories for resuming

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Disclaimer

This tool is for educational and research purposes. Please:
- Respect GitHub's API rate limits
- Follow GitHub's Terms of Service
- Use responsibly and ethically
- Consider the impact on repository owners
