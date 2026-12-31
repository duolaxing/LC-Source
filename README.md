# LC Source

为 LiveContainer 整理的 21 款 iOS 应用。清单链接到上游 GitHub Releases 或开发者网站，仓库不托管安装包。

**[打开订阅页](https://duolaxing.github.io/LC-Source/)** · [查看 JSON](https://raw.githubusercontent.com/duolaxing/LC-Source/main/apps.json) · [检查记录](https://github.com/duolaxing/LC-Source/actions)

## 添加订阅

用 iPhone 打开订阅页，点「添加到 LC」。也可以在 LiveContainer → 源 → ＋ 粘贴下面的地址。

```text
https://raw.githubusercontent.com/duolaxing/LC-Source/main/apps.json
```

订阅源只更新应用目录。安装前请检查项目来源、版本、最低系统要求和包名，备份重要数据。部分应用含成人内容。第三方应用的兼容性和安全性请自行判断。

## 应用

| 分类 | 应用 |
|---|---|
| 阅读 | 轻悦时光、Aidoku、Breeze、Kira、PixAP、VeneraX、Pica Comic、VeneraNext |
| 影音 | AniCh、AnimeFlow、Animeko、Baka、Coda、Guoguo、Kazumi、Lanerc、Han1me+ |
| 工具 | ALink Apps+、Bangumi、Feather、WQ Files |

- AnimeFlow 使用 `com.ligg.animeflow`。旧版 `com.ligg.anime_flow` 用户请先导出数据，再按新应用安装。
- 版本以 IPA 主应用 Info.plist 为准，可能与发布标签不同。
- Guoguo、Lanerc 的下载路径可能更换或复用，页面日期取自文件修改时间或检查时间。
- 订阅页以 GitHub Raw 的 apps.json 为准，网络异常时显示 Pages 随附清单。

## 维护

GitHub Actions 计划在北京时间每天 11:23 和 23:23 检查，也可在「更新应用目录」中手动运行。18 款 GitHub 应用从各项目正式发布中选取唯一 IPA，另外 3 款读取轻悦时光官网的 GitCode 地址、动漫共和国和 Lanerc 官网按钮。若上游链接换域名、安装包标识改变或检查失败，保留原记录。查看运行摘要可区分「已检查」「更新」和「保留原记录」。

上游控制安装包，固定下载链接的内容也可能改变。核对元数据无法保证安装包安全。仓库只提交清单和页面所需的文件。部分应用使用字母图标。公开仓库长期没有活动时，GitHub 可能自动停用定时任务，届时可在 Actions 中重新开启。
