---
name: serena-project-recovery
description: Configure or troubleshoot this repository's project-scoped Serena MCP and Python symbol lookup. Use for Serena setup, recovery, or connection verification in this project.
---

# Serena Project Recovery

Use this skill only for Serena setup and symbol lookup in this repository.

- Read `docs/workspace-tools.md` and inspect `.codex/config.toml`, `.serena/project.yml`, and the current Git state before making changes.
- Keep Serena configuration, language-server installation, cache, and test state scoped to the project. Do not change user-level Codex or Serena settings.
- Never print or copy values from `.codex/serena-home/serena_config.yml`; Serena may store an authentication secret there.
- Do not send manuscript, translation, knowledge-base, or credential content to external services.
- For a clean recovery check, run `scripts/validate_serena_recovery.ps1` from the repository root. It checks only a hash-verified minimal source overlay, initializes a fresh temporary Serena home, runs offline indexing and an MCP symbol query, then removes its temporary overlay and home.
- Keep Serena ignore rules distinct from security boundaries; verify search scope using actual files and do not explicitly scan project-data directories.
- Report whether the result proves local installation, MCP startup, language-server operation, symbol lookup, or current-chat tool availability. These are separate checks.
