# JEV-NPC 文档入口

最新 [0.6.2 Windows portable EXE](../dist/JEV-NPC-Portable-0.6.2-x64.exe)已通过 17 项实际检查，包含重复打开、移动、决策详情、存读档和正常退出。全游戏主启动树工作集峰值 **3.472 GB**；第二次启动没有重复加载模型，两个树各自峰值相加为 **3.538 GB**。另有 37 项包内图形恢复和 6 项内存/异常退出检查通过，详情见 [发行记录](RELEASE_0.6.2.md)。

新版[嵌入存储优化](EMBEDDING_STORAGE.md)减少约 311 MB 常驻权重存储，两次 84 条原始输出对照精确一致。继续保留 8 GB 合计提交预算、7.5 GB 提前保护和系统低余量保护。旧 EXE、存档与证据保留，旧 0.6.1 原生目录已归档并重新核对全部文件。

更新时间：2026-09-23。旧 0.6.1 的 [1888 秒连续运行](evaluations/realtime-0.6.1-7142/CONTINUATION.md)工作集峰值 3.959 GB、零模型错误，保留其原版本身份。新版本完整长测、复杂人格与长期记忆质量等仍有缺口，实际完成状态见 [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md)。

项目为以 **Electron 打包交付 Windows 的 3D 生活模拟游戏**，参考《模拟人生》的生活机制。开局包含 1 名可操控玩家与 8 名 NPC，人口随后持续流动，NPC 具备出生、照护、学习、职业、退休和死亡的完整代际系统；固定玩家不自动迁出、生育、衰老或死亡。最新美术以《极乐迪斯科》的旧城氛围、成熟人物与绘画质感为方向，界面保持极简。

产品运行时完全本地，决策模型沿用社区 NanoJev。制作阶段所有缺失视觉素材使用指定 `sub2-image-gen` 技能生成图像源，必要的三维资产继续在本地派生；成品随游戏打包，不把素材网关带入运行时。项目根目录为 `C:\dev\sandbox\JEV-NPC`，后续文档统一保存在本目录。

## 阅读顺序

| 文档 | 内容 | 用途 |
| --- | --- | --- |
| [PRD.md](PRD.md) | 完整产品需求、玩法、3D 世界、NPC、模型边界、架构、数据、非功能要求、阶段计划 | 产品与实施主依据 |
| [LIFE_SIMULATION.md](LIFE_SIMULATION.md) | 小镇/NPC 两层决策树、访客/迁居、出生到死亡、成长/教育/职业、监护/家谱与玩家例外 | 人口与完整成长的实施依据 |
| [DESKTOP_DELIVERY.md](DESKTOP_DELIVERY.md) | Electron 安装包、内置推理环境、启动退出、用户存档、离线升级与干净环境验证 | Windows 用户可直接游玩的交付依据 |
| [ART_DIRECTION.md](ART_DIRECTION.md) | 新扁平/极简方向、参考取舍、色板、UI、Sub2 素材清单与 3D 派生 | 视觉和素材生产依据 |
| [ART_REWORK.md](ART_REWORK.md) | 最新绘画旧城、自然人物比例、分区与表面材质 | 0.5 美术要求，冲突时取代旧扁平几何优先级 |
| [DECISION_TRANSPARENCY.md](DECISION_TRANSPARENCY.md) | 每位 NPC 的时序记录、头顶提示、事实和评分、执行结果、存档分支 | 0.5 决策可观察性要求 |
| [DECISION_INPUT_REWORK.md](DECISION_INPUT_REWORK.md) | 自主社交候选、目标相关记忆、69 项初始源码检查与已完成的 v6 实验 | 决策输入改进已在 0.6 EXE；实验权重未部署 |
| [OUTSIDE_LIFE_IMPLEMENTATION.md](OUTSIDE_LIFE_IMPLEMENTATION.md) | 孕育迁出、镇外出生/监护/低频成长、原身份回访与格式 2 存档保护 | 0.6 生命周期源码、87 项规则及三个 244 日种子证据 |
| [STORAGE_RECOVERY.md](STORAGE_RECOVERY.md) | 保存失败的暂停、槽位保留、决策缓冲、重试和录制中断 | 已进入 0.6，故障分支有 91 项规则与实际服务检查 |
| [MEMORY_BUDGET.md](MEMORY_BUDGET.md) | 全进程 10 GB 预算、Windows 硬限制、低余量暂停恢复与实际内存报告 | OOM 修复与资源约束 |
| [GRAPHICS_RECOVERY.md](GRAPHICS_RECOVERY.md) | 画面丢失后阻止盲目继续、清理输入、恢复和保存退出 | 0.6.1 包内 35 项恢复检查通过，便携解压测试另计 |
| [RENDER_BUDGET.md](RENDER_BUDGET.md) | 60 FPS 绘制预算、实际输入延迟、回放与相同人口场景对照 | CPU 开销优化及完整测试边界 |
| [PENDING_LIFE_AND_HOUSING.md](PENDING_LIFE_AND_HOUSING.md) | 迟到决策、最后空宅争用、孕育名额与成人床位 | 100 项源码检查；床位修复已进入最新冻结目录 |
| [FAMILY_ARCHIVE.md](FAMILY_ARCHIVE.md) | 可点击家谱、独立监护、历史人物与分页人生记录 | 111 项规则、55 项包内窗口；全程工作集峰值 3.739 GB |
| [RELEASE_0.6.2.md](RELEASE_0.6.2.md) | 当前便携 EXE、无损存储优化、重复启动与内存复核 | 实际 EXE 17 项、包内恢复 37 项、内存/异常退出 6 项通过 |
| [RELEASE_0.6_CANDIDATE.md](RELEASE_0.6_CANDIDATE.md) | 历史 0.6.0 运行目录、单文件与内存复核 | 原版本证据独立保留 |
| [BUILD_RESOURCE_SHARING.md](BUILD_RESOURCE_SHARING.md) | 相同运行资源逐文件核验与 NTFS 复用、透明压缩及新冻结身份 | 保留所有路径/内容，为后续打包恢复空间 |
| [ACCEPTANCE.md](ACCEPTANCE.md) | 需求追踪、模型评估、功能场景、离线与性能验收 | 设计目标与用例定义 |
| [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) | 实际实现、已测证据和未达标项目 | 当前状态 |
| [MODEL_ADAPTATION.md](MODEL_ADAPTATION.md) | 本地 NanoJev 适配、数据来源、开发/测试区别 | 模型能力边界 |
| [PLAYER_GUIDE.md](PLAYER_GUIDE.md) | 启动、操控、日常生活、成长、存档与已知限制 | 直接游玩 |
| [IMPLEMENTED_SYSTEM.md](IMPLEMENTED_SYSTEM.md) | 当前两层树、运行边界与代码结构 | 实际实现原理 |
| [VERIFICATION_MATRIX.md](VERIFICATION_MATRIX.md) | 80 项用例逐条证据及缺口 | 不将部分检查当成全部通过 |
| [RESEARCH.md](RESEARCH.md) | 官方资料、开源项目、证据边界、设计选择依据 | 区分公开事实和本项目设计 |

