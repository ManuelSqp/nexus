# Nexus

**Version 5.150.0** · what changed in each version: [CHANGELOG.md](CHANGELOG.md) · the running version is shown
in the web app under *Help*, in *Settings*, at the top of every report, and in `nexus --version`.

A Valorant coach you run yourself. After a match, it tells **your team** which decisions cost rounds and what to
practise this week, and gives **each player** their own review, stats and practice plan. It's a web app, so the
whole team can use it from any browser or phone.

| Today: what to practise, in order | Stats & maps | Team comps |
|---|---|---|
| [![Today](docs/screenshots/today.png)](docs/screenshots/today.png) | [![Stats](docs/screenshots/stats.png)](docs/screenshots/stats.png) | [![Team comps](docs/screenshots/team-comps.png)](docs/screenshots/team-comps.png) |

<sub>Screenshots from the built-in demo team (*Settings › Demo*): made-up players with random games.</sub>

## What it does

- **Coaching after every match.** Nexus loads the match from HenrikDev, finds what cost rounds (untraded deaths,
  late rotations, lost economy), and a local model (Ollama) or Claude writes it up round by round. Every claim
  cites the rounds it rests on. Add your recording or the game's replay file and it also sees positions between kills.
- **For the team:** this week's map and who can play, comps and drafts, a strat book with a drag-and-drop editor,
  game plans, opponent scouting from your own matches, review evenings, and Discord posts.
- **For you:** stats per map and agent, rank progress, a daily practice plan, aim routines, callout and sound
  quizzes, and a chat with the coach about your own games.

```mermaid
flowchart TD
  A["HenrikDev v4 match data"] --> B["Analysis: trades, economy, first contact,<br/>plants, clutches, isolation, positions at every kill"]
  RF["Replay file .vrf (optional)"] --> K["vrfkit: every player's position,<br/>lined up by the kills"]
  V["Your VOD (optional)"] --> S["Kill-feed sync"] --> M["Minimap tracking:<br/>rotations, stacks, your path"]
  B --> F["Compact round facts"]
  K --> F
  M --> F
  F --> L{"Ollama or Claude<br/>(JSON schema output)"}
  W["Web search (optional)"] -.-> L
  L --> R["HTML report: round timeline, VOD jump buttons, replay"]
```

## Quick start

```bash
git clone https://github.com/ManuelSqp/nexus.git && cd nexus
python3 -m venv .venv && source .venv/bin/activate     # Python 3.11 or newer
pip install -e ".[dev]"
ollama pull qwen3.8:27b                                 # or use Claude: no GPU needed
nexus web                                               # then open http://<ip>:10070
```

On the first start you create the admin account. Then add the HenrikDev API key under *Settings*, add your player,
and coach a match. Docker, running it as a service, and which model to pick: [Install and run](docs/install.md).

## Documentation

| | |
|---|---|
| [Install and run](docs/install.md) | What the server needs, [which model](docs/install.md#which-model), updating, [running it permanently](docs/install.md#run-it-permanently) (systemd, Docker) |
| [The web app](docs/web-app.md) | [Start the web app](docs/web-app.md#start-the-web-app), [finding your way](docs/web-app.md#finding-your-way), [what's in a report](docs/web-app.md#whats-in-a-report), [stats, agents and team comps](docs/web-app.md#stats-agents-and-team-comps), [accounts](docs/web-app.md#accounts-and-workspaces) |
| [Recordings, replay files and 3D maps](docs/recordings-and-replays.md) | [Recording settings](docs/recordings-and-replays.md#recording-settings-needed-for-the-video-part), [Replay files](docs/recordings-and-replays.md#replay-files), [3D maps from the game's files](docs/recordings-and-replays.md#3d-maps-from-the-games-files) (also the First-person view) |
| [Coaching quality and comms review](docs/coaching.md) | [How reliable the coaching is](docs/web-app.md#how-reliable-the-coaching-is-415), [findings and the quality check](docs/coaching.md#findings-and-the-quality-check-511), [comms review](docs/coaching.md#comms-review-515-optional) |
| [Command line](docs/cli.md) | `nexus history`, `nexus coach`, minimap calibration |
| [How it works](docs/how-it-works.md) | The modules, where the data lives, [known limits](docs/how-it-works.md#known-limits) |
| [Nexus for Windows](desktop/README.md) | The desktop app: uploads from Medal, replay files and game settings |

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Rules for changes](AGENTS.md)

## License

Nexus is free software under the [GNU Affero General Public License v3.0 or later](LICENSE) (AGPL-3.0-or-later).
You may use, change and host it. If you run a changed version for other people over a network, you have to offer
them its source code too (section 13); set `NEXUS_SOURCE_URL` to where your version is, and *Help › Source code*
links there. The game's files, your `data/` folder and `config.toml` are not part of Nexus and never go into the repo.
