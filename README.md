# Git Tools

A few tools I've collected over the years to manage projects that have many git repos. Now in a single script form!

## Features

**Clone Mode** - Clone all repositories, skip existing ones  
**Update Mode** - Switch to main branch and pull latest changes  
**Status Mode** - View repository status and health  
**Install Hooks Mode** - Install and activate native Git hooks across all configured local repositories  
**Custom Checkout Directory** - Configure where repositories are cloned  
**Multiple Config Files** - Support different repository configurations  
**Fault Tolerance** - Continues processing even when individual repos fail  

## Quick Start

1. Create `repositories.json`:
```json
{
  "base_url": "https://github.com/steveswinsburg/",
  "checkout_directory": "../my-projects",
  "repositories": [
    "repo1",
    "repo2", 
    "repo3",
    "another-repo",
    "yet-another-repo"
  ]
}
```

2. Run commands:
```bash
python3 git-tools.py clone          # Clone all repos
python3 git-tools.py update         # Update all repos  
python3 git-tools.py status         # Check repo status
python3 git-tools.py install-hooks  # Install and activate Git hooks in all repos
```

## Configuration

### Config File Format

- `base_url` - Base URL for repositories (with or without trailing slash)
- `checkout_directory` - Directory where repositories will be cloned (default: current directory)
- `repositories` - Array of repository names to manage
- `hooks_directory` - *(optional)* Path to the hook set used by `install-hooks`, resolved relative to the
  location of `git-tools.py` (not your current working directory). Defaults to the Jira-style hook set at
  `hooks/git-commit-msg-resources/git-hooks` if not specified.

### Multiple Config Files

You can use different configuration files for different projects or environments:

```bash
# Work repos
python3 git-tools.py -c work-repos.json clone

# Personal repos  
python3 git-tools.py --config personal-repos.json update
```

## Git Hooks (`install-hooks`)

`install-hooks` sets up native Git hooks locally for every repository listed in `repositories.json`
(or whichever config file you pass with `--config`). No Husky, Node.js, or npm is involved — this is plain
Git using its built-in `core.hooksPath` setting.

For every repository in the config file that exists locally and is a Git repository, the command:

1. Creates a `.githooks` directory inside that repository (if it doesn't already exist).
2. Copies every hook file from the selected hook source directory into `<repo>/.githooks`, overwriting any
   older copy of the same hook but leaving unrelated files in `.githooks` untouched.
3. Runs `git config core.hooksPath .githooks` inside that repository, so Git uses those hooks instead of the
   default `.git/hooks` directory.

Repositories that haven't been cloned yet (or aren't Git repositories) are skipped with a warning, and
processing continues with the remaining repositories.

### Selecting a hook set

Two hook sets are included in this repository:

- **Jira-style hook (default)** - `hooks/git-commit-msg-resources/git-hooks` - requires commit messages to
  start with a Jira-style ticket number (e.g. `ABC-123`) or contain `Reviewer: <username>` on `master`. Used
  automatically when `hooks_directory` is not set in the config file.
- **Azure DevOps (ADO) hook** - `hooks/ado-commit-msg-resources/git-hooks` - requires commit messages to
  start with an ADO work-item number, e.g. `#46652 Add commit-message validation`. Automatically generated
  `Merge`, `Merged PR`, `Revert "..."`, `fixup!` and `squash!` messages are exempt. This hook validates
  format only - it does not query Azure DevOps or confirm that the work item actually exists.

Select a hook set with the optional `hooks_directory` property:

```json
{
  "base_url": "https://example/",
  "checkout_directory": "../dev",
  "hooks_directory": "hooks/ado-commit-msg-resources/git-hooks",
  "repositories": [
    "repo-one",
    "repo-two"
  ]
}
```

Then run:

```bash
python3 git-tools.py --config ado-repositories.json install-hooks
```

### Things to know

- **No extra steps needed per repository.** Once `install-hooks` completes successfully for a repository,
  that repository's hooks are active immediately - there is nothing else to run inside it.
- **Run it on every machine.** `core.hooksPath` is stored in each repository's local `.git/config`, which is
  never pushed to the remote. Every developer needs to run `install-hooks` themselves after cloning.
- **Re-run `install-hooks` when:**
  - you clone a new repository that's been added to `repositories.json`,
  - the hook files themselves are updated, or
  - `repositories.json` changes (e.g. a different `hooks_directory`).
- **This is not server-side enforcement.** Local hooks can always be bypassed with `git commit --no-verify`.
  For mandatory enforcement, pair this with an Azure DevOps pipeline or pull-request validation build policy.

## Options

- `-c, --config` - Specify custom config file (default: repositories.json)
- `-v, --verbose` - Verbose logging
- `-h, --help` - Show all options

## Examples

```bash
# Basic usage with default config
python3 git-tools.py clone
python3 git-tools.py update
python3 git-tools.py status
python3 git-tools.py install-hooks

# Using custom config files
python3 git-tools.py -c work-repositories.json clone
python3 git-tools.py --config personal-repositories.json update
python3 git-tools.py --config ado-repositories.json install-hooks

# Verbose output with custom config
python3 git-tools.py -v --config repositories.json status
```
