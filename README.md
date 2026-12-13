# Pokémon Project

Use Python 3.12. Extract the ZIP, then open PowerShell in the folder containing app.py.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000 and register. To restart, run the last command again. Stop with Ctrl+C.

The local server creates instance/pokemon.db on first launch. Accounts and teams persist. Sessions expire on restart unless you set SECRET_KEY in .env. Keep that file private. For a custom SQLALCHEMY_DATABASE_URI, install the appropriate database driver and run python -m flask --app app db upgrade with the virtual environment active before starting. Back up existing databases first. Older catches with incorrect stats can be removed and caught again.

## Live matches

For the local upgrade, stop the server, back up instance/pokemon.db and merge the update into the folder containing app.py. Keep .venv and instance. Run python -m unittest and then python app.py with your environment active. The default SQLite database upgrades on launch.

Use a regular window and a private window on the same server for two accounts. Two ordinary tabs share the same login. Both trainers need at least one team member. The app checks for arena changes once per second while visible. After closing a window, sign back in and open Battle to resume.

- Recruit lets you search by name or number, or request a random encounter from IDs 1 to 1025. Lookups and artwork require internet access. A team holds five distinct members.
- Send a challenge from Battle. Pending challenges can be declined, cancelled or left to expire after five minutes. A trainer can participate in one challenge or active match at a time.
- Accepting locks both lineups for that match. The recipient goes first. The first and fourth moves deal neutral damage. Each type move multiplies damage by the displayed matchup value, including both opposing types. Immune moves are disabled. Unlisted forms have a neutral strike.
- Base damage is 10 + 30 × attack / (defense + 50), multiplied by move power, effectiveness and any guard reduction, then rounded to the nearest integer with a minimum of one. A switch consumes a turn. A fainted team member is replaced automatically when possible.
- Knock out the entire opposing team to win. Scores show total remaining HP. Forfeiting gives the conceding side zero and counts as a loss. A basic move is selected after 30 seconds. A visible arena processes timeouts. With both arenas closed, an overdue move resolves on return. Match damage never changes the saved roster.
- Standings includes earlier scored matches and completed live matches. Unscored legacy battles are excluded. Home and Battle show up to 20 recent results. The moon or sun control saves the theme in the browser.

## Data

The local type maps in app/typing_data.json and app/multipliers.json use the PokeAPI data tables pokemon, pokemon_types, types and type_efficacy from https://github.com/PokeAPI/pokeapi/tree/master/data/v2/csv. Type factors are divided by 100. No live type lookup is needed for existing teams.

## Arena controls

The first move is reliable, the second has a higher critical chance, the third trades accuracy for power, and the fourth reduces incoming damage by half for one turn. Each option shows its damage before critical hits and remaining HP limits. Critical hits multiply damage by 1.5. Each trainer receives two potions per battle. Each restores up to 35 HP to the active member. Click an available teammate to switch. The move names and balancing are original to this project. The ten demo team members have hand-written sets. Other rosters use four moves based on type and attack.

Sound and music are optional. Click inside the page to enable browser audio after a reload. Motion follows reduced-motion preferences until changed. Profile offers eight trainer icons.

## Training and rewards

- Practice against Coach Nova in Battle. Nova uses your current team in reverse order and picks moves by expected damage, remaining HP and potion availability. Practice does not affect the standings. After a multiplayer result, Rematch sends another invitation.
- Each trainer starts with 50 coins. A multiplayer win gives 40 coins and 50 XP per team member. A solo win gives 15 coins and 25 XP each. A completed loss gives 10 XP each. A forfeit gives neither player rewards.
- Every 50 XP adds 3 HP, 2 attack and 2 defense up to level 20. Progress belongs to each trainer and species. Slot 1 starts the next match. Eligible forms can evolve at level 3. Evolution replaces that member and transfers XP. A duplicate form cannot join. Evolution uses the pokemon_species table from the PokeAPI repository referenced above. The target's stats require an online lookup unless already cached.
- Shop offers a 30-coin extra potion automatically consumed at the next match start, and permanent 65-coin training kits granting +2 attack and defense each. Each item has a limit of three.
- Colored type effects indicate attacks. Damage caps for the four move slots are 50%, 55%, 65% and 30% of maximum HP. Critical damage is capped at 75%. Marked moves have a 30% chance of inflicting a condition on a hit. Poison drains 10% of maximum HP without knocking out the member. Burn reduces damage by 25%. Paralysis reduces accuracy by 20 points. Each lasts two active turns. Sleep and freeze prevent one action unless switching. Only one condition can be active per member.
