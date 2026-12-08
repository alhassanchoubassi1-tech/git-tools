#!/usr/bin/env python3

import json
import os
import shutil
import stat
import subprocess
import sys
import logging
from pathlib import Path
from typing import Dict, List, Optional


class GitTools:
    # Backwards-compatible default hook set, used when "hooks_directory" is not
    # specified in the configuration file.
    DEFAULT_HOOKS_DIRECTORY = "hooks/git-commit-msg-resources/git-hooks"

    def __init__(self, config_file: str = "repositories.json", interactive: bool = False):
        """Initialise and configure"""
        self.config_file = config_file
        self.interactive = interactive
        self.config = self._load_config()
        self.base_url = self.config.get("base_url", "")
        self.checkout_directory = Path(self.config.get("checkout_directory", "."))
        self.repositories = self.config.get("repositories", [])
        self.hooks_directory = self.config.get("hooks_directory", self.DEFAULT_HOOKS_DIRECTORY)
        # git-tools.py's own directory, used to resolve hooks_directory regardless
        # of the caller's current working directory.
        self.script_directory = Path(__file__).resolve().parent
        
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)
        
    def _load_config(self) -> Dict:
        """Load config"""
        try:
            with open(self.config_file, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            self.logger.error(f"Configuration file {self.config_file} not found")
            sys.exit(1)
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in {self.config_file}: {e}")
            sys.exit(1)
    
    def _run_command(self, command: List[str], cwd: Optional[str] = None) -> tuple:
        """Runs a shell command and return (success, output, error)."""
        try:
            result = subprocess.run(
                command,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minutes timeout
            )
            return result.returncode == 0, result.stdout.strip(), result.stderr.strip()
        except subprocess.TimeoutExpired:
            return False, "", "Command timeout"
        except Exception as e:
            return False, "", str(e)
    
    def _run_command_interactive(self, command: List[str], cwd: Optional[str] = None) -> tuple:
        """Run a command that may require user interaction (like credential prompts)."""
        try:
            self.logger.info(f"Running interactive command: {' '.join(command)}")
            result = subprocess.run(
                command,
                cwd=cwd,
                timeout=300  # 5 minutes timeout
            )
            # For interactive commands, we don't capture output but just return success/failure
            return result.returncode == 0, "", ""
        except subprocess.TimeoutExpired:
            return False, "", "Command timeout"
        except Exception as e:
            return False, "", str(e)
    
    def _get_repo_url(self, repo_name: str) -> str:
        """Construct the full repository URL."""
        # Remove trailing slash from base_url if present
        base = self.base_url.rstrip('/')
        return f"{base}/{repo_name}"
    
    def _repo_exists(self, repo_name: str) -> bool:
        """Check if repository directory exists and is a git repo."""
        repo_path = self.checkout_directory / repo_name
        return repo_path.exists() and (repo_path / '.git').exists()
    
    def _get_repo_path(self, repo_name: str) -> Path:
        """Get the full path to a repository."""
        return self.checkout_directory / repo_name
    
    def clone_repositories(self) -> None:
        """Clone all repositories. Skip if already exists."""
        self.logger.info(f"Starting clone operation for {len(self.repositories)} repositories")
        self.logger.info(f"Checkout directory: {self.checkout_directory}")
        
        # Ensure checkout directory exists
        self.checkout_directory.mkdir(parents=True, exist_ok=True)
        
        success_count = 0
        skip_count = 0
        error_count = 0
        
        for repo in self.repositories:
            self.logger.info(f"Processing repository: {repo}")
            
            if self._repo_exists(repo):
                self.logger.info(f"Repository {repo} already exists, skipping")
                skip_count += 1
                continue
            
            repo_url = self._get_repo_url(repo)
            repo_path = self._get_repo_path(repo)
            self.logger.info(f"Cloning {repo_url} to {repo_path}")
            
            if self.interactive:
                success, output, error = self._run_command_interactive(['git', 'clone', repo_url, str(repo_path)])
            else:
                success, output, error = self._run_command(['git', 'clone', repo_url, str(repo_path)])
            
            if success:
                self.logger.info(f"Successfully cloned {repo}")
                success_count += 1
            else:
                if self.interactive:
                    self.logger.error(f"Failed to clone {repo}")
                else:
                    self.logger.error(f"Failed to clone {repo}: {error}")
                error_count += 1
        
        self.logger.info(f"Clone operation completed: {success_count} cloned, {skip_count} skipped, {error_count} errors")
    
    def update_repositories(self) -> None:
        """Update all repositories by switching to main/master and pulling."""
        self.logger.info(f"Starting update operation for {len(self.repositories)} repositories")
        self.logger.info(f"Checkout directory: {self.checkout_directory}")
        
        success_count = 0
        error_count = 0
        
        for repo in self.repositories:
            self.logger.info(f"Updating repository: {repo}")
            
            if not self._repo_exists(repo):
                self.logger.warning(f"Repository {repo} does not exist, skipping")
                continue
            
            repo_path = self._get_repo_path(repo)
            
            # Check if repo has uncommitted changes
            success, output, error = self._run_command(['git', 'status', '--porcelain'], cwd=str(repo_path))
            if success and output.strip():
                self.logger.warning(f"Repository {repo} has uncommitted changes, skipping update")
                error_count += 1
                continue
            # Switch to master branch
            success, output, error = self._run_command(['git', 'checkout', 'master'], cwd=str(repo_path))
            if not success:
                # Try 'main' if 'master' doesn't exist
                success, output, error = self._run_command(['git', 'checkout', 'main'], cwd=str(repo_path))
                if not success:
                    self.logger.error(f"Failed to checkout master/main branch for {repo}: {error}")
                    error_count += 1
                    continue
            
            # Pull latest changes
            if self.interactive:
                success, output, error = self._run_command_interactive(['git', 'pull'], cwd=str(repo_path))
            else:
                success, output, error = self._run_command(['git', 'pull'], cwd=str(repo_path))
                
            if success:
                self.logger.info(f"Successfully updated {repo}")
                success_count += 1
            else:
                if self.interactive:
                    self.logger.error(f"Failed to pull latest changes for {repo}")
                else:
                    self.logger.error(f"Failed to pull latest changes for {repo}: {error}")
                error_count += 1
        
        self.logger.info(f"Update operation completed: {success_count} updated, {error_count} errors")
    
    def list_repositories(self) -> None:
        """List all repositories and their status."""
        self.logger.info("Repository Status:")
        self.logger.info(f"Base URL: {self.base_url}")
        self.logger.info(f"Checkout Directory: {self.checkout_directory}")
        self.logger.info("-" * 50)
        
        for repo in self.repositories:
            if self._repo_exists(repo):
                repo_path = self._get_repo_path(repo)
                
                # Get current branch
                success, branch, error = self._run_command(['git', 'branch', '--show-current'], cwd=str(repo_path))
                branch_info = branch if success else "unknown"
                
                # Check for uncommitted changes
                success, status, error = self._run_command(['git', 'status', '--porcelain'], cwd=str(repo_path))
                has_changes = success and status.strip()
                status_info = "dirty" if has_changes else "clean"
                
                self.logger.info(f"{repo:<30} EXISTS (branch: {branch_info}, status: {status_info})")
            else:
                self.logger.info(f"{repo:<30} NOT FOUND")

    def install_hooks(self) -> None:
        """Install and activate native Git hooks in all configured local repositories.

        Copies every regular file from the configured hook source directory
        (``hooks_directory``, resolved relative to this script's location) into
        each repository's ``.githooks`` directory, then points that
        repository's local ``core.hooksPath`` at ``.githooks``.
        """
        # Resolve the hook source directory relative to git-tools.py, not the
        # caller's current working directory.
        hooks_source = (self.script_directory / self.hooks_directory).resolve()
        self.logger.info(f"Using hook source directory: {hooks_source}")

        if not hooks_source.exists():
            self.logger.error(f"Hook source directory does not exist: {hooks_source}")
            return
        if not hooks_source.is_dir():
            self.logger.error(f"Hook source path is not a directory: {hooks_source}")
            return

        hook_files = [entry for entry in hooks_source.iterdir() if entry.is_file()]
        if not hook_files:
            self.logger.error(f"Hook source directory contains no hook files: {hooks_source}")
            return

        self.logger.info(f"Starting install-hooks operation for {len(self.repositories)} repositories")
        self.logger.info(f"Checkout directory: {self.checkout_directory}")

        success_count = 0
        skip_count = 0
        error_count = 0

        for repo in self.repositories:
            self.logger.info(f"Processing repository: {repo}")

            if not self._repo_exists(repo):
                self.logger.warning(f"Repository {repo} does not exist or is not a git repository, skipping")
                skip_count += 1
                continue

            repo_path = self._get_repo_path(repo)
            hooks_target = repo_path / '.githooks'

            try:
                hooks_target.mkdir(parents=True, exist_ok=True)

                for hook_file in hook_files:
                    destination = hooks_target / hook_file.name
                    shutil.copyfile(hook_file, destination)
                    # Make hooks executable on POSIX systems; this is a no-op
                    # concept on Windows, which does not use the executable bit.
                    if os.name != 'nt':
                        current_mode = destination.stat().st_mode
                        destination.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            except OSError as error:
                self.logger.error(f"Failed to copy hooks into {repo}: {error}")
                error_count += 1
                continue

            success, output, error = self._run_command(
                ['git', 'config', 'core.hooksPath', '.githooks'], cwd=str(repo_path)
            )
            if not success:
                self.logger.error(f"Failed to set core.hooksPath for {repo}: {error}")
                error_count += 1
                continue

            success, output, error = self._run_command(
                ['git', 'config', '--get', 'core.hooksPath'], cwd=str(repo_path)
            )
            if not success or output.strip() != '.githooks':
                self.logger.error(f"Failed to verify core.hooksPath for {repo} (got: '{output.strip()}')")
                error_count += 1
                continue

            self.logger.info(f"Successfully installed hooks for {repo}")
            success_count += 1

        self.logger.info(
            f"Install-hooks operation completed: {success_count} succeeded, "
            f"{skip_count} skipped, {error_count} errors"
        )


def show_help():
    print("Git Tools")
    print("Manage multiple git repos for a project\n")
    
    print("Commands:")
    print("  clone         Clone all repositories from config")
    print("  update        Update all repositories (switch to main and pull)")
    print("  status        Show status of all repositories")
    print("  install-hooks Install and activate Git hooks in all configured local repositories")

    print("\nExamples:")
    print("  python3 git-tools.py clone")
    print("  python3 git-tools.py update")
    print("  python3 git-tools.py status")
    print("  python3 git-tools.py install-hooks")
    print("  python3 git-tools.py --config work-repos.json clone")
    print("  python3 git-tools.py --config personal-repos.json update")
    print("  python3 git-tools.py --config ado-repositories.json install-hooks")
    print("  python3 git-tools.py --interactive clone")
    print("  python3 git-tools.py --interactive --config azure-repos.json clone")
    
    print("\nOptions:")
    print("  --config         Specify custom config file (default: repositories.json)")
    print("  --interactive    Enable interactive mode for credential prompts")
    print("  -v, --verbose    Enable verbose logging")
    print("  -h, --help       Show this help")


def main():
    # Simple argument parsing
    args = sys.argv[1:]
    
    # Handle help
    if not args or args[0] in ["-h", "--help", "help"]:
        show_help()
        sys.exit(0)
    
    # Handle config file option
    config_file = "repositories.json"
    if "--config" in args:
        config_index = args.index("--config")
        if config_index + 1 < len(args):
            config_file = args[config_index + 1]
            args = args[:config_index] + args[config_index + 2:]
        else:
            print("Error: --config option requires a config file path")
            sys.exit(1)
    
    # Handle verbose flag
    verbose = False
    if "-v" in args or "--verbose" in args:
        verbose = True
        args = [arg for arg in args if arg not in ["-v", "--verbose"]]
    
    # Handle interactive flag
    interactive = False
    if "--interactive" in args:
        interactive = True
        args = [arg for arg in args if arg not in ["--interactive"]]
    
    # Check for valid command
    if not args or args[0] not in ["clone", "update", "status", "install-hooks"]:
        print("Error: Please specify a valid command (clone, update, status, or install-hooks)")
        print("Use --help for more information")
        sys.exit(1)
    
    mode = args[0]
    
    # Set logging level
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Initialize manager with specified config file and interactive mode
    gittools = GitTools(config_file, interactive)
    
    # Execute requested operation
    if mode == "clone":
        gittools.clone_repositories()
    elif mode == "update":
        gittools.update_repositories()
    elif mode == "status":
        gittools.list_repositories()
    elif mode == "install-hooks":
        gittools.install_hooks()


if __name__ == "__main__":
    main()