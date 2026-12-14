Pokémon League 1.0
==================

Build a five-member team, explore three regions, and challenge other trainers.
The game runs in a browser with a Python Flask server and a local SQLite database.

Demo and existing installations
-------------------------------
After installing dependencies, run python demo.py in the active virtual environment.
Open http://127.0.0.1:5050 and choose River or Ashen. This local demo uses temporary
teams with regular PokéAPI sprites and stats. Offline starters use sample stats and type emblems. Ctrl+C clears demo progress.
For the regular game use python app.py on port 5000. Open Player guide in the footer.
Before updating, stop the server, save local edits and back up the instance folder.
The update from 55149c5 needs no additional database migration.

Getting started on Windows
--------------------------

For a new installation, open PowerShell in the folder where you keep projects.

    git clone https://github.com/Moekaid824/Pokemon-Project.git
    cd Pokemon-Project

If you already have the project, open PowerShell in the folder containing
app.py and requirements.txt. Python 3.12 is recommended for a fresh setup.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m unittest
    .\.venv\Scripts\python.exe app.py

These commands run Python directly, so PowerShell activation is optional.
Open http://127.0.0.1:5000 and create a trainer account. Stop the server
with Ctrl+C. To play again, run just the last command.

If your virtual environment is already active, use these shorter commands.

    python -m unittest
    python app.py

Getting started on macOS or Linux
---------------------------------

From the project folder, run the following commands with Python 3.12 installed.

    python3.12 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python -m unittest
    .venv/bin/python app.py

Your first adventure
--------------------

1. Open Recruit. Search by name or number, or try a random encounter.
   New species lookups and remote artwork require internet access.
2. Open My Team. Slot 1 leads the next encounter. Drag a portrait or use
   Move to reorder your team. Extra catches go to Dex storage.
3. Open Adventure. Click a trail marker or focus the map and move with
   WASD or the arrow keys. Press Enter near Fern Hollow to explore.
   Damage the wild opponent before
   attempting a catch. At 25% HP or less, the standard catch is guaranteed.
   A failed catch gives the opponent a turn.
4. Select a teammate to switch. Switching costs a turn and preserves HP.
   If a teammate faints, the next available member enters automatically.
   The team heals after the encounter.
5. Catch or knock out a wild opponent to clear a trail. Each first clear
   earns 10 coins. Clear four trails to unlock the regional guardian.
   Guardians can only be defeated by knockout. The first win earns 30 coins.

The Ember Coast, Moonlit Isles, and Skyfall Range have 12 trails in total.
An hourly hotspot raises the chance of a rare encounter from 5% to 25%.
The Shop sells Trail Nets and Star Snares to improve capture odds.
Open Backpack from Home, Adventure, or Shop to check supplies. A Field
Salve costs 12 coins and restores up to 30 HP in Adventure. It uses a turn.
Return to Adventure to resume an unfinished encounter.

Other ways to play
------------------

Home        Claim daily rewards and quest bonuses. Resets use midnight UTC.
Battle      Practice against Coach Nova or challenge another trainer.
Circuit     Earn three gym badges and win the Summit Cup to unlock the
            League Championship. Review finished matches in the replay archive.
Dex         Filter discoveries, manage storage, and swap active team members.
Trades      Exchange stored members with another trainer. Sharing is optional.
Standings   Compare multiplayer results. Solo practice is unranked.
Shop        Buy capture gear, potions, training kits, and evolution stones.

To try multiplayer on one computer, sign into separate trainer accounts in
a regular browser window and a private window. Give both trainers a team.
Send a challenge from Battle and accept it in the other window.

Audio, display, and troubleshooting
-----------------------------------

Adventure and Battle share Sound and Music preferences. If the browser
pauses playback, select Tap to resume audio on Adventure. The Motion
control in Battle and the system reduced-motion setting affect animations.
After an update, use Ctrl+Shift+R to refresh cached styles and scripts.

Saving and updating
-------------------

The default server creates or upgrades instance/pokemon.db on startup.
This file contains local accounts and game progress. Stop Flask and copy
the instance folder outside the repository before updating. Keep .env,
.venv, and database files out of Git. A GitHub push does not back up saves.

Set a stable SECRET_KEY in a private .env file to keep login sessions
across restarts. See README.md for custom database setup, game rules,
and data credits. See Online-Play.md for optional private hosting.
