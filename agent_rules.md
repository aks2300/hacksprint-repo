# Install Guard rule for the coding agent

Paste this into the demo laptop's CLAUDE.md (Claude Code) or Cursor rules.

## Package installs (required)

Before installing ANY package (pip install, npm install, uv add, poetry add, or adding it to requirements.txt or package.json), you MUST first call the `check_package` tool with the package name, version and ecosystem.

- If the verdict is BLOCK: do NOT install it. Tell the user why, using the explanation, and use the suggested alternative instead.
- If the verdict is WARN: stop and ask the user before installing.
- If the verdict is ALLOW: install it normally.

Never skip this check, even for packages that look familiar.
