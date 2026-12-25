"""Script that shows live STS2 run on discord profile, without overhead of modding game.

    setup:   pip install pypresence psutil
    preview: python spire_presence.py --check     (prints your run, doesn't need Discord)
    run:     python spire_presence.py             (asks for your Application ID once)
    images:  python spire_presence.py --use_character_images     (shows character art, see README)

The script only ever reads the game's save file. The game saves when you enter a
room and again when you finish a fight, so HP updates at those points, not mid-fight.
"""

import json
import os
import re
import sys
import time
from pathlib import Path

import psutil
from pypresence import Presence
from pypresence.exceptions import InvalidID

# script settings

# pass --use_character_images when character images uploaded as rich presence assets in application
# it must be these exact names: ironclad, silent, regent, necrobinder, defect, fool
# since this is how it is mapped to the players.character_id field in the save JSON
USE_CHARACTER_IMAGES = "--use_character_images" in sys.argv
POLL_SECONDS = 5       # how often to look at the save file
RESEND_SECONDS = 60    # resend now and then in case discord restarts

CONFIG = Path(__file__).with_name("spire_presence_config.json")



if sys.platform == "win32":
    GAME_DATA = Path(os.environ["APPDATA"]) / "SlayTheSpire2"
elif sys.platform == "darwin":
    GAME_DATA = Path.home() / "Library/Application Support/SlayTheSpire2"
else:
    GAME_DATA = Path.home() / ".local/share/SlayTheSpire2"

SOLO_SAVE = "current_run.save"
COOP_SAVE = "current_run_mp.save"


def find_game():
    """Gives the running game process or None if game not open."""
    for proc in psutil.process_iter(["name"]):
        name = (proc.info["name"] or "").lower().replace(" ", "")
        if name.startswith("slaythespire2"):
            return proc
    return None


def find_save(launched_at):
    """The save to show, or None if there's no run.

    A save written since the game launched is the run being played. Otherwise,
    fall back to a paused solo run. Old co-op saves are skipped, because the game
    can leave one behind for months.
    """
    found = []
    for name in (SOLO_SAVE, COOP_SAVE):
        # steam/<account>/profile1/saves, or steam/<account>/modded/profile1/saves
        for path in GAME_DATA.glob(f"*/*/**/profile*/saves/{name}"):
            try:
                found.append((path.stat().st_mtime, path))
            except OSError:
                pass  # the run ended while we were looking
    current = [f for f in found if f[0] >= launched_at]
    paused = [f for f in found if f[1].name == SOLO_SAVE]
    candidates = current or paused
    return max(candidates)[1] if candidates else None


def pretty(game_id):
    """'ENCOUNTER.SOME_THING' -> 'Some Thing'
    This also maps for example, CHARACTER.FOOL to Fool
    """
    return game_id.split(".")[-1].replace("_", " ").title()


def read_run(path, launched_at):
    """Turn a save file into the few things we show."""

    save = json.loads(path.read_text(encoding="utf-8-sig"))

    # in a co-op session, matches player id with steam account folder
    account = path.relative_to(GAME_DATA).parts[1]
    players = save["players"]
    me = next((p for p in players if str(p.get("net_id")) == account), players[0])

    act = save["current_act_index"] # current act counted from map
    history = save.get("map_point_history", []) # finished acts are history, this leaves out current room player is in
    # theres no floor number in the raw save JSON so this adds rooms in finished acts to rooms visited in this act for the floor number
    floor = sum(len(a) for a in history[:act]) + len(save.get("visited_map_coords", [])) 

    acts = save.get("acts", [])
    written = path.stat().st_mtime
    active = written >= launched_at

    return {
        # uploaded rich presence asset
        "image": me["character_id"].split(".")[-1].lower(),

        # row 1
        "character": pretty(me["character_id"]),    
        "ascension": save.get("ascension", 0),

        # row 2
        "act": act + 1, #acts are 0 indexed in save
        "act_name": pretty(acts[act]["id"]) if act < len(acts) else "",
        "floor": floor,
        "hp": me["current_hp"],
        "max_hp": me["max_hp"],

        # shows on hover over character image
        "gold": me.get("gold", 0),

        # displays only in co-op
        "players": len(players),

        # time of play
        "started": written - save["run_time"] if active else None,
    }


def build_presence(run):
    """This stuff displays in discord on your profile, you can edit what it says here."""
    if run is None:
        return {"details": "In the menus"}

    details = f"The {run['character']} | Ascension {run['ascension']}"
    if run["players"] > 1:
        details += f" | {run['players']}-player co-op"

    presence = {
        "details": details,
        "state": f"Act {run['act']} | Floor {run['floor']} | HP {run['hp']}/{run['max_hp']}",
    }
    if run["started"]:
        presence["start"] = int(run["started"])
    if USE_CHARACTER_IMAGES:
        presence["large_image"] = run["image"]
        presence["large_text"] = f"{run['act_name']} | {run['gold']} gold"
    return presence


def current_presence(launched_at):
    path = find_save(launched_at)
    return build_presence(read_run(path, launched_at) if path else None)


def get_app_id():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text(encoding="utf-8"))["application_id"]
    if sys.stdin is None:
        sys.exit("""Run this once from a terminal first, to enter your Application ID: 
        Visit https://discord.com/developers/applications/ and create a New Application
        to set up. To show character images, add art assets for each 
        character and pass --use_character_images.""")
    app_id = input("Paste your Discord Application ID: ").strip()
    if not re.fullmatch(r"\d{17,20}", app_id):
        sys.exit("That doesn't look right. It should be a 17 to 20 digit number.")
    CONFIG.write_text(json.dumps({"application_id": app_id}), encoding="utf-8")
    return app_id


def close(rpc):
    try:
        rpc.close()
    except Exception:
        pass  # Discord has already gone


def main():
    if "--check" in sys.argv:
        game = find_game()
        print(f"Save folder:  {GAME_DATA} ({'found' if GAME_DATA.exists() else 'NOT FOUND'})")
        print(f"Game running: {'yes' if game else 'no'}")
        for key, value in current_presence(game.create_time() if game else time.time()).items():
            print(f"{key + ':':<13} {value}")
        return

    app_id = get_app_id()
    game = rpc = shown = None
    sent_at = 0
    print("Waiting for Slay the Spire 2. Press Ctrl+C to stop.")

    while True:
        if game is None or not game.is_running():
            if game is not None:
                print("Game closed.")
                if rpc:
                    close(rpc)  # disconnecting clears your status
                rpc = shown = None
            game = find_game()

        if game is not None:
            try:
                presence = current_presence(game.create_time())
            except psutil.Error:
                presence = None  # the game just closed
            except (OSError, ValueError, KeyError, IndexError) as error:
                # Usually caught mid-save, so keep the last status and try again.
                print(f"Couldn't read the save, retrying: {error!r}")
                presence = shown

            due = time.time() - sent_at >= RESEND_SECONDS
            if presence and (presence != shown or due):
                try:
                    if rpc is None:
                        rpc = Presence(app_id)
                        rpc.connect()
                    rpc.update(pid=game.pid, **presence)
                    if presence != shown:
                        print(" / ".join(str(v) for k, v in presence.items() if k in ("details", "state")))
                    shown, sent_at = presence, time.time()
                except InvalidID:
                    CONFIG.unlink(missing_ok=True)
                    sys.exit("Discord doesn't recognise that Application ID. Run this again to re-enter it.")
                except Exception as error:
                    print(f"Can't reach Discord, retrying: {error!r}")
                    if rpc:
                        close(rpc)
                    rpc = shown = None

        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped.")