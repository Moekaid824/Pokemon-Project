# Private play on two computers

This optional mode runs one shared league on your PC. Use it only with trusted players. Everyone who joins can register, see trainer names and play against existing accounts. Back up your database first. Local play with python app.py still works without these extras.

1. Stop the local game with Ctrl+C. Install [Tailscale](https://tailscale.com/download) on both computers and sign into separate accounts with permission to reach the host on the same private network. Check which users have access to your network before inviting anyone.
2. On the host, open your project in PowerShell with the virtual environment active. Run these commands.

```powershell
python -m pip install waitress
python host.py
```

3. Leave that terminal running. In a second PowerShell window, run the following command. Follow the Tailscale prompt if HTTPS needs enabling.

```powershell
tailscale serve 8050
```

4. Open the printed HTTPS address on both computers. Share the address and temporary invite code privately with your friend. Each player enters the code and uses a separate trainer login. Recruit a team on both accounts. Open Battle and send a challenge.
5. Stop both terminals with Ctrl+C when done. Restarting the host generates a fresh invite code. Keep the host awake while playing.

Use the HTTPS address for secure cookies. Keep port 8050 on loopback. Do not enable public Funnel, forward router ports or share your database or secret key. If you configured an external database, migrate that database separately before launch.

[Serve reference](https://tailscale.com/docs/reference/tailscale-cli/serve) · [Waitress and Flask](https://flask.palletsprojects.com/en/stable/deploying/waitress/)
