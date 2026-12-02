# 潮汐里 · JEV-NPC Town

一个完全本地运行的 3D 生活小镇。你可以走进自己的家、结识邻居、布置房间，也可以观察居民迁入迁出、成长、组建家庭和老去。居民的行动由社区 **NanoJev** 与世界规则共同驱动。

**[下载 Windows x64 便携版](https://github.com/wikigsroom/Jev-Npc-Town/releases/download/v0.6.2/JEV-NPC-Portable-0.6.2-x64.exe)** · [v0.6.2 Release](https://github.com/wikigsroom/Jev-Npc-Town/releases/tag/v0.6.2) · [游玩指南](docs/PLAYER_GUIDE.md) · [开发与构建](docs/DEVELOPMENT.md)

![0.6.2 实际程序中的港口、住宅和公共建筑](docs/screenshots/0.6.2-r1/town-overview.webp)

当前为 **0.6.2 可玩预览版**。以上及下方截图均来自本版本原生 Electron 程序、普通新建小镇与真实本地模型；没有替换界面或合成游戏内容。WebP 为逐像素核验的无损转换，见 [截图记录](docs/screenshots/0.6.2-r1/capture.json)。

## 直接游玩

1. 下载 Release 中的 `JEV-NPC-Portable-0.6.2-x64.exe`，放到有写入权限的本机目录。
2. 双击，等待本地资源展开和引擎加载，选择“开始新生活”。本机实测约 41 秒就绪。
3. 存档默认位于 EXE 旁的 `JEV-NPC-data`；移动游戏时一并携带。

**玩家只需下载 EXE。** 模型、Python、Electron 和美术素材全部内置，不需要 API key、登录、安装开发工具或另行下载权重。游戏运行时不调用云端模型；Release 中独立的模型文件供源码开发使用。

EXE 约 1.40 GB，临时目录建议至少保留 4.5 GB 空闲。已验证 Windows 11 x64；测试机为 i5-12400F、32 GB 内存、RTX 3060。NanoJev 使用 CPU，显卡负责三维画面。其他硬件的最低配置与 Windows 10 尚未实测，程序目前没有商业代码签名。

| 操作 | 功能 |
| --- | --- |
| WASD / 点击地面 | 移动自己的角色 |
| E / 点击人物或家具 | 互动 |
| 右键拖动 / 滚轮 | 旋转 / 缩放视角 |
| F / 空格 / Esc | 找回角色 / 暂停 / 关闭面板 |
| 居民 / 布置 / 存档 | 观察家庭 / 编辑住宅 / 保存与恢复 |

## 在小镇里生活

- **可操控玩家**：漫游、生活、社交与家具布置；也可以切换家庭观察模式。
- **人口和成长**：访客、定居、迁出与回访；NPC 从婴儿经历六个年龄阶段，具备照护、学习、技能、职业、退休和死亡机制。
- **家庭与记录**：亲子、伴侣、监护分别记录；离镇及已故人物仍可查阅家谱与人生档案。
- **透明决策**：每个 NPC 有时序记录；头顶气泡提示新决定，可查看当时需求、已知记忆、合法候选、真实分数和执行结果。
- **本地保存**：SQLite 存档、备份、暂停、失焦冻结和确定性回放。玩家本人保持成年，不自动衰老或死亡。

视觉以旧城港口、低饱和材质与绘画质感为方向，生活机制参考《模拟人生》，氛围参考《极乐迪斯科》。图片源通过 Sub2 制作，三维模型在本地派生；没有分发这些参考游戏的原始素材。

### 实际程序截图

| 玩家与住宅 | 房间布置 |
| --- | --- |
| ![可操控玩家与住宅](docs/screenshots/0.6.2-r1/player-home.webp) | ![家具目录与住宅布置](docs/screenshots/0.6.2-r1/home-furnishing.webp) |

| 当时的决定与状态 | 合法候选与实际 JEV 分数 |
| --- | --- |
| ![NPC 决策时间线](docs/screenshots/0.6.2-r1/npc-decisions.webp) | ![候选行动与真实评分](docs/screenshots/0.6.2-r1/npc-scores.webp) |

| 亲子与人物档案 | 本地引擎和全游戏内存 |
| --- | --- |
| ![普通开局居民的家谱](docs/screenshots/0.6.2-r1/family-tree.webp) | ![本地模型与内存设置](docs/screenshots/0.6.2-r1/local-engine.webp) |

家谱截图展示普通开局已有的家庭关系，不作为模型自然繁衍的长测证据。点击图片可查看原尺寸。

## JEV 如何驱动 NPC

```mermaid
flowchart LR
  S[人物状态与个人已知记忆] --> C[规则筛选合法候选]
  C --> J[本地 NanoJev 评分和选择]
  J --> V[再次核对时效、权限与资源]
  V --> W[执行行动并更新世界]
  W --> H[时序记录、头顶提示、执行结果]
  W --> S
```

NanoJev 在候选中选择行动；人口约束、资源、亲缘、成长和死亡由确定性规则维护。“当时的想法”是根据真实状态整理的说明，模型原始输出是候选分数，不是自由生成的内心独白。没有使用 Claude 或远程生成接口。

## 内存与当前验证

内存统计覆盖 Electron、渲染/图形子进程、本地服务和 JEV 工作进程，使用十进制 GB。

| v0.6.2 实测 | 结果 |
| --- | --- |
| 实际 portable EXE | 17 项启动、操作、重复打开、存读档和退出检查通过 |
| 主启动进程树 | 工作集峰值 **3.472 GB**；私有提交峰值 **4.493 GB** |
| 同时重复打开 | 两个启动树各自工作集峰值之和 **3.538 GB**；第二次未重新加载模型 |
| 图形丢失恢复 | 包内 37 项检查通过，含故障时保存退出和重启 |
| 全进程统计与异常退出 | 6 项通过，强制关闭游戏后无所属服务或模型残留 |

合计提交内存预算为 **8 GB**，**7.5 GB** 提前保护；系统余量不足时暂停、保存并释放模型。工作集另行采样，采样结果不等于每一瞬间的物理内存硬上限。新加载路径节省约 311 MB 词表存储，两组各 84 条数值对照完全一致。[内存细节](docs/MEMORY_BUDGET.md) · [发行证据](docs/RELEASE_0.6.2.md)

**仍有边界：**复杂性格与长期记忆判断尚未达到原定质量门槛；新版本完整长测、全部人口种子、系统级断网、新 Windows 账户与其他硬件兼容性未全部验证。这里发布当前可玩的工程版本，不将设计目标写成已通过的验收结果。[完整状态](docs/IMPLEMENTATION_STATUS.md) · [验证矩阵](docs/VERIFICATION_MATRIX.md)

## 源码与开发

```text
frontend/          TypeScript + Three.js 场景与界面
backend/           世界、人口、导航、存档、决策队列和内存保护
inference/         本地 NanoJev CPU 实现
desktop/           Electron 启停、窗口与本地连接
assets/            随游戏分发的 GLB、材质、肖像和图标
models/nanojev/    模型配置、tokenizer、来源记录（权重在 Release）
tests/             规则、服务、队列与内存边界检查
scripts/           构建、模型获取、窗口验证与截图工具
docs/              需求、设计、验证报告和版本文档
licenses/          第三方代码、模型和数据许可
```

开发使用原生 Windows、Node.js 22.14+ 和 Python 3.13。开始前阅读 [开发与构建](docs/DEVELOPMENT.md)。`npm ci` 后可执行 `node scripts/download-model.mjs` 获取带 SHA256 校验的固定版本权重；这仅发生在开发准备阶段。

Git 保留源码、美术源及衍生资源、README 截图和文档引用的精选验证证据。依赖、缓存、用户存档、原生运行目录、EXE 和大模型权重不进入 Git 历史。本地历史文件均保留，没有因仓库整理删除。

## 文档与许可

[产品需求](docs/PRD.md) · [系统实现](docs/IMPLEMENTED_SYSTEM.md) · [完整成长系统](docs/LIFE_SIMULATION.md) · [决策透明度](docs/DECISION_TRANSPARENCY.md) · [文档索引](docs/README.md) · [贡献说明](CONTRIBUTING.md)

项目代码采用 [MIT](LICENSE)。NanoJev、Qwen3、Electron、PyTorch 及其他依赖保留各自许可；训练数据来源和视觉素材说明见 [第三方声明](licenses/README.md) 与 [模型适配记录](models/nanojev/town-task-adaptation.json)。
