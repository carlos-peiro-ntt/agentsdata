# Workshop Setup — Maintainer Guide

Internal notes for maintaining the setup scripts and the pinned tool versions. Participants never read this file; they only download the release assets.

## How the setup works

The scripts take `--part 1|2` (`-Part` on Windows). Part 1 is the default and uses `~/agentsdata-workshop`; Part 2 uses `~/agentsdata-workshop-part2`. Both install the same system prerequisites; they differ only in the manifests they download from the release and the checks they run. Part 2 manifests are published with a `part2-` prefix (`part2-package.json`, `part2-package-lock.json`, `part2-pyproject.toml`, `part2-uv.lock`) because the release has a single flat list of assets.

Participants download `setup.sh` / `setup.ps1` from the GitHub release. Each script:

1. installs missing system tools (VS Code, Node.js, Git, uv) without replacing existing ones;
2. downloads `package.json` and `package-lock.json` from the release named in `WORKSHOP_RELEASE` (`setup.sh`) / `$WorkshopRelease` (`setup.ps1`);
3. runs `npm ci` in the participant's project folder (`~/agentsdata-workshop`), creating a local `node_modules` with exactly the locked versions;
4. verifies everything and prints an OK / WARN / FAIL summary. GitHub Copilot is required; the Codex extension is optional and only reported as `WARN` when missing.

`node_modules` is never committed or published. Each participant generates it from the lockfile, so every machine gets identical versions.

Each release is immutable in practice: a script downloaded from `workshop-v1` always installs the `workshop-v1` dependencies, even after a newer release exists.

## Pinned versions

| What | Where it is pinned |
| --- | --- |
| OpenSpec, skills CLI (Part 1) | `scripts/workshop-package/package.json` + `package-lock.json` |
| MCP Inspector (Part 2) | `scripts/workshop-package-part2/package.json` + `package-lock.json`; `INSPECTOR_VERSION`/`$InspectorVersion` in both scripts. Inspector 2.14 and later require Node.js 22.23.4+, above the minimum below, so stay on 2.13.x unless the minimum is raised |
| FastMCP, httpx, truststore (Part 2) | `scripts/workshop-package-part2/pyproject.toml` + `uv.lock`; copy both to `part-2/`; `FASTMCP_VERSION`/`$FastmcpVersion` in both scripts |
| Minimum Node.js | `engines.node` in `package.json`; `MIN_NODE_MAJOR`/`MIN_NODE_MINOR` in `setup.sh`; `$MinNodeMajor`/`$MinNodeMinor` in `setup.ps1` |
| Python, mcp-atlassian | `PYTHON_VERSION`/`MCP_ATLASSIAN_VERSION` in `setup.sh`; `$PythonVersion`/`$McpAtlassianVersion` in `setup.ps1`; also hard-coded in `docs/part-1/exercise-03-skills-mcp-instructions.md`, `docs/part-1/setup.md`, and `part-1/.mcp.json` |
| Release that scripts download from | `WORKSHOP_RELEASE` in `setup.sh`; `$WorkshopRelease` in `setup.ps1` |

Node.js is a minimum, not an exact version. Keep it equal to the highest `engines.node` required by the pinned packages; raising it further makes the setup fail for participants whose valid Node.js installation is older, because the scripts never upgrade an existing Node.js.

## Updating to new versions

1. Check the latest versions and their Node.js requirement:

   ```bash
   npm view @fission-ai/openspec version engines
   npm view skills version engines
   ```

2. Update the versions (and `engines.node` if it changed) in `scripts/workshop-package/package.json`.
3. Regenerate the lockfile and verify a clean install:

   ```bash
   cd scripts/workshop-package
   npm install --package-lock-only --registry=https://registry.npmjs.org/
   npm ci && npm exec -- openspec --version && npm ls --depth=0
   rm -rf node_modules
   cd ../workshop-package-part2
   npm install --package-lock-only --registry=https://registry.npmjs.org/
   UV_DEFAULT_INDEX=https://pypi.org/simple uv lock --python 3.12
   npm ci && npm exec -- mcp-inspector --version
   uv sync --frozen --python 3.12
   rm -rf node_modules .venv
   cp pyproject.toml uv.lock ../../part-2/
   ```

   Always pass the public registries: a corporate registry would end up in the lockfiles.

