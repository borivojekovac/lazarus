# ORISON Backdoor Terminal

## Setup

Python 3.10 or newer is required.

```bash
python -m venv .venv
pip install -r requirements.txt
```

On Windows PowerShell, activate the environment with:

```powershell
.\.venv\Scripts\Activate.ps1
```

On macOS or Linux:

```bash
. .venv/bin/activate
```

## Usage

Mission Control gives each team its own signal values. Configure them before contacting Lazarus Gate:

PowerShell:

```powershell
$env:DEAD_ORBIT_TEAM="<your-team-id>"
$env:DEAD_ORBIT_TEAM_PASSWORD="<your-team-password>"
```

Bash or zsh:

```bash
export DEAD_ORBIT_TEAM="<your-team-id>"
export DEAD_ORBIT_TEAM_PASSWORD="<your-team-password>"
```

```bash
python terminal.py login --base-url <url> --username <user>
python terminal.py logs
python terminal.py contract
python terminal.py logout
```

`login` asks for the seal phrase without echoing it to the terminal. You can set `ORISON_BASE_URL` instead of passing `--base-url` each time.

Successful sessions are stored locally in `.orison_session.json`. The file contains the current base URL, the returned session token, the role name, the team id, a login timestamp, and the latest contract snapshot returned by Lazarus Gate. It does not store the team password.

`logs` uses the cached session. `contract` prints the cached snapshot as formatted JSON. `logout` deletes the local session file.