## 文档约定

- **已确认约束**：来自用户要求，实施时必须满足。
- **设计默认值**：开局 1 玩家＋8 NPC、5 家庭/7 住宅（2 空宅），常住 NPC 目标 8～12、规划上限 16、另有 4 访客，以及 61 游戏日最大自然寿命等是可调基线；并非用户逐项指定。系统决策树、持续人口流动、完整成长与玩家例外均为明确要求。
- **待验证假设**：模型决策质量、推理速度、人口规模等，需要实测，不视为已实现能力。
- **P0**：首个可验收版本的必要内容；**P1**：生活模拟增强；**P2**：后续探索。
- 需求编号在主文档中定义，验收文档引用同一编号。后续变更应同步两份文档与变更记录。
- 文档中的指标是目标或判定规则，实际结果单独登记；失败与未测项目不能自动变为已通过。

## 本轮交付范围

已从需求文档推进到原生 Electron 游戏、本地模型适配、指定来源素材生产和 Windows portable 构建。旧 JEV 项目只读使用；新代码、模型副本、素材、测试和打包产物均位于 JEV-NPC。发行验证与模型质量边界持续记录在状态页。

## 变更记录

| 日期 | 版本 | 变更 |
| --- | --- | --- |
| 2026-09-20 | 0.1 | 从此前讨论的 2D 小镇调整为 3D 生活模拟小镇；建立项目独立文档、分期范围、NanoJev 适配与验收要求 |
| 2026-09-21 | 0.2 | 增加 Electron Windows 交付、玩家直接操控、新扁平/极简与《极乐迪斯科》参考、Sub2 素材生产；同步规模、架构和验收 |
| 2026-09-21 | 0.3 | 增加系统树、动态人口、NPC 出生/完整成长/死亡及玩家例外；基础成长提升为 P0，补充全龄素材、家谱/监护与跨代验收 |
| 2026-09-21 | 0.4 | 实现原生 Electron 三维生活小镇、本地 NanoJev v5 任务适配、指定来源素材、完整代际规则和自包含 portable EXE；记录实际验证与尚未达成的质量目标 |
| 2026-09-21 | 0.5 | 重做旧城街区、材质、人物与六龄肖像；增加每位 NPC 的可分页决策档案、可点击头顶提示、事实与原始评分、跨存档分支隔离；重新构建并验证发行包 |
