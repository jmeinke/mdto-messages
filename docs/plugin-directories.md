# Distribute the messenger plugins

The Claude and OpenAI plugins bundle the same converter as the standalone skill. To install a skill ZIP in your own host, follow the [installation guide](agent-skill.md). The steps below are for maintainers preparing a directory listing.

## Choose a package

| Destination | Standard package | Contents at the ZIP root |
| --- | --- | --- |
| Claude | `mdto-messages-claude-plugin-v<VERSION>.zip` | `.claude-plugin/plugin.json`, README and skill |
| ChatGPT and Codex | `mdto-messages-openai-plugin-v<VERSION>.zip` | `plugin.json` and skill |

Each host also has a `-no-attribution-v<VERSION>.zip` edition that omits the formatter credit by default. Both editions use one plugin identity. Keep the same edition for updates unless you want to change the default.

For a **PR preview**, download `mdto-messages-directory-plugins` from the **Verify library** workflow and unzip the Actions wrapper. For **publication**, the npm path of the tagged [publish workflow](../.github/workflows/publish.yml) attaches four plugin ZIPs and two standalone skill ZIPs, each with a matching `.zip.sha256`, to the draft GitHub Release. Publish the release to make the downloads available. Each directory then has its own approval and publication step.

## Reproduce the packages

Run from the repository root with uv, Python 3 and an LF checkout to match CI checksums.

```sh
uv run --project packages/python --locked --python 3.12 python scripts/build-skill.py dist/skill
python3 scripts/build-plugins.py dist/skill dist/plugins
uv run --no-project --python 3.10 python -I scripts/verify-plugins.py dist/skill dist/plugins
```

## Publish or update

1. Open the documentation, privacy and support URLs in the manifests as a signed-out visitor. They must already resolve when the reviewer opens them.
2. **Claude.** Extract the released Claude ZIP onto the dedicated distribution branch, including its hidden manifest directory. For an update, replace the previous bundle in full so removed runtime files disappear. Verify a fresh checkout against the extraction. In the developer portal, select the repository, the distribution branch and its root as the plugin location. Follow the portal through validation, review and publication. [Claude submission guide](https://claude.com/docs/plugins/submit)
3. **ChatGPT and Codex.** In the Plugins dashboard, select the verified developer identity, upload the OpenAI ZIP as a skills-only plugin and resolve any package findings. For an update, upload the new ZIP to the existing plugin. Publish the approved version from its dashboard. [OpenAI submission guide](https://developers.openai.com/plugins/deploy/submission)
4. Test each published listing from the host before linking to it on the website. Install it, start a fresh chat with a synthetic example and ask “Format your last answer for WhatsApp.” Check that it invokes the converter and returns a copyable draft. Repeat for Google Chat, check that an unrelated prompt leaves the converter idle, then test removal. For an update, also test the transition from the previous version.
