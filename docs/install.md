# Installing Ansible with uv

## Overview

This guide installs Ansible for a regular user on a fresh machine with no root access needed. uv puts Ansible in its own isolated Python environment, with the Python libraries this project's playbooks need.

| Component | Location |
| --- | --- |
| uv binaries (`uv`, `uvx`) | `~/.local/bin` |
| Ansible environment | `~/.local/share/uv/tools/ansible-core` |
| Ansible commands (`ansible`, `ansible-playbook`, …) | `~/.local/bin` |
| Project Python dependencies | `requirements-controller.txt` at the root of the Ansible repository |

Filters and lookups (such as `ansible.utils.ipaddr`) run on the control node, inside the uv environment's Python. Their libraries must be installed there, not on the managed hosts. Otherwise playbooks fail with:

```text
The filter plugin 'ansible.utils.ipaddr' failed: Failed to import the required Python library (netaddr)
```

The only project-specific dependency today is `netaddr`.

## Supported platforms

This procedure is written and tested for Debian 13 and later. It should work on any Linux distribution with `curl` and a POSIX shell.

> **Windows: not supported.** As of today, installing Ansible with uv on Windows does not work. Ansible cannot run as a control node on native Windows. On a Windows workstation, use WSL with a Debian distribution and follow this guide inside it.

## Step 1: Install uv

uv is installed per user with Astral's official installer. Debian 13 does not ship the uv command-line tool as a package.

1. Install `curl` if it is missing (the only step that needs root):

```bash
sudo apt install curl
```

2. Run the installer as the user who will run Ansible, not as root:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

The installer puts `uv` and `uvx` in `~/.local/bin` and adds that directory to the shell profile. To read the script before running it, download it first with `curl -LsSf https://astral.sh/uv/install.sh -o uv-install.sh`.

3. Reload the shell so the new `PATH` is picked up:

```bash
exec "$SHELL" -l
```

4. Check that uv works:

```bash
uv --version
```

If the command is not found, run `uv tool update-shell` with its full path (`~/.local/bin/uv tool update-shell`), then reload the shell again.

## Step 2: Install Ansible and the project dependencies

Ansible is installed from `ansible-core`, with the `ansible` package (community collections) and the project's libraries added to the same environment. All of them are listed in one file kept in the repository.

1. Make sure the repository contains `requirements-controller.txt` at its root, with this content:

```text
# Python dependencies for the Ansible control node (uv tool environment).
# Install or refresh from the repository root with:
#   uv tool install --force ansible-core --with-requirements requirements-controller.txt

# Community collections bundle (ansible.utils, community.general, ...)
ansible

# Required by the ansible.utils.ipaddr / ipv4 / ipv6 filters
netaddr
```

2. From the repository root, install Ansible with this file:

```bash
uv tool install --force ansible-core --with-requirements requirements-controller.txt
```

`--force` replaces any existing environment, so the same command works for a first install and a reinstall.

**Never pass `--with <package>` alone.** `uv tool install` replaces the whole dependency list with the one given on the command line. A partial `--with` would silently remove `ansible` or `netaddr`. Always install from the file.

## Step 3: Verify the installation

Run these checks after every install or reinstall.

```bash
# 1. The ansible commands come from uv
command -v ansible-playbook        # expected: ~/.local/bin/ansible-playbook
ansible --version | grep -E 'core|python version'

# 2. uv recorded every dependency (ansible-core, ansible, netaddr)
cat ~/.local/share/uv/tools/ansible-core/uv-receipt.toml

# 3. netaddr can be imported by Ansible's interpreter
~/.local/share/uv/tools/ansible-core/bin/python -c 'import netaddr; print(netaddr.__version__)'
```

Functional test of the filter, with no inventory needed:

```bash
ansible localhost -m ansible.builtin.debug \
    -a "msg={{ '10.3.128.0/28' | ansible.utils.ipaddr('1') }}"
```

The expected output contains `10.3.128.1/28`.

## Maintenance

| Task | Command | Notes |
| --- | --- | --- |
| Add a Python dependency | Edit `requirements-controller.txt`, then rerun the Step 2 command | Add a comment naming the plugin that needs it, and commit the file |
| Upgrade Ansible and its dependencies | `uv tool upgrade ansible-core` | Keeps the dependencies recorded in `uv-receipt.toml` |
| Rebuild the environment (new Python, broken install) | Rerun the Step 2 command | `--force` recreates the environment from scratch |
| Upgrade uv itself | `uv self update` | Only for uv installed with the official installer |
| Uninstall Ansible | `uv tool uninstall ansible-core` | Removes the environment and the commands in `~/.local/bin` |

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `Failed to import the required Python library (X)` on a filter or lookup | Library missing from the uv environment on the control node | Add it to `requirements-controller.txt`, rerun the Step 2 command |
| Same error, but on a **module** running on a managed host | Library missing on the managed host | Install the matching `python3-X` Debian package on that host with an Ansible task |
| `couldn't resolve module/action 'ansible.utils...'` | `ansible` package removed by a partial `--with` | Rerun the Step 2 command |
| `ansible --version` shows `/usr/bin/python3` | An apt-installed Ansible comes first in `PATH` | `sudo apt purge ansible ansible-core`, then check `command -v ansible` |
| `uv: command not found` or `ansible: command not found` | `~/.local/bin` is not in `PATH` | `~/.local/bin/uv tool update-shell`, then reload the shell |

Do not set `ansible_python_interpreter` for `localhost` to the system Python: tasks delegated to the control node would then run outside the uv environment.