4. If the Node.js minimum changed, update it in both scripts.
5. If `mcp-atlassian` or Python changed, update every location listed in the table above.
6. Set `WORKSHOP_RELEASE` / `$WorkshopRelease` in both scripts to the new release tag, for example `workshop-v2`.
7. For a new OpenSpec major version, rerun Exercises 4 and 5 and update the documented commands (for example `openspec init --tools`, `openspec config profile`).
8. Commit through a pull request and merge to `main`.
9. Create the release from `main` with all assets:

   ```bash
   gh release create workshop-v2 \
     scripts/setup.sh scripts/setup.ps1 scripts/setup-secrets.sh scripts/setup-secrets.ps1 \
     scripts/workshop-package/package.json scripts/workshop-package/package-lock.json \
     resources.zip
   ```

   Then add the Part 2 manifests with their `part2-` prefix:

   ```bash
   mkdir -p /tmp/part2-assets
   for f in package.json package-lock.json pyproject.toml uv.lock; do cp "scripts/workshop-package-part2/$f" "/tmp/part2-assets/part2-$f"; done
   gh release upload workshop-v2 /tmp/part2-assets/part2-*
   ```

   Download `resources.zip` from the previous release first if you do not have it locally: `gh release download workshop-v1 -p resources.zip`.

10. Test the published release as a participant would (see below).

## Fixing a published release

To fix a script without changing versions, merge the fix to `main` and replace only that asset:

```bash
gh release upload workshop-v1 scripts/setup.sh --clobber
```

Never replace `package.json` or `package-lock.json` in an existing release; publish a new release instead.

## Secrets scripts

`setup-secrets.sh` / `setup-secrets.ps1` are used in Exercise 3. They are independent from the setup scripts and from the pinned versions. Each run:

1. checks that `code` is on `PATH` and that the project folder exists;
2. aborts if VS Code is already running, because a running instance keeps its old environment and would ignore the tokens;
3. prompts for the Supabase and Confluence tokens with hidden input (never in shell history, files, or arguments);
4. exports them as `SUPABASE_ACCESS_TOKEN` and `CONFLUENCE_PERSONAL_TOKEN` only in that process and opens VS Code on the project folder.

VS Code inherits the variables, and the MCP configuration references them (`${NAME}` in `.mcp.json`, `env_vars` / `bearer_token_env_var` in `.codex/config.toml`). Nothing is stored: participants run the script again every time they reopen VS Code, or to rotate a token.

Rotating the tokens shared in the course needs no change in the repository. Update the scripts only if a variable, server, or endpoint changes, and keep these locations in sync:

| Change | Update |
| --- | --- |
| Token variable name, or a new token | both secrets scripts; `.mcp.json` and Codex `config.toml` blocks in `docs/part-1/exercise-03-skills-mcp-instructions.md` (including the manual alternative); `part-1/.mcp.json`; `part-1/.codex/config.toml` |
| Confluence URL or Supabase `project_ref` | the same documentation blocks and `part-1/` files; the scripts do not contain URLs |

The process check is platform-specific: `setup-secrets.sh` looks for the macOS app path or a `code` process; `setup-secrets.ps1` looks for a `Code` process. Keep it if you edit the scripts.

Secrets scripts can be fixed in an existing release like any script (`gh release upload workshop-v1 scripts/setup-secrets.sh --clobber`). To test one, copy `part-1/.mcp.json` into the test folder, quit VS Code, run the script, enter dummy values, and check that VS Code opens and that an MCP tool call fails with `401` (the dummy token reached the server):

```bash
cp part-1/.mcp.json /tmp/agentsdata-test/
/bin/bash scripts/setup-secrets.sh /tmp/agentsdata-test
```

## Testing a release

Run the published script against a throwaway folder. On macOS, use `/bin/bash` (Bash 3.2), the version participants have:

```bash
curl -fsSL -o /tmp/setup.sh https://github.com/carlos-peiro-ntt/agentsdata/releases/download/workshop-v1/setup.sh
/bin/bash /tmp/setup.sh --project-dir /tmp/agentsdata-test
```

Every check must be `OK`, except `openai.chatgpt`, which may be `WARN`. The folder must contain `node_modules`, `package.json`, and `package-lock.json`. Test `setup.ps1` on Windows as well:

```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1 -ProjectDir "$env:TEMP\agentsdata-test"
```

Test Part 2 the same way with `--part 2` (`-Part 2`). Its folder must contain `.venv`, `node_modules`, `pyproject.toml`, `uv.lock`, `package.json`, and `package-lock.json`, and the `fastmcp (.venv)` and `mcp-inspector (local)` checks must be `OK`.

The `releases/latest/download/...` URLs can briefly serve a cached older asset after an upload; use the tag URL above to verify.

## Known limitations

- On Linux, `apt install nodejs` often provides an older Node.js than the required minimum; participants then get a Node.js `FAIL` and must install a newer version manually.
- Bash scripts must stay compatible with Bash 3.2 and `set -u`: expanding an empty array (`"${arr[@]}"`) aborts the script on macOS.
