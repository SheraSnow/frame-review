# FrameReview

**少截几张图，多看一遍故事。**　[English](README.md)

把 AI 分镜、视频片段和粗剪放进同一张离线审阅看板。让 Agent 生成页面，也可以直接运行 Python 脚本。审阅人只需要浏览器。

[**在线体验《第一班车》**](https://sherasnow.github.io/frame-review/) · [观看 42 秒演示](https://github.com/SheraSnow/frame-review/releases/download/v1.1.0/framereview-tour.mp4) · [下载 Skill](https://github.com/SheraSnow/frame-review/releases/download/v1.1.0/frame-review-1.1.0.zip)

[![FrameReview · 面包房短片](docs/media/cover.jpg)](https://sherasnow.github.io/frame-review/)

**Python 3.9+** · **仅用标准库** · **无需服务器、账号或 API Key** · **代码采用 MIT 许可**

## 哪一镜接不上？

上一镜出炉的是圆面包，下一镜递给司机的却是可颂。单独看都漂亮，把关键帧按故事排好，问题就露出来了。

![五个镜头按脚本排列，第三镜是圆面包，第四镜是可颂](docs/media/grid.jpg)

在[演示看板](https://sherasnow.github.io/frame-review/)打开 **S04**。其他四镜已经通过，这一轮只要看改过的那张。上次提了什么意见，制作人改了什么，新旧画面可以并排看。

![第四镜新旧版本及上一轮意见](docs/media/compare.jpg)

- **连起来看故事。** 按章节、镜号和状态找图。视频可以暂停在具体时间点写意见。
- **只审改过的内容。** 保留历史版本和审批记录，重复文件和迟到的旧意见不会直接覆盖新决定。
- **合起来看，拆开来听。** 可接入已有成片和对齐的旁白、配乐、音效与中英字幕。公开示例用照片预演故事，提供配乐、音效和字幕开关。
- **减少上下文消耗。** Agent 默认一次只读取 8 条当前修改任务，按需查看完整意见。

## 开始使用

下载 [Skill ZIP](https://github.com/SheraSnow/frame-review/releases/download/v1.1.0/frame-review-1.1.0.zip)，解压后将整个 `frame-review/` 放到你的 Agent 支持的技能目录并启用。Agent 需要能够读写本地文件、执行 Python。安装包独立于示例素材。

> 用 $frame-review 把 shots 文件夹里的图按脚本顺序排好，我想逐镜写意见，只复审有变化的部分。

也可以直接使用命令行。在解压后的技能目录运行，素材单独放入 `shots/`，按 `S01-街角.jpg`、`S02-揉面.mp4` 这样的格式命名。

```sh
python3 scripts/review.py -p board init "第一班车"
python3 scripts/review.py -p board add shots --chapter "天亮之前"
python3 scripts/review.py -p board open
```

1. 双击 `board/review.html`，逐镜选择「通过」或「需要修改」。浏览器草稿只能临时续审。
2. 点击「完成审批并保存意见」，再点「保存意见文件」。确认 Markdown 文件已下载，原样放进 `board/reviews/` 或交给制作人。不会自动发送给 Agent。
3. 导入后查询任务。例如第四镜的第一版需要修改，就用以下命令登记新素材。

```sh
python3 scripts/review.py -p board import
python3 scripts/review.py -p board tasks
python3 scripts/review.py -p board update S04 revised/S04.jpg --base 1 --note "换回第一炉的圆面包"
python3 scripts/review.py -p board check
```

刷新看板即可复审。用 `tasks --id S04` 读取完整意见。成片、时间线和分轨详见[全片审阅](references/film.md)。

## 隐私与迁移

本地版从磁盘读取素材，不接入统计服务，不自动同步数据。换设备前先导入保存的意见，再复制整个项目目录，包括隐藏的 `.review/`。迁移后运行 `check`。只打开可信看板，外发前检查文件名、历史素材与批注。

在线示例从 GitHub Pages 加载虚构素材，请仅用模拟意见体验。也可[下载离线示例](https://github.com/SheraSnow/frame-review/releases/download/v1.1.0/first-bus-demo.zip)，完整解压后打开 `index.html`。

FrameReview 负责审阅与版本跟踪，生成素材、剪辑与发布由创作者自行选择工具。视频播放依赖浏览器解码能力。命令行测试可运行 `python3 tests/test_cli.py`。

## 为什么做这个工具

一支品牌片改了十三版，最容易让人停下来翻记录的，往往是一句「你说的是哪一版？」。我们把镜头、意见和每轮决定放回同一处，做成了 FrameReview。

画面圈选、双视频同步对比是后续探索方向。[代码许可](LICENSE) · [演示素材说明](MEDIA.md)
