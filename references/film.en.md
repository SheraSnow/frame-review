# Full-film review

Add your shots first. Then run

```sh
python3 scripts/review.py -p board film cut.mp4 cuts.json --voice narration.m4a --music score.m4a --effects effects.m4a --poster cover.jpg
```

Each flag is optional. Use a caption-free video to toggle subtitles. With no separate audio the original video sound is used. Supplying any audio track mutes the original. Pre-align each track to the start of the cut and mix the levels before attaching it.

```json
[
  {"id":"S01","start":0,"end":5,"in":0.4,"out":4.3,"zh":"天亮以前","en":"Before sunrise","note":"Check the light."},
  {"id":"S02","start":5,"end":10,"offset":0.5,"zh":"城市醒来","en":"The city wakes up"}
]
```

Use contiguous intervals in seconds, beginning at zero. Match each id to an existing shot. Optional in and out are film times for the caption. Offset is the source clip's start time in seconds. Repeat an ID with updated offsets for multiple lines. The timeline assumes normal-speed clips.

Click the story list to seek. Open the current shot to review its source. Notes belong to the source version. After updating a shot, reattach the revised film. The full repository includes a sample timeline in `docs/cuts.json`.
