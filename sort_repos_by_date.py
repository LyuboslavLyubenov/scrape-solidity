import json
from datetime import datetime
from pathlib import Path

def sort_repos_by_date(input_file, output_file=None, reverse=False):
    """
    Sort repositories in a JSONL file by creation date.
    
    Args:
        input_file (str): Path to input JSONL file
        output_file (str): Path to output JSONL file (optional)
        reverse (bool): If True, sort in descending order (newest first)
    
    Returns:
        list: Sorted list of repository dictionaries
    """
    input_path = Path(input_file)
    
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")
    
    # Read all repositories
    repos = []
    with input_path.open('r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    repo_data = json.loads(line)
                    repos.append(repo_data)
                except json.JSONDecodeError as e:
                    print(f"Warning: Skipping invalid JSON line: {e}")
    
    print(f"Read {len(repos)} repositories from {input_file}")
    
    # Sort by creation date
    def get_created_at(repo):
        created_str = repo.get('created_at', '')
        try:
            # Parse ISO format datetime (e.g., "2016-08-01T20:54:54Z")
            return datetime.fromisoformat(created_str.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            # Return a very old date for invalid/missing dates
            return datetime.min
    
    sorted_repos = sorted(repos, key=get_created_at, reverse=reverse)
    
    # Write to output file if specified
    if output_file:
        output_path = Path(output_file)
        with output_path.open('w', encoding='utf-8') as f:
            for repo in sorted_repos:
                f.write(json.dumps(repo) + '\n')
        print(f"Sorted {len(sorted_repos)} repositories written to {output_file}")
    
    return sorted_repos

def sort_repos_by_date_asc(input_file, output_file=None):
    """Sort repositories in ascending order (oldest first)"""
    return sort_repos_by_date(input_file, output_file, reverse=False)

def sort_repos_by_date_desc(input_file, output_file=None):
    """Sort repositories in descending order (newest first)"""
    return sort_repos_by_date(input_file, output_file, reverse=True)

def print_date_stats(repos):
    """Print statistics about repository creation dates"""
    if not repos:
        print("No repositories to analyze")
        return
    
    dates = []
    for repo in repos:
        created_str = repo.get('created_at', '')
        try:
            date = datetime.fromisoformat(created_str.replace('Z', '+00:00'))
            dates.append(date)
        except (ValueError, AttributeError):
            continue
    
    if dates:
        oldest = min(dates)
        newest = max(dates)
        print(f"Date range: {oldest.strftime('%Y-%m-%d')} to {newest.strftime('%Y-%m-%d')}")
        print(f"Total repositories with valid dates: {len(dates)}")
        
        # Count by year
        year_counts = {}
        for date in dates:
            year = date.year
            year_counts[year] = year_counts.get(year, 0) + 1
        
        print("\nRepositories by year:")
        for year in sorted(year_counts.keys()):
            print(f"  {year}: {year_counts[year]} repositories")

def main():
    """Main function to demonstrate usage"""
    input_file = "solidity_repos.jsonl"
    output_file_asc = "solidity_repos_sorted_asc.jsonl"
    output_file_desc = "solidity_repos_sorted_desc.jsonl"
    
    try:
        # Sort by oldest first
        print("Sorting repositories by date (oldest first)...")
        repos_asc = sort_repos_by_date_asc(input_file, output_file_asc)
        
        # Sort by newest first  
        print("\nSorting repositories by date (newest first)...")
        repos_desc = sort_repos_by_date_desc(input_file, output_file_desc)
        
        # Print statistics
        print("\n=== Repository Date Statistics ===")
        print_date_stats(repos_asc)
        
        # Show first few repositories from each sorted list
        print(f"\n=== First 5 repositories (oldest first) ===")
        for i, repo in enumerate(repos_asc[:5]):
            print(f"{i+1}. {repo['name']} - {repo['created_at']} - {repo['stars']} stars")
        
        print(f"\n=== First 5 repositories (newest first) ===")
        for i, repo in enumerate(repos_desc[:5]):
            print(f"{i+1}. {repo['name']} - {repo['created_at']} - {repo['stars']} stars")
            
    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("Please make sure solidity_repos.jsonl exists in the current directory")
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    main()
