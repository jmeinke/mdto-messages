# Messenger plugins for Claude and ChatGPT

The directory packages wrap the same offline messenger skill as the standalone ZIP. They bundle the renderer, its locked Python dependencies and their licenses. The host needs Python 3.10+ and permission to execute the converter. A hosted chat returns a copyable draft; sending remains a user action.

## Build and test

Download the `mdto-messages-directory-plugins` artifact from the PR's **Verify library** workflow and unzip the Actions wrapper. It contains four plugin ZIPs: each host has a standard package and one with the formatting credit disabled by default. Each ZIP has its own SHA-256 file. To reproduce them from a checkout, run:

```sh
uv run --project packages/python --locked --python 3.12 python scripts/build-skill.py dist/skill
python3 scripts/build-plugins.py dist/skill dist/plugins
uv run --no-project --python 3.10 python -I scripts/verify-plugins.py dist/skill dist/plugins
```

Use an LF checkout, as in CI, to reproduce its checksums. The npm path of the existing tagged release workflow attaches the verified ZIPs and checksums to the draft GitHub Release. Use a fresh release version for distribution. Keep the standalone skill ZIP for local skill installs and manual skill uploads.

For a manual installation without an added credit, choose `mdto-messages-claude-plugin-no-attribution-v<VERSION>.zip` or `mdto-messages-openai-plugin-no-attribution-v<VERSION>.zip`. Install one variant per host. The manifest identity is shared so you can switch variants by replacing the installation. For updates, select the same variant from the new release. Existing source attributions are preserved.

## Prepare a directory submission

| Directory | Package | What to provide |
| --- | --- | --- |
| Claude | `mdto-messages-claude-plugin-v<VERSION>.zip` | Extract the contents, including the hidden `.claude-plugin/` directory, onto a dedicated distribution branch of this repository, with the manifest at the repository root. Check the bundle in a fresh clone, then select that repository and branch in the Claude directory submission portal. The source branch contains build templates; the distribution branch must contain the complete extracted bundle. |
| ChatGPT and Codex | `mdto-messages-openai-plugin-v<VERSION>.zip` | Upload this inner ZIP as a skills-only plugin under the intended verified developer identity in the OpenAI Plugins dashboard. The ZIP has its manifest at the root. |

Before submission, check that the public documentation, plugin privacy notice and support links in the manifests resolve after merging the stacked changes.

For a hosted smoke test, open a fresh chat after installation, give it a sample answer, then ask “Format your last answer for WhatsApp.” Check that it invokes the converter, preserves the message and returns a copyable draft. Repeat with Google Chat. Confirm ordinary conversation does not trigger a conversion. Test updating and removing the installation on each host. Local package checks and directory review are separate from this hosted test.

For a directory update, generate the packages from the same new library release. On the dedicated distribution branch, replace the previous plugin tree in full and compare it with a fresh extraction of the new Claude ZIP. Removed or renamed runtime files must disappear from the tracked tree. Upload the new OpenAI ZIP as a version of the existing plugin. Verify the listing and installation in each host before adding its public link to the website.

[Claude directory submission](https://claude.com/docs/plugins/submit) · [OpenAI package format](https://developers.openai.com/plugins/build/plugins) · [OpenAI directory submission](https://developers.openai.com/plugins/deploy/submission)
