[← README](../README.md)

# Command line (still works, same engine)

`config.toml` (copy from `config.example.toml`) is only used by the CLI, and
on the first start of the web app to pre-fill Settings and create your profile.

```bash
nexus history                                   # last 10 matches
nexus coach latest --vod match.mp4              # full run, writes output/*.html
nexus coach <match_id> --no-llm                 # facts only
nexus calibrate-minimap <match_id> match.mp4    # debug images in output/calibration/
nexus notes-template <match_id>
```

`calibrate-minimap` draws the minimap area (orange), the kill-feed area
(magenta), the detected icons (circles) and the API positions (crosses). The
crosses must sit on the icons; if the boxes are off, change the areas in
Settings (web) or `[video]` (CLI).
