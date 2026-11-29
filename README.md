# Rehan Premium Bot — Setup

## Files
- `requirements.txt` — Python packages required by the bot.
- `README.md` — Setup instructions.

## Install dependencies

Run this command in the project folder:

```bash
pip install -r requirements.txt
```

## Run the bot

Make sure your complete bot source file (`bot.py`) is in the same folder.
Then set your Telegram bot token securely:

```bash
export BOT_TOKEN="YOUR_NEW_BOT_TOKEN"
```

On Windows PowerShell:

```powershell
$env:BOT_TOKEN="YOUR_NEW_BOT_TOKEN"
```

Start the bot:

```bash
python bot.py
```

## Security note

A bot token was exposed in the code pasted into the chat. Revoke it with
`@BotFather` and use a newly generated token. Do not share the new token
or commit it to a public repository.
