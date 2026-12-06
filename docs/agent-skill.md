# Install and update the messenger skill

The skill formats an existing answer for WhatsApp, Google Chat, Telegram, Slack, Discord, Teams, Signal, Threema or Viber. It runs the bundled converter locally in a Python 3.10+ execution environment. Hosted assistants run the converter in their own execution environment and return a draft you can copy.

## Choose a ZIP

On the [GitHub Releases page](https://github.com/jmeinke/mdto-messages/releases), open a release that lists skill assets. The standard ZIP is named `mdto-messages-skill-v<VERSION>.zip`. Choose `mdto-messages-skill-no-attribution-v<VERSION>.zip` if you want to omit the generated credit across new chats. Both editions preserve the source’s own attribution and citations. They share the same skill name, so install one at a time.

Download the matching `.zip.sha256` file alongside the ZIP. Verify the filename and digest before installation, for example with `shasum -a 256 -c <filename>.zip.sha256` on macOS or `sha256sum -c <filename>.zip.sha256` on Linux. For a PR preview, use the matching artifact from the **Verify library** workflow. Unpack the Actions download once to find the installable ZIP and checksum inside.

## Install

| Host | Install the same skill |
|---|---|
| Claude | Upload the ZIP under **Customize → Skills → + → Create skill → Upload a skill** and enable code execution. [Claude guide](https://support.claude.com/en/articles/12512180-use-skills-in-claude) |
| ChatGPT | In an eligible workspace, open **Plugins → Skills → Add → Upload from your computer**. Workspace settings control availability and sharing. [ChatGPT guide](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) |
| Codex | Extract the ZIP under `~/.agents/skills/` for personal use, or `.agents/skills/` in a project. [Codex guide](https://developers.openai.com/codex/skills/) |
| Claude Code | Extract the ZIP under `~/.claude/skills/` or the project’s `.claude/skills/`. [Claude Code guide](https://code.claude.com/docs/en/skills) |

Open a new conversation and ask “Format your last answer for WhatsApp.” The result should be a copyable draft with WhatsApp markers. Slack and Teams can also receive an HTML attachment for rich paste. Direct copying requires a host with access to your device’s clipboard.

## Change the credit

Ask to leave the credit off for an individual message. The standard edition otherwise marks AI-written text as AI-generated and credits only the conversion for human or unknown authorship. The guide address follows the message language when available.

Local installations can set `MDTO_ATTRIBUTION=0` in the host environment to disable the credit or `1` to enable it. The one-request opt-out overrides either setting.

## Update

- **Codex and Claude Code:** Download and verify the new ZIP of your chosen edition. Replace the installed `mdto-messages/` folder at the same scope. Start a fresh session and test a draft before discarding the previous copy.
- **Claude:** In Skills, replace the personal upload with the new ZIP. Enable the updated skill and test it in a new conversation.
- **ChatGPT:** Check the skill management options in your workspace. A version-to-version update of a personal upload has not yet been verified here. Keep the known-good ZIP until you confirm the replacement works in a new chat.
