# FrameReview

**Less screenshotting. More storytelling.**　[简体中文](README.zh-CN.md)

An offline review board for AI-generated storyboards, video shots and rough cuts. Ask your agent to build it, or run one Python script. Reviewers only need a browser.

[**Try the bakery demo**](https://framereview.npcsbox.com/) · [Watch the 42-second tour](https://github.com/SheraSnow/frame-review/releases/download/v1.1.0/framereview-tour.mp4) · [Download the skill](https://github.com/SheraSnow/frame-review/releases/download/v1.1.0/frame-review-1.1.0.zip)

[![FrameReview · Earlybird Bakery short film](docs/media/cover.jpg)](https://framereview.npcsbox.com/)

**Python 3.9+** · **Standard library only** · **No server or API key** · **MIT code**

## Can you spot the continuity error?

A baker takes a round roll out of the oven. One shot later, the bus driver gets a croissant. Both images look great in isolation.

![Five keyframes shown in script order, including a bun in S03 and a croissant in S04](docs/media/grid.jpg)

Choose **开始审片** (start review) in the [demo](https://framereview.npcsbox.com/) to open **S04**. Four shots have already passed. Compare the original handoff with the new one, read the previous note, then decide whether the change worked.

![Two versions of shot S04 and the original review note](docs/media/compare.jpg)

- **Review in context.** Browse by chapter, ID or status. Pause a video to pin a comment to a specific time.
- **Pick up where you left off.** Keep old versions and decisions. Review only changed shots. Duplicate and stale feedback cannot silently replace current decisions.
- **Check the cut.** Jump between scenes and toggle aligned narration, music, effects and bilingual captions when supplied. The sample uses stills, music and effects. The interface is currently in Chinese.
- **Keep the agent's context small.** Ask for open changes, eight at a time. The agent does not need to read the entire board.

## Get started

Download the [skill ZIP](https://github.com/SheraSnow/frame-review/releases/download/v1.1.0/frame-review-1.1.0.zip), extract the `frame-review/` folder into the skills directory supported by your agent, and enable it there. The ZIP leaves out the demo media. Use an agent with local file and Python access.

> Use $frame-review to put the images in my shots folder in script order. Open the review board and let me flag the ones that need changes.

You can also use the CLI without an agent. Run these commands from the extracted folder. Put source files in a separate `shots/` folder, with names such as `S01-dawn.jpg` and `S02-dough.mp4`.

```sh
python3 scripts/review.py -p board init "First Bus"
python3 scripts/review.py -p board add shots --chapter "Morning"
python3 scripts/review.py -p board open
```

1. Open `board/review.html`. Pick **通过** (approve) or **需要修改** (request changes). Browser drafts are temporary.
2. Click **完成审批并保存意见**, then **保存意见文件**. Check that the Markdown report downloaded. Put the intact report in `board/reviews/` or give it to the producer. No automatic upload or agent notification.
3. Import the report and view outstanding tasks. If S04 needs a change, supply a revised file and use its current base version.

```sh
python3 scripts/review.py -p board import
python3 scripts/review.py -p board tasks
python3 scripts/review.py -p board update S04 revised/S04.jpg --base 1 --note "Put the round roll back in the bag"
python3 scripts/review.py -p board check
```

Refresh the board to review the new version. Use `tasks --id S04` for a full note. See [full-film playback](references/film.en.md) for optional timeline and audio inputs.

## Privacy and portability

Local boards run from disk. FrameReview copies assets into the project and has no analytics or automatic sync. Import saved reports before switching devices. Move the whole board folder, including hidden `.review/`, then run `check`. Only open trusted boards. A board can include previous media, filenames and reviewer comments.

The public demo loads fictional assets from GitHub Pages. Try it with sample feedback only. For offline use, [download the demo](https://github.com/SheraSnow/frame-review/releases/download/v1.1.0/first-bus-demo.zip), extract the folder and open `index.html`.

FrameReview handles review and revision tracking. Bring your own media generation and editing tools. Playback depends on browser codec support. Run the CLI tests with `python3 tests/test_cli.py`.

## Why we built it

After thirteen edits of a brand film, we kept coming back to one question. Which version did that note refer to? FrameReview keeps the shot, the note and the decision together.

Ideas under consideration include drawing on a frame and synchronized comparison playback. [Code license](LICENSE) · [Demo media](MEDIA.md)
