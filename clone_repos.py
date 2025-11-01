import json
import os
import subprocess
import logging
import time
from pathlib import Path
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('cloning.log'),
        logging.StreamHandler()
    ]
)

class RepositoryCloner:
    def __init__(self, data_file="solidity_repos.jsonl", output_dir="repos"):
        self.data_file = Path(data_file)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Track cloning progress
        self.cloned_repos = set()
        self.failed_repos = set()
        self.load_progress()

    def load_progress(self):
        """Load previously cloned repositories to resume progress"""
        progress_file = self.output_dir / "cloning_progress.json"
        if progress_file.exists():
            try:
                with progress_file.open('r') as f:
                    progress = json.load(f)
                    self.cloned_repos = set(progress.get('cloned_repos', []))
                    self.failed_repos = set(progress.get('failed_repos', []))
                logging.info(f"Loaded progress: {len(self.cloned_repos)} cloned, {len(self.failed_repos)} failed")
            except Exception as e:
                logging.warning(f"Could not load progress file: {e}")

    def save_progress(self):
        """Save cloning progress to resume later"""
        progress_file = self.output_dir / "cloning_progress.json"
        try:
            with progress_file.open('w') as f:
                json.dump({
                    'cloned_repos': list(self.cloned_repos),
                    'failed_repos': list(self.failed_repos)
                }, f, indent=2)
        except Exception as e:
            logging.error(f"Could not save progress file: {e}")

    def read_repositories(self):
        """Read repositories from JSONL file"""
        repositories = []
        if not self.data_file.exists():
            logging.error(f"Data file {self.data_file} not found")
            return repositories

        try:
            with self.data_file.open('r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        repo_data = json.loads(line)
                        repositories.append(repo_data)
                    except json.JSONDecodeError as e:
                        logging.warning(f"Invalid JSON on line {line_num}: {e}")
                        continue
        except Exception as e:
            logging.error(f"Error reading data file: {e}")
        
        logging.info(f"Loaded {len(repositories)} repositories from {self.data_file}")
        return repositories

    def get_repo_folder_name(self, repo_name):
        """Convert repo name to valid folder name"""
        # Replace slashes and other problematic characters
        return repo_name.replace('/', '__').replace('\\', '__')

    def clone_repository(self, repo_data):
        """Clone a single repository"""
        repo_name = repo_data["name"]
        clone_url = repo_data["clone_url"]
        
        # Skip if already cloned or failed
        if repo_name in self.cloned_repos or repo_name in self.failed_repos:
            return repo_name, "skipped"

        folder_name = self.get_repo_folder_name(repo_name)
        repo_path = self.output_dir / folder_name

        # Skip if folder already exists
        if repo_path.exists():
            logging.info(f"Repository {repo_name} already exists at {repo_path}")
            self.cloned_repos.add(repo_name)
            return repo_name, "exists"

        logging.info(f"Cloning {repo_name} from {clone_url}")
        
        try:
            # Clone the repository
            result = subprocess.run(
                ['git', 'clone', clone_url, str(repo_path)],
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            if result.returncode == 0:
                logging.info(f"Successfully cloned {repo_name}")
                self.cloned_repos.add(repo_name)
                return repo_name, "success"
            else:
                error_msg = result.stderr.strip()
                logging.error(f"Failed to clone {repo_name}: {error_msg}")
                self.failed_repos.add(repo_name)
                return repo_name, f"failed: {error_msg}"
                
        except subprocess.TimeoutExpired:
            logging.error(f"Timeout while cloning {repo_name}")
            self.failed_repos.add(repo_name)
            # Clean up partial clone
            if repo_path.exists():
                shutil.rmtree(repo_path)
            return repo_name, "timeout"
        except Exception as e:
            logging.error(f"Error cloning {repo_name}: {e}")
            self.failed_repos.add(repo_name)
            return repo_name, f"error: {e}"

    def clone_all_repositories(self, max_workers=5, batch_size=None):
        """Clone all repositories with optional parallel processing"""
        repositories = self.read_repositories()
        
        if not repositories:
            logging.error("No repositories to clone")
            return

        # Filter out already processed repos
        repos_to_clone = [
            repo for repo in repositories 
            if repo["name"] not in self.cloned_repos and repo["name"] not in self.failed_repos
        ]

        if not repos_to_clone:
            logging.info("All repositories have already been processed")
            return

        logging.info(f"Starting to clone {len(repos_to_clone)} repositories")
        
        # Apply batch size limit if specified
        if batch_size:
            repos_to_clone = repos_to_clone[:batch_size]
            logging.info(f"Limiting to first {batch_size} repositories")

        start_time = time.time()
        results = []

        if max_workers > 1:
            # Use parallel processing
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_to_repo = {
                    executor.submit(self.clone_repository, repo): repo["name"] 
                    for repo in repos_to_clone
                }
                
                for future in as_completed(future_to_repo):
                    repo_name = future_to_repo[future]
                    try:
                        result = future.result()
                        results.append(result)
                        # Save progress periodically
                        if len(results) % 10 == 0:
                            self.save_progress()
                    except Exception as e:
                        logging.error(f"Exception cloning {repo_name}: {e}")
                        results.append((repo_name, f"exception: {e}"))
                        self.failed_repos.add(repo_name)
        else:
            # Sequential processing
            for repo in repos_to_clone:
                result = self.clone_repository(repo)
                results.append(result)
                # Save progress periodically
                if len(results) % 10 == 0:
                    self.save_progress()
                # Small delay to be respectful to git servers
                time.sleep(1)

        # Final progress save
        self.save_progress()

        # Generate summary
        self.generate_summary(results, time.time() - start_time)

    def generate_summary(self, results, total_time):
        """Generate and log a summary of the cloning process"""
        success_count = sum(1 for _, status in results if status == "success")
        exists_count = sum(1 for _, status in results if status == "exists")
        skipped_count = sum(1 for _, status in results if status == "skipped")
        failed_count = len(results) - success_count - exists_count - skipped_count

        logging.info("\n" + "="*50)
        logging.info("CLONING SUMMARY")
        logging.info("="*50)
        logging.info(f"Total repositories processed: {len(results)}")
        logging.info(f"Successfully cloned: {success_count}")
        logging.info(f"Already existed: {exists_count}")
        logging.info(f"Skipped (already processed): {skipped_count}")
        logging.info(f"Failed: {failed_count}")
        logging.info(f"Total time: {total_time:.2f} seconds")
        logging.info(f"Average time per repo: {total_time/len(results):.2f} seconds")
        logging.info(f"Output directory: {self.output_dir.absolute()}")

        # Log failed repositories
        if failed_count > 0:
            logging.info("\nFailed repositories:")
            for repo_name, status in results:
                if status not in ["success", "exists", "skipped"]:
                    logging.info(f"  - {repo_name}: {status}")

    def cleanup_partial_clones(self):
        """Remove partially cloned repositories (empty or very small directories)"""
        logging.info("Cleaning up partial clones...")
        cleaned_count = 0
        
        for item in self.output_dir.iterdir():
            if item.is_dir():
                # Check if directory is empty or very small (likely failed clone)
                try:
                    size = sum(f.stat().st_size for f in item.rglob('*') if f.is_file())
                    if size < 1024:  # Less than 1KB
                        logging.info(f"Removing partial clone: {item.name} (size: {size} bytes)")
                        shutil.rmtree(item)
                        cleaned_count += 1
                except Exception as e:
                    logging.warning(f"Could not check/remove {item}: {e}")
        
        logging.info(f"Cleaned up {cleaned_count} partial clones")

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Clone Solidity repositories from JSONL file')
    parser.add_argument('--data-file', default='solidity_repos.jsonl', 
                       help='Input JSONL file with repository data')
    parser.add_argument('--output-dir', default='repos', 
                       help='Output directory for cloned repositories')
    parser.add_argument('--max-workers', type=int, default=5,
                       help='Maximum number of parallel cloning processes')
    parser.add_argument('--batch-size', type=int, default=None,
                       help='Limit number of repositories to clone (for testing)')
    parser.add_argument('--cleanup', action='store_true',
                       help='Clean up partial clones before starting')
    
    args = parser.parse_args()
    
    cloner = RepositoryCloner(args.data_file, args.output_dir)
    
    if args.cleanup:
        cloner.cleanup_partial_clones()
    
    cloner.clone_all_repositories(
        max_workers=args.max_workers,
        batch_size=args.batch_size
    )

if __name__ == "__main__":
    main()
