# Arches Containers

> We are trialing the use of DeepWiki for developers to deepdive the code base (default branch only) [![Ask DeepWiki about the default branch](https://deepwiki.com/badge.svg)](https://deepwiki.com/HistoricEngland/arches-containers)

## Overview

Arches Containers is a developer CLI tool to create and manage containerized Arches development environments. See [Arches](https://github.com/archesproject/arches) project for information related to the framework.

It is not an official Arches Project tool, but a community project to help developers get started with Arches development.

It provides commands to create and manage arches-container projects, which contain the necessary configuration files to run Arches in a containerized environment for development, complete with required minimum dependencies and services.

> ⚠️ **It is not yet configured to build an image to be deployed to a hosted environment. The ability to create a basic deployable image is in the Roadmap.**

These arches-container projects can be shared with others or stored in a version control system. They can be exported to a repository folder and imported back into the workspace.

It can also be used to generate VSCode debug configurations to allow debugging code inside the containers.

## Requirements

- **Python 3.9 or later**, with `pip` to install Arches Containers.
- **Git**, with the `git` command available on your `PATH` so Arches Containers can clone and manage repositories.
- **Docker with Docker Compose**, or a compatible alternative that provides the `docker` and `docker compose` commands. The container engine must be running when you use `act up`.

> ℹ️ - Some dependencies require the use of amd64 images, so if you are running Apple Silicon or other arm based devices you will need to ensure that you have enabled x86 support in your container engine.
> 
> Apple Silicon user may also wish to set the default platform environment variable as amd64 using `export DOCKER_DEFAULT_PLATFORM=linux/amd64` or adding it to your default .bashrc or .zshrc file (see [Docker documentation](https://docs.docker.com/reference/cli/docker/#environment-variables)).

## Installation

Throughout the documentation, the concept of a **_workspace_** is mentioned. This is the root working directory where the Arches projects and core repos sit.

It is recommended that you use a virtual environment within the workspace. The following instructions assume you are in the workspace directory.

```sh
cd /path/to/workspace
python -m venv env
source env/bin/activate  # On Windows use `env\Scripts\activate`

```

> See the [Arches documentation](https://arches.readthedocs.io/en/stable/installing/installation/) for more information.

### From PyPI

1. Install the package:

    ```sh
    pip install arches-containers
    ```

## Usage

Use the `arches-containers` or shorthand `act` command to manage arches-container projects.

The following examples use the `act` command. Replace `act` with `arches-containers` if you prefer to use the full command.

> ⚠️ **arches-containers** will create a `.arches_containers` folder in the workspace directory to store project configurations. It will look for this up the file tree when running commands. Should there be another `.arches_containers` folder in the workspace directory, the CLI may not work as expected.

```sh
cd /path/to/workspace
act [OPTIONS] COMMAND [ARGS]...
```

> Note: The command is aliased as `act` for convenience (**a**rches-**c**ontainer **t**ool).

### Quick start

1. Create a new project:

    This creates the arches-container project configuration and sets it as the active project.

    Run without arguments to use the interactive prompts:

    ```sh
    act create
    ```

    Or pass arguments directly:

    ```sh
    act create -p my_project -v 8.1 --activate
    ```

1. Start the project:

    This sets up the Arches repo, runs initialisation if needed, then starts the containers and the Arches development server.

    ```sh
    act up
    ```

1. Open a browser and navigate to `http://localhost:8002` once setup and webpack builds are complete.

### Create a Project

Steps to create a new container project.

Run without arguments to use the interactive prompts — you will be asked to type a project name and then select an Arches version from the available templates:

```sh
cd /path/to/workspace
act create
```

Or pass all arguments directly:

```sh
cd /path/to/workspace
act create -p <project_name> -v <version> [-r <repo_name>] [-o <organization>] [--activate]
```

- `-p`, `--project_name`: The name of the project. This value will be slugified to lowercase with underscore separators and must be a valid Python identifier starting with a letter (a-z). If omitted, you will be prompted to enter one.
- `-v`, `--version`, `--ver`: The Arches version the project will be using (major.minor format). If omitted, you will be presented with a list of available versions sourced from the bundled templates, sorted newest-first. Legacy templates are selectable and labelled as unsupported. Versions without a bundled template cannot be used to create a project.
- `-r`, `--repo_name`: The name of the local repository folder to create for the project. v7.6 and higher only.
- `-o`, `--organization`: The GitHub organization of the Arches repo (default: archesproject).
- `--activate`: Activate the project after creation. If it is the first project then it will be activated by default.

### Managing Projects

The following commands are available for managing projects:

#### Start a Project

```sh
cd /path/to/workspace
act up [-p <project_name>] [-b] [-vb] [--app | --dep]
```

- `-p`, `--project_name`: The name of the project. If excluded, the active project will be used.
- `-b`, `--build`: Rebuild containers when composing up.
- `-vb`, `--verbose`: Print verbose output during the compose processes.
- `--app`: Only operate on application containers (docker-compose.yml). Mutually exclusive with --dep.
- `--dep`: Only operate on dependency containers (docker-compose-dependencies.yml). Mutually exclusive with --app.

#### Stop a Project

```sh
cd /path/to/workspace
act down [-p <project_name>] [-vb] [--app | --dep]
```

- `-p`, `--project_name`: The name of the project. If excluded, the active project will be used.
- `-vb`, `--verbose`: Print verbose output during the compose processes.
- `--app`: Only operate on application containers (docker-compose.yml). Mutually exclusive with --dep.
- `--dep`: Only operate on dependency containers (docker-compose-dependencies.yml). Mutually exclusive with --app.

#### Restart a Project

Restarts the project containers by stopping and then starting them. Useful for applying changes such as new dependencies or forcing a rebuild. Always operates on the active project.

> ℹ️ The restart command will fail if the active project's containers are not currently running. Use `act up` to start the project first.

```sh
cd /path/to/workspace
act restart [-b] [-vb] [--app | --dep]
```

- `-b`, `--build`: Rebuild containers when composing up (after stopping them).
- `-vb`, `--verbose`: Print verbose output during the compose processes.
- `--app`: Only operate on application containers (docker-compose.yml). Mutually exclusive with `--dep`.
- `--dep`: Only operate on dependency containers (docker-compose-dependencies.yml). Mutually exclusive with `--app`.

**Examples:**

Restart and force rebuild:

```sh
act restart -b
```

Restart with verbose output:

```sh
act restart -b -vb
```

Restart only application containers:

```sh
act restart --app
```

Restart only dependency containers with rebuild:

```sh
act restart --dep -b
```

#### Activate a Project

Run without `-p` to choose from an interactive list of available projects (the currently active project is labelled):

```sh
cd /path/to/workspace
act activate
```

Or pass the project name directly:

```sh
cd /path/to/workspace
act activate -p <project_name> [-vb]
```

- `-p`, `--project_name`: The name of the project to activate. If omitted, an interactive selector is shown.
- `-vb`, `--verbose`: Print verbose output during the compose processes.

> ℹ️ Activating a different project will fail if the current active project's containers are running. Use `act down` to stop them first.

### List Projects

Steps to list all container projects.

```sh
cd /path/to/workspace
act list
```

### Delete a Project

Run without `-p` to choose from an interactive list of available projects (the currently active project is labelled). You will be asked to confirm before the project is deleted:

```sh
cd /path/to/workspace
act delete
```

Or pass the project name directly:

```sh
cd /path/to/workspace
act delete [-p <project_name>]
```

- `-p`, `--project_name`: The name of the project to delete. If omitted, an interactive selector is shown.

### Generate Debug Config

Steps to generate a VSCode launch.json configuration for the workspace.

```sh
cd /path/to/workspace
act generate-debug-config
```

### Check System Readiness

Before running your projects, use the `check` command to validate that your system is properly configured and ready. This command performs a comprehensive pre-flight check that helps identify and resolve common setup issues.

The check command validates three areas:

1. **Dependencies**: Verifies that required tools are installed and configured
   - Git
   - Docker and Docker daemon
   - Docker Compose
    - Disk space (warns if < 5GB available)

2. **Workspace**: Ensures your workspace is properly configured
    - Detects all `.arches_containers` workspaces from the current directory up to your home directory
    - Identifies the active workspace and labels discovered workspaces in the output
    - Warns if multiple workspaces exist
    - Warns if the active workspace is outside the current directory path

3. **Configuration**: Validates project configurations
   - Ensures each project's `config.json` exists
   - Detects missing or mismatched repository directories (including backward-compatible checks)
   - Fails when `config.json` `project_name` does not match the workspace project key
   - Checks host port availability using both `config.json` port values and `.arches_containers/<project>/docker-compose*.yml` mappings
   - Warns about invalid project hash format
   - Warns about old Arches versions (< 7.6)

#### Run All Checks

Run all three checks together (default behavior):

```sh
cd /path/to/workspace
act check
```

#### Run Specific Checks

Check only dependencies:

```sh
act check --dependencies
```

Check only workspace:

```sh
act check --workspace
```

Check only project configuration:

```sh
act check --configuration
```

Check a specific project's configuration:

```sh
act check --configuration --project <project_name>
```

Short form:

```sh
act check --configuration -p <project_name>
```

#### Output and Exit Codes

The check command provides detailed feedback:

- ✅ **Green checkmark** = Check passed
- ⚠️ **Warning symbol** = Warning (e.g., old version, port in use)
- ❌ **Red X** = Critical issue requiring attention

Configuration details include explicit finding tags:

- `[FAIL]` for failures
- `[WARN]` for warnings

When failures are present, remediation is shown for failed checks only.

Exit codes:

- `0` = All checks passed
- `1` = One or more checks failed
- `2` = No failures, but one or more checks returned warnings

You can use exit codes in scripts for conditional logic:

```sh
act check
if [ $? -eq 0 ]; then
  act up
else
  echo "Please fix the issues reported by 'act check' before running 'act up'"
fi
```

#### Troubleshooting Common Issues

**Docker not installed or daemon not running**

The check will suggest visiting https://www.docker.com/products/docker-desktop and installing Docker Desktop for your OS.

**Port already in use**

If ports 8000, 8001, or 8002 are already in use, the check will report this. Either:
- Stop the service using that port: `lsof -i :PORT` to find the process
- Configure your project to use different ports

**Multiple workspaces detected**

If you have `.arches_containers` folders in multiple locations (e.g., home directory and project directory), the check will warn you. The active workspace is the one closest to your current directory. To consolidate:
- Delete unnecessary `.arches_containers` folders: `rm -rf ~/.arches_containers` (if it's a stray workspace)
- Or move projects to a single workspace

**Old Arches version**

If your project uses Arches < 7.6, the check will warn you. Consider:
- Creating a new project with a supported version: `act create`
- Upgrading your Arches installation

**Repository directory not found**

The configuration check validates that your project's repository directory exists in the workspace. For backward compatibility with older projects:

- **Older projects** (configs without `project_repo_directory` field): The check looks for a folder matching the `project_name`, including hyphen/underscore variants (e.g., `my_project` will match `my-project`)
- **Newer projects** (configs with explicit `project_repo_directory`): The check looks for the exact directory specified in the config

If you see warnings about repository directory naming:
- The check found your repo folder but it doesn't match the config's expected name
- **Option 1** (Recommended): Rename your repo folder to match the config expectation: `mv old-name expected-name`
- **Option 2**: Update your config to match the current repo folder name by editing `.arches_containers/<project_name>/config.json` and changing the `project_repo_directory` value

If the check fails because the repository isn't found:
- Clone the repository to your workspace: `git clone <repo-url> <expected-directory-name>`
- Or recreate the project from source: `act delete <project_name>` and then `act up --app <project_name>`

### Export a Project

The user can export an arches-container project to a repository folder. This is useful when the user wants to share the project with others or store it in a version control system. The export command will create a folder called `.ac_<project_name>` in the repository folder and copy the necessary files to it.

The docker compose files in the exported arches-container project will need to be run manually as the command only accesses those in the `.arches-containers` folder.

Run without `-p` to choose from an interactive list of available projects:

```sh
cd /path/to/workspace
act export
```

Or pass arguments directly:

```sh
cd /path/to/workspace
act export [-p <project_name>] [-r <repo_path>] [--keep-repo-hash] [--yes|--no]
```

- `-p`, `--project_name`: The name of the project to export. If omitted, an interactive selector is shown.
- `-r`, `--repo_path`: The path to the repository folder if different to the default.
- `--keep-repo-hash`: Keep the hash from an existing `.ac_<project_name>` config in the target repository.
- `--yes`: Answer yes to all export prompts (non-interactive mode).
- `--no`: Answer no to all export prompts (non-interactive mode).

If `--keep-repo-hash` is not passed and the target `.ac_<project_name>` already has a hash in `config.json`, the CLI prompts whether to keep that hash so teammates can import updates without creating new Docker objects.

### Import a Project

The user can import an arches-container project from a repository folder. This is useful when the user wants to use a project that has been shared with them or stored in a version control system.

Run without `-p` to discover importable projects automatically. The CLI scans the workspace for `.ac_*/config.json` files at any depth and presents a list to choose from. Where the same project name exists in multiple locations, the relative path is shown to disambiguate:

```sh
cd /path/to/workspace
act import
```

Or pass arguments directly:

```sh
act import [-p <project_name>] [-r <repo_path>] [--new-hash | --hash <abc12>] [--yes|--no]
```

- `-p`, `--project_name`: The project name or its hyphenated equivalent. Without `--repo_path`, a unique repository folder name is also accepted. If omitted, importable projects are discovered interactively.
- `-r`, `--repo_path`: Explicitly select the repository folder, bypassing discovery when `-p` is also provided.
- `--new-hash`: Generate a new hash for the imported project.
- `--hash`: Set an explicit 5-character lowercase hexadecimal hash for the imported project.
- `--yes`: Answer yes to all import prompts (non-interactive mode).
- `--no`: Answer no to all import prompts (non-interactive mode).

The repository folder does not need to match the project name. For example, `act import -p my_project` can discover `my-project/.ac_my_project/config.json`, including in nested folders. If multiple repositories export the same project name, pass `--repo_path` to select one. Timestamped export backups are excluded from discovery.

Named imports try the exact project name first, then its snake-case equivalent, then the actual repository folder name. For example, `act import -p mariner-proj` resolves to the project in `mariner-proj/.ac_mariner_proj/config.json` and imports it as `mariner_proj`. The resolved name and path are shown before importing. Resolution uses exported configs and filesystem paths, so older configs do not need a `project_repo_directory` attribute.

If a value matches multiple exports, the CLI lists their project names and paths and requires an explicit project name and `--repo_path`. If no matching config is found, it reports the problem and suggests similar project names where available. Suggestions are never imported automatically, even with `--yes`.

If neither `--new-hash` nor `--hash` is passed, the CLI prompts whether to generate a new hash. This helps avoid accidental collisions with another running environment using the same Docker resource names.

**example:**

Given the following directory structure:

```text
workspace
├── project1
│   ├── .ac_project1
│   └── ...
└── a_different_repo
    ├── .ac_project2
    └── ...
```

To import `project1`:

```sh
cd /path/to/workspace
act import -p project1
```

To import `project2`:

```sh
cd /path/to/workspace
act import -p project2 -r ./a_different_repo
```

### Rehash a Project

Rehash updates the active project hash (or a named project hash) and rewrites hash references in project files.

```sh
act rehash [-p <project_name>] [--hash <abc12>]
```

- `-p`, `--project_name`: The project to rehash. Defaults to the active project.
- `--hash`: Set an explicit 5-character lowercase hexadecimal hash. If omitted, a new hash is generated.

`rehash` checks for running containers and aborts if any are running to avoid orphaning Docker resources.

### Check Container Status

Steps to check container status of the active project.

```sh
cd /path/to/workspace
act status
```

### Open a Shell in a Container

Opens an interactive bash shell inside a project container. Defaults to the main application container.

```sh
cd /path/to/workspace
act shell [-p <project_name>] [-c <container_name>] [--exec "<command>"]
```

- `-p`, `--project_name`: The name of the project. If excluded, the active project will be used.
- `-c`, `--container`: The name of the container to open a shell in. Defaults to the main application container.
- `--exec`: A command to run in the container non-interactively instead of opening a shell. Useful for scripting. Value should be between quotes.

**Examples:**

Open an interactive shell in the default container:

```sh
act shell
```

Open a shell in a specific container:

```sh
act shell -c my-project-db
```

Run a one-off command non-interactively (exit code is propagated):

```sh
act shell --exec "python manage.py show_graphs"
```

### View Container Logs

Shows logs for a project container. Defaults to the main application container.

```sh
cd /path/to/workspace
act logs [-p <project_name>] [-c <container_name>] [-f]
```

- `-p`, `--project_name`: The name of the project. If excluded, the active project will be used.
- `-c`, `--container`: The name of the container to show logs for. Defaults to the main application container.
- `-f`, `--follow`: Follow the log output (like `docker logs -f`). Press Ctrl+C to stop.

**Examples:**

View logs of the default container:

```sh
act logs
```

Follow logs in real time:

```sh
act logs -f
```

View logs of a specific container:

```sh
act logs -c my-project-db
```

### Quickly open the application in a browser

Steps to open the application in a browser.

```sh
cd /path/to/workspace
act view
```

## Configuration of the Project

The project is stored in a directory called `<workspace_path>/.arches-containers/<project_name>` (the **project path**)and is compromised of a config file and a variety of files used with docker compose to stand up and environment.

The project configuration file `config.json` is used to store default values for the CLI commands when the project is activated.

**example:**

```json
{
  "project_name": "arches_her_project",
  "project_name_url_safe": "archesherproject",
  "project_repo_directory": "arches-her-project",
    "arches_version": "8.1",
    "arches_repo_organization": "archesproject",
    "arches_repo_branch": "stable/8.1.0"
}
```

The `project_repo_directory` stores the name of the local repository folder for the project and supports hyphenated (kebab-case) directory names for Arches v7.6+.

When in the project directory, there are two files that you may want to configure:

- `<project path>/docker/env_file.env`: This file contains environment variables that are used by the docker-compose files. You can add or remove variables as needed.
- `<project path>/docker/settings_local.py`: This file is copied into the arches project when the container is started. If you need to set specific development environment settings, do it here. Note that if you change the settings_local.py file copied to the your arches project directory, it will be overwritten when the container is next stopped/started/restarted, so you should always change it in the `<project path>/docker/settings_local.py` file.

   > ROADMAP - We'll look to provide a way to manage settings_local.py synchronisation in the future as part of the `up` and `down` commands.

## Testing

The project uses [pytest](https://docs.pytest.org/en/latest/) for testing. To run the tests, use the following command:

```sh
cd /path/to/arches-containers
pytest
```

## Publishing

Publishing to PyPI and TestPyPI is handled by GitHub Actions triggered on a release (to PyPI) or a merge into the `testpypi` branch (to TestPyPI).

### Version Numbering

Ensure the version number is updated in both pyproject.toml and the `arches_containers/__init__.py` file before triggering either action:

- **For PyPI releases** (triggered by GitHub release):
  - Final release: `1.2.0`
  - Release candidate: `1.2.0rc1`

- **For TestPyPI releases** (triggered by merge to `testpypi` branch):
  - Development release: `1.2.0.dev1`
  - Alpha release: `1.2.0a1`
  - Beta release: `1.2.0b1`

### Development Status Classifier

Also update the Development Status classifier in pyproject.toml to match your release type:

- **For PyPI releases**:
  
  ```text
  "Development Status :: 5 - Production/Stable"  # For final releases
  "Development Status :: 4 - Beta"               # For release candidates
  ```

- **For TestPyPI releases**:
  
  ```text
  "Development Status :: 3 - Alpha"              # For alpha/development releases
  "Development Status :: 4 - Beta"               # For beta releases
  ```

This ensures that both the version number and the development status accurately reflect the maturity of your release.

## Contributing

Guidelines for contributing to the project are still being decided. Please check back later for more information.

The key principles are:

- It is designed to onboard new developers to the Arches project so the commands should be easy to understand and use.
- Keep the the functionality as simple as possible.
- Advanced functionality should not be a requirement for the majority of users.

While we work out the contribution guyideline, the following steps can be followed:

1. Fork the repository and create your branch from the deafult branch (`dev/a.b.x`).
2. Raise a ticket with details of the enhancement or bug being fixed.
3. Write or update tests as necessary. Please ensure that all tests pass before submitting a pull request.
4. Submit a pull request with a clear description of the changes.

## License

This project is licensed under the GNU AFFERO GENERAL PUBLIC LICENSE Version 3.
