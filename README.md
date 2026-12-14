# Pokémon League 1.0

Build a five-member team, explore 12 trails across three regions, and challenge other trainers in this Flask game.

[Watch the 21-second demo](docs/league-demo.mp4) · [Private multiplayer setup](Online-Play.md) · [Windows and Linux instructions](readme.txt)

**Try it without an account.** After installing the dependencies below, run `python demo.py` and open [the demo](http://127.0.0.1:5050). Pick River, open Adventure, select a trail marker and explore. Try a move and switch your lead. Sign in as Ashen in a private window to test a live challenge. The demo loads the same PokéAPI sprites and stats as regular play. Search by name or number. If the service is unavailable, starter teams fall back to sample stats and emblems. Restart the demo to retry. The video shows the earlier emblem version. Stopping the demo clears its in-memory database. Keep this sample server local.

![Move between trails on the Moonlit Isles map](docs/exploration.png)

## How it works

Flask handles sign-in, game rules, and persistence. SQLAlchemy stores trainer progress and turn snapshots in SQLite. The browser sends actions with a revision number so the server can reject stale turns. JavaScript updates encounters in place, polls for multiplayer changes, and draws elemental effects on Canvas. Web Audio generates the music and sound effects.

## Quick start

Clone this repository or extract its ZIP. Open PowerShell in the folder containing app.py. Python 3.12 is recommended. See [readme.txt](readme.txt) for macOS, Linux, and a first-play walkthrough.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000 and register. To restart, run the last command again. Stop with Ctrl+C.

The local server creates instance/pokemon.db on first launch. Accounts and teams persist. Sessions expire on restart unless you set SECRET_KEY in .env. Keep that file private. For a custom SQLALCHEMY_DATABASE_URI, install the appropriate database driver and run python -m flask --app app db upgrade with the virtual environment active before starting. Back up existing databases first. Older catches with incorrect stats can be removed and caught again.

## Adventure

Recruit a team member and open **Adventure → Fern Hollow**. Catch or knock out an opponent to clear the trail. Each first clear earns 10 coins. Complete four trails per region to unlock its guardian and open the next region, where available. Explore the Ember Coast, Moonlit Isles, and Skyfall Range. Each guardian awards 30 coins for the first knockout victory.

- Weaken wild opponents before trying a catch. At 25% HP or less, a standard catch is guaranteed. A failed throw costs a turn. Guardians cannot be caught.
- Switch teammates during an encounter for one turn. Remaining HP carries over between switches. The next available teammate replaces a fainted one. Return to Adventure to resume a saved encounter.
- An hourly hotspot raises the rare encounter chance from 5% to 25%. In the Shop, a Trail Net costs 10 coins and adds 20 percentage points to one attempt. A Star Snare costs 25 coins and guarantees a catch after damage.
- Adventure shares audio preferences with Battle. The map theme fades into regional or guardian music. If autoplay is blocked, use **Tap to resume audio**.

### Exploration and inventory

Click or tap on the map to move. For keyboard control, focus the map and use WASD or the arrow keys. Near an unlocked marker, press Enter or select Explore. The trail list also works without movement. The trainer can cross water on the map. Locked encounters remain unavailable until their prerequisites are met.

Open **Backpack** from Home, Adventure, or Shop to check supplies and equipment. A Field Salve costs 12 coins and restores up to 30 HP during a wild encounter or guardian challenge. Healing uses your turn. The opponent can still attack in reply. Items are capped at three per kind.

![Backpack with counts, item descriptions, and shortcuts](docs/backpack.png)

The screenshots show a local demo trainer with sample progress.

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

Sound and music are optional. Click inside the page to enable browser audio after a reload. Motion follows reduced-motion preferences until changed. Open Profile, choose from 13 starter portraits or search your caught species (including storage) and save changes. The header button names the mode you can switch to. The browser remembers that choice across tabs.

## Training and rewards

- Practice against Coach Nova in Battle. Nova draws a team of the same size from locally cached species. A different species is included whenever available. With just one cached species, a mirror match is possible. Practice does not affect the standings. After a multiplayer result, Rematch sends another invitation.
- Each trainer starts with 50 coins. A multiplayer win gives 40 coins and 50 XP per team member. A solo win gives 15 coins and 25 XP each. A completed loss gives 10 XP each. A forfeit gives neither player rewards.
- Every 50 XP adds 3 HP, 2 attack and 2 defense up to level 20. Progress belongs to each trainer and species. Slot 1 starts the next match. Eligible forms can evolve at level 3. Evolution replaces that member and transfers XP. A duplicate form cannot join. Evolution uses the pokemon_species table from the PokeAPI repository referenced above. The target's stats require an online lookup unless already cached.
- Shop offers a 30-coin extra potion automatically consumed at the next match start, and permanent 65-coin training kits granting +2 attack and defense each. Each item has a limit of three.
- Colored type effects indicate attacks. Damage caps for the four move slots are 50%, 55%, 65% and 30% of maximum HP. Critical damage is capped at 75%. Marked moves have a 30% chance of inflicting a condition on a hit. Poison drains 10% of maximum HP without knocking out the member. Burn reduces damage by 25%. Paralysis reduces accuracy by 20 points. Each lasts two active turns. Sleep and freeze prevent one action unless switching. Only one condition can be active per member.

## Trainer update

Stop the server and back up the instance folder outside the repository. Merge this update into the project root. No new dependencies or database migrations are needed for League Plus users. Run python -m unittest and then python app.py. Refresh any open browser windows.

- Home shows trainer levels and six badges. Earn 10 XP per species collected, 20 per finished live or solo match and an extra 30 for a win. Each 100 XP gives one level. Forfeits and classic power comparisons are excluded. Trainer XP and team XP are separate.
- Claim 20 coins and a reserve potion on Home once per UTC date. Full potion storage only awards coins.
- Dex keeps a searchable list of seen and collected forms. Successful lookups and new matches mark discoveries. Active members and saved species XP contribute to past catches. The old version did not retain every search. A sixth catch goes to storage. Store a member from My Team and use Dex to return it or swap with an active slot. XP stays with the trainer.
- Battle offers Easy, Medium, Hard and Expert practice. Easy uses neutral moves with reduced stats. Medium mixes reliable and tactical plays. Hard favors effective status moves and healing. Expert can switch to improve a matchup. Difficulty changes the opponent's strength, not the rewards.
- New result screens include direct damage dealt, damage taken including poison, knockouts and the team's MVP by knockouts then direct damage. Practice history keeps the latest 20 results visible separately. Older matches retain scores where recorded and cannot supply missing damage data.
- Music plays a battle loop and separate victory and defeat themes. Turn on Music and interact with the page to enable browser audio.

## League circuit

Stop the server and back up the instance directory first. Run `python -m unittest` and then `python app.py` from the project root. The default SQLite database upgrades on launch.

- Home shows your team. Use Circuit to set a title and home stadium, see your record, play three solo gyms and enter the four-entry Summit Cup. A semifinal win saves your spot until you play the final. Gym and cup matches count toward trainer progress and stay out of live standings.
- Circuit saves action-by-action replays of newly completed matches for the participants. Older matches keep their existing summaries. Replays include HP, potions, guard and conditions. The archive grows with play.
- Recruit offers special variants on random encounters. The last encounter in the current session sets the variant. Standard searches always return standard catches. Old catches keep their original artwork.
- Dex displays known portraits. Open Trades and choose Share storage to let all trainers browse stored members. Refresh after another trainer enables sharing. Private storage uses an agreed species name. Incoming offers update automatically on visible tabs. Both trainers must be outside matches to accept. Returning an offered member to the active lineup expires the offer.
- See [Online-Play.md](Online-Play.md) for optional private hosting.

## Progression and game balance

- Complete daily quests on Home, then claim up to 15 coins per UTC day. Forfeits do not count. Unclaimed rewards reset at midnight UTC.
- In practice, Rain, Sun, Storm and Snow boost Water, Fire, Electric and Ice respectively by 15% for both sides before caps. Clear is the default. Competitive battles keep neutral weather.
- Guard reduces capped damage, including the critical ceiling. Reorder the team by dragging a portrait or using the slot menu. An evolution stone costs 55 coins and lets an eligible level 2 member evolve. Level 3 evolutions remain free.
- Win the three gym badges and Summit Cup in any order to unlock the championship. A championship win equips the Champion title. Switch titles in Circuit.
- Filter Dex by type, check completed duel wins on Profile, and compare multiplayer win percentages in Standings.
- Run `python balance_check.py` for 1,000 deterministic practice simulations. Each matchup uses synthetic five-member teams and repeats with the starting side reversed. The second series deliberately uses only Guard against Hard. It is a stress test, not a prediction of human win rates. The simulation leaves the database untouched.


## Verification

Run `python -m unittest` from the project root. Tests use temporary databases. The included GitHub Actions workflow runs the suite on Python 3.12 and 3.14 after pushes and pull requests.

In the 1.0 simulation with seed 824, the starting team won 277 of 500 Hard versus Hard games (55.4%). The team restricted to Guard won 8 of 500 games against Hard (1.6%). The observed first-turn advantage is worth tracking in player matches. Version 1.0 keeps the combat rules unchanged.

## Updating from the Adventure release

Stop the server, back up the instance folder and save any local code edits. Apply the update at the repository root. Run the tests, restart with `python app.py` and refresh open tabs before playing. No additional schema migration is required from commit 55149c5. New passwords must contain 8 to 128 characters. Existing accounts can sign in as before. The Player guide is available from the footer.

This is an unofficial fan project. Normal play uses PokéAPI for species data and remote sprites. The local development server and disposable demo are intended for local use.
