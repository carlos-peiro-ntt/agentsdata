# Setup and Workshop Preparation

[← Back to README](../../README.md#part-2--build-your-own-mcp-server)

## Requirements

Complete this guide on your own **before the course**. It only installs tools and prepares an empty project folder; the exercise is done together during the live session.

You need:

- Internet access;
- permission to install applications;
- a GitHub account;
- access to GitHub Copilot, or a ChatGPT account with access to Codex if you follow the Codex path.

No token or account is needed for the weather API used in the exercise.

> [!IMPORTANT]
> Do not clone, fork, or download the workshop repository. You only need the setup script.

## Run the setup

Download the script for your system from your browser:

| System | Setup script |
| --- | --- |
| macOS, Linux, or WSL | [setup.sh](https://github.com/carlos-peiro-ntt/agentsdata/releases/latest/download/setup.sh) |
| Windows | [setup.ps1](https://github.com/carlos-peiro-ntt/agentsdata/releases/latest/download/setup.ps1) |

Always run it with `--part 2` (`-Part 2` on Windows):

```bash
# macOS or Linux
bash ~/Downloads/setup.sh --part 2

# WSL (the browser saves files to the Windows Downloads folder)
bash /mnt/c/Users/<windows-user>/Downloads/setup.sh --part 2
```

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$HOME\Downloads\setup.ps1" -Part 2
```

The script ends with an OK/FAIL summary and exits with an error if any check fails. Close and reopen the terminal after a first install. Codex is optional: it is reported as `WARN` instead of `FAIL` when absent.

## What the script prepares

System prerequisites, installed only if missing (an existing Node.js is never replaced):

- VS Code and the GitHub Copilot extension; Codex is optional;
- Node.js `22.20.0` or newer and npm;
- Git;
- `uv` with Python `3.12`.

In the project folder `~/agentsdata-workshop-part2` (Windows: `$HOME\agentsdata-workshop-part2`):

- `pyproject.toml` and `uv.lock`: the pinned Python dependencies of the MCP server (FastMCP, `httpx`, `truststore`);
- `.venv`: the Python virtual environment created from them with `uv sync`;
- `package.json`, `package-lock.json`, and `node_modules`: the pinned MCP Inspector.

You never activate `.venv`: `uv run`, executed from the project folder, always uses it.

## Verify the setup

To verify an existing installation without changing it:

```bash
bash ~/Downloads/setup.sh --part 2 --check
```

```powershell
powershell -ExecutionPolicy Bypass -File "$HOME\Downloads\setup.ps1" -Part 2 -Check
```

Every check must be `OK`, in particular `fastmcp (.venv)` and `mcp-inspector (local)`. To use another folder, add `--project-dir <path>` (`-ProjectDir <path>`).

## Sign in and open the project

Open VS Code and sign in to the agent you will use:

- GitHub Copilot: open chat and send a test message;
- Codex: open the Codex panel, sign in with ChatGPT, and send a test message.

Open the project folder created by the script:

```bash
code ~/agentsdata-workshop-part2
```

```powershell
code "$HOME\agentsdata-workshop-part2"
```

## Troubleshooting

### `fastmcp (.venv)` fails

Rerun the setup without `--check`; it recreates `.venv` from `uv.lock`. If it still fails, check that `uv` works and can download Python packages:

```bash
cd ~/agentsdata-workshop-part2
uv sync --frozen --python 3.12
uv run python -c "import fastmcp; print(fastmcp.__version__)"
```

### `CERTIFICATE_VERIFY_FAILED` when downloading packages

Your network inspects HTTPS traffic. Tell `uv` to trust the operating system certificates and rerun the setup:

```bash
export UV_SYSTEM_CERTS=1
```

```powershell
$env:UV_SYSTEM_CERTS = '1'
```

### Windows: npm is blocked in PowerShell

If PowerShell says an npm shim cannot be loaded because scripts are disabled, use the `.cmd` shim explicitly:

```powershell
npm.cmd exec -- mcp-inspector --version
```

Use `npm.cmd` instead of `npm` in every exercise command.

### Windows: uv is not found

Close and reopen the terminal, or load the uv path in the current session:

```powershell
$env:Path = "$HOME\.local\bin;$env:Path"
uv --version
```

If the command still fails, fully restart VS Code and rerun the setup script.

> [!WARNING]
> **Stop here.** Your preparation is complete. Do not start the exercise in advance: it is done step by step during the live course.

---

Continue with [Exercise 1 — Build Your Own MCP Server](exercise-01-weather-mcp.md) only when the course starts.
