# Slay the Spire 2 Discord Rich Presence

Shows your current run on your Discord profile. 
This isn't a mod, so your save files are kept when using this script.

Example display:

![example](/assets/Example.png)

## Setup

This script requires [uv](https://docs.astral.sh/uv/getting-started/installation/) and the Discord desktop app.

1. Create an application named `Slay the Spire 2` in the [Discord Developer Portal](https://discord.com/developers/applications) and copy its Application ID. Optionally, add the [app icon](/assets/appicon.webp).
2. Clone this repo, then run this from its folder:

   ```
   uv run spire_presence.py
   ```

3. Paste the Application ID when prompted. It's saved to `spire_presence_config.json` for next time.

To preview the output without Discord, run `uv run spire_presence.py --check`.

## Character images (optional)

The character images are already included in the `assets/character_sprites` directory. Upload them under **Rich Presence → Art Assets** in your Discord application, named `ironclad`, `silent`, `defect`, `regent`, `necrobinder` and `fool`. Then set `USE_CHARACTER_IMAGES = True` in `spire_presence.py`.

## Limitations

- Stats update when the game saves (entering a room, finishing a fight), not mid-fight.
- A paused run still shows while you're in the main menu.
- Co-op may only work for the host.
- Only tested on Windows so far, macOS and native Linux should work too, but Proton and Flatpak Steam probably wouldn't. Please [open an issue](https://github.com/regiolantus/slay-the-spire-2-discord-rich-presence/issues) if you run into a problem.

## License

Code is licensed under the [MIT License](LICENSE).

Slay the Spire 2 character images belong to Mega Crit and are not covered by this license. This is an unofficial fan project, not affiliated with or endorsed by Mega Crit.