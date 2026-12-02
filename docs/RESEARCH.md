# JEV-NPC 调研、证据与设计依据

版本：0.3。创建日期：2026-09-20。更新日期：2026-09-21。关联：[产品需求](PRD.md)、[人口与成长](LIFE_SIMULATION.md)、[验收方案](ACCEPTANCE.md)、[桌面交付](DESKTOP_DELIVERY.md)、[视觉与素材规范](ART_DIRECTION.md)。

本文采用项目原始仓库、作者论文与官方文档。R01–R08 于 2026-09-20 阅读，R09–R13 于 2026-09-21 补充核对。网页和仓库会继续更新；调研仅包含阅读与部分源码检查，没有运行这些参考游戏，也没有完成 JEV-NPC 的模型或性能实验。后续实际复用代码/权重时需记录具体提交、版本与哈希。

## 1. 参考《模拟人生》的范围

<a id="r01"></a>
### R01：EA《模拟人生 4》官方介绍

- 来源：[The Sims 4 官方介绍](https://www.ea.com/games/the-sims/the-sims-4/FTUE)。
- 官方描述支持的事实：玩家创建和控制人物；人物有外观、性格和愿望；住宅可设计布局与家具；人物可访问场所并参加社交活动。
- 本项目借鉴：人物生活与家庭、住宅可互动性、性格差异、公共场所与玩家介入。
- 本项目自行设计：六项需求数值、九人开局/五家庭/七住宅、动态人口预算、年龄时长、学习/监护/继承规则、地图与验收门槛；不宣称这些是《模拟人生》的原始参数。
- 不作推断：官方游戏采用何种内部决策算法，或其完整内容都能由一个小模型替代。
- 资源处理：参考玩法，不复用官方角色、美术、名称系统、音乐或其他未获得许可的素材。

## 2. 模型与最直接的决策小镇参考

<a id="r02"></a>
### R02：NanoJev

- 来源：[NanoJev 仓库](https://github.com/TianyuCodings/NanoJev)、[模型卡](https://huggingface.co/C-Tianyu/NanoJev)。
- 已阅读的公开实现说明：Qwen3-0.6B 骨干与决策头；支持动态候选 Choice、Boolean 与有序 Score；返回分布，无需输出 token 解码。
- 当前公开训练/评测重点：迷宫、贪吃蛇以及两种 ViZDoom 任务，发布标识包含 `unified-games-v1`。
- 架构依据：可把居民状态和候选行动组织成类型化选择，模型常驻并处理多个独立状态。
- 能力边界：这是社区复现，不能等同官方 TypeSafe JEV 权重，也不能把游戏操作成绩外推为可靠社交、长期规划或自由对话能力。
- 工程限制：候选路径会带来实际计算成本，不能把“批量”理解为任意人口都免费同时推理。

2026-09-20 曾只读检查既有项目的 `C:\dev\sandbox\JEV\models\nanojev\config.json`。相关字段为：`schema_version=nanojev-unified-games-v1`、`model=Qwen/Qwen3-0.6B`、`max_length=8192`、`stage=sft`、`temperature_fitted=false`、`td_enabled=false`。这些只说明当时的既有配置，不是本项目已完成加载的证据；其中训练硬件字段也不能当成本机硬件。

上述配置支持两项谨慎设计：不把偏好分布直接称为动作成功率；不把当前模型视为已经完成长期后果学习。新项目必须独立登记真正使用的权重与适配器版本。

<a id="r03"></a>
### R03：Jev Lab / Hundred

- 来源：[仓库与 README](https://github.com/jammaru/jev-lab)。旧 `jammaru/hundred` 地址会跳转至该仓库。
- 项目描述：像素小镇包含居民需求、工作、金钱、关系和记忆，使用 PixiJS；提供规则、JEV 和回放等路径。
- 本项目参考：把世界模拟与行动决策提供器分离，模型从合法选项选择下一步。
- 不可直接沿用的部分：参考项目是 2D；其 JEV 模式使用云端 TypeSafe 客户端，不满足本项目本地模型约束。默认无密钥的 Rules 模式不等于本地 JEV。
- 规模边界：“100 名 NPC”是项目设计说明，不是对本地 NanoJev 和本机性能的实测承诺。

实际核对的源码：

| 文件 | 可观察到的行为 | 对本项目的启发 |
| --- | --- | --- |
| [jev-provider.ts](https://github.com/jammaru/jev-lab/blob/main/packages/decision-jev/src/jev-provider.ts) | 使用 TypeSafeClient 请求 Choice，错误时规则接管 | 需要独立本地适配器，保留来源和失败信息 |
| [serialize.ts](https://github.com/jammaru/jev-lab/blob/main/packages/decision-jev/src/serialize.ts) | 整理性格、需求、附近人物与记忆，生成行动候选 | 紧凑状态优于无界倾倒完整世界 |
| [should-ask.ts](https://github.com/jammaru/jev-lab/blob/main/packages/decision-jev/src/should-ask.ts) | 在部分社交、资源与事件情境下才询问模型 | 事件触发与规则执行可以分工 |

本项目需要进一步处理独立居民知情范围、玩家命令与异步结果冲突；不能直接照搬共享状态封装后就宣称不存在记忆泄漏。

## 3. 记忆与世界模拟参考

<a id="r04"></a>
### R04：Generative Agents / Smallville

- 来源：[作者仓库](https://github.com/joonspk-research/generative_agents)、[作者论文](https://arxiv.org/abs/2304.03442)。
- 可参考内容：观察、记忆、规划与反思相互作用的架构，以及包含 25 名居民的研究场景。
- 原项目使用生成模型，仓库运行说明要求 OpenAI API key。
- 本项目借鉴个人经历与行为连续性的组织方式；用结构化事件、短计划和可验证聚合满足本地 NanoJev 边界。
- 不宣称替换一个接口就能复现其生成式反思、自由聊天或全部研究结果。

<a id="r05"></a>
### R05：a16z AI Town

- 来源：[a16z-infra/ai-town](https://github.com/a16z-infra/ai-town)、[架构文档](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md)。
- 可参考内容：共享世界状态、模拟循环、居民交谈与记忆的应用组织；界面使用 PixiJS，后端使用 Convex。
- README 支持 Ollama，但使用其他本地聊天/嵌入模型不满足本项目“模型限定 NanoJev”的要求。
- 其部分安装文档涉及 Docker、Windows WSL 路线。本项目不执行这些方式，也不以迁就参考项目为由改变原生 Windows 约束。

<a id="r06"></a>
### R06：Aleria AI Town／曦谷

- 来源：[DavidYz1/Aleria_AI_Town](https://github.com/DavidYz1/Aleria_AI_Town)。
- 可参考内容：Phaser 2D 场景、FastAPI 服务、持久化世界、记忆来源分类、计划复用和行动注册表校验。
- 核心设计价值：模型提出行动，规则校验后才提交世界变化；区分亲历事实和他人陈述。
- 本项目借鉴后端职责划分和记忆来源设计，3D 前端另行构建，模型接入改为本地 NanoJev。
- README 中明确列出的占位或未接通环节不能当作已完成的完整能力；本轮未独立验证其运行效果。

## 4. 3D 运行时与资源依据

<a id="r07"></a>
### R07：Three.js GLTFLoader 官方文档

- 来源：[GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html)。
- 核实事实：支持加载 glTF 2.0；返回场景与动画等内容，压缩扩展按需配合解码器。
- 本项目选择：Three.js＋TypeScript＋Vite 作为本地 3D 前端建议，游戏规则放在独立权威模拟服务。
- 本项目要求：解码器、模型、贴图均本地打包；不把示例里的在线资源路径直接放入产品运行依赖。
- 能力边界：渲染库不会自动提供家庭经济、NPC 记忆、建造模式或完整生活模拟系统。

<a id="r08"></a>
### R08：Khronos glTF 2.0 规范

- 来源：[glTF 2.0 Specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)。
- 参考范围：场景、节点、模型、材质、骨骼、动画及 GLB 容器的通用交换格式。
- 本项目选择：统一导出 GLB/glTF 2.0，并另外维护家具交互点、碰撞代理、资源 ID 与许可来源清单。
- 游戏语义不自动包含在视觉模型内；床的位置、床位容量、预留和睡眠效果必须由本项目数据定义。

## 5. 新增的视觉、桌面交付与素材生产依据

<a id="r09"></a>
### R09：《极乐迪斯科》开发者美术制作说明

- 来源：[From render to paintover](https://discoelysium.com/devblog/2019/01/23/from-render-to-paintover)，官方开发博客，发表于 2019-01-23。
- 可核实内容：手绘背景与实时对象混合；背景构图与固定视角密切相关，角色、可收集物等动态对象采用不同处理。
- 本项目参考：克制而有冲突感的色调、人物肖像、街区生活痕迹与叙事氛围。
- 本项目自行选择：新扁平、极简作为主风格，以大色块、简化形体、少量画笔质感和清晰 UI 形成自己的视觉规则。这不是对原作风格的简单分类。
- 工程推断：可旋转的实时 3D 小镇不能依靠单张固定视角背景完成空间表现，需要真实几何、碰撞与遮挡；肖像和贴花可使用平面图像。
- 资源边界：不使用原作截图、角色、标志或素材作为最终游戏资源，也不要求生成对现有角色的近似复制。

<a id="r10"></a>
### R10：Electron 官方桌面分发、进程与路径文档

- 来源：[应用分发](https://www.electronjs.org/docs/latest/tutorial/application-distribution)、[安全建议](https://www.electronjs.org/docs/latest/tutorial/security)、[app API](https://www.electronjs.org/docs/latest/api/app)。
- 可核实内容：Electron 应用可以携带运行时与应用资源进行分发；渲染进程权限、上下文隔离和 preload 接口需要明确设计；应用提供用户数据路径设置和单实例锁等能力。
- 本项目选择：Electron 主进程管理原生后端与模型进程，渲染进程呈现 Three.js 场景，受限桥接传递游戏输入和状态。
- 路径区别：Electron 默认 `userData` 建立在平台的应用数据路径上；本项目指定 `%LOCALAPPDATA%\JEV-NPC`，需要由应用主动配置，不能写成 Electron 的默认行为。
- 能力边界：Electron 不会自动打包 Python、PyTorch、模型权重或游戏素材，也不自动保证断网可运行。完整依赖随包交付和断网验证属于本项目责任。
- 本项目中的进程沙盒/权限隔离是桌面应用安全机制，不是调度 Docker、WSL、Windows Sandbox 或其他虚拟化环境。

<a id="r11"></a>
### R11：PyInstaller 原生后端分发

- 来源：[Operating Mode](https://pyinstaller.org/en/stable/operating-mode.html)。
- 可核实内容：可收集解释器和应用依赖，使目标用户无需预装 Python；构建受目标操作系统影响；动态导入或额外资源可能需要显式声明。
- 本项目建议：先在原生 Windows 验证目录式冻结，再由 Electron 安装包携带后端目录、原生库与模型资源。
- 选择理由：目录式布局便于检查 DLL、动态模块与模型文件，避免把一次性打包成功误认为已解决大型模型加载和启动问题。
- 尚未验证：NanoJev、PyTorch、Transformers 与当前驱动组合的冻结结果、首启时间、体积和 CPU/GPU 路径。实施阶段必须用实际安装包验证。

<a id="r12"></a>
### R12：用户指定的 Sub2 图像生产技能

- 来源：[sub2-image-gen / SKILL.md](C:/Users/carzy/.codex/skills/sub2-image-gen/SKILL.md)，本机技能说明；本轮完整读取说明，未读取带密钥的脚本正文，未发起生图请求。
- 已核对的流程：使用指定脚本经配置的本地网关请求图像，默认模型 `gpt-image-2.5`，默认 1024×1024、高质量 PNG；生成后检查文件与图像内容，不静默切换提供者或模型。
- 本项目要求：缺失视觉素材统一由该流程生成设计、肖像、贴图和图标等源图；原图、提示词、资源身份及派生关系留在项目内。
- 能力边界：图像输出不能直接充当可行走的 3D 网格、骨骼、动画、字体文件或音频。需要的三维资源由生成设计在本机完成建模、材质映射、绑定与动画，并记录来源。
- 网络边界：本地网关地址不代表图像模型在本机推理，素材生产可能调用上游服务；这是用户指定的制作环节。发布后的游戏不携带网关密钥，不调用生图服务，模型决策和游戏运行保持本地离线。

<a id="r13"></a>
### R13：electron-builder Windows 安装包

- 来源：[electron-userland/electron-builder](https://github.com/electron-userland/electron-builder)，上游仓库与 README。
- 可核实内容：支持 Windows NSIS 安装器、NSIS 网页安装器与便携式等分发目标。
- 本项目建议：评估完整离线 NSIS 安装程序；不选取启动后才下载内容的网页安装器来满足“完整离线包”。
- 尚未验证：最终依赖版本、安装程序大小限制、是否需要分卷、签名及更新策略。工具支持某种目标不代表本项目已经产出该目标。

## 6. 事实、推断与本项目选择的区别

| 结论 | 性质 | 后续要求 |
| --- | --- | --- |
| 有项目把 JEV 的 Choice 用于小镇下一行动 | 源码可核实事实，见 R03 | 可参考接口分工，不当作本地证明 |
| NanoJev 提供本地开放权重和决策接口 | 上游资料事实，见 R02 | 本项目需要真正加载并校验身份 |
| 可将同样的决策模式用于 3D 小镇 | 工程推断：世界表现与决策接口可分离 | 通过 3D 切片与完整场景验证 |
| 当前 NanoJev 能稳定表现性格和记忆 | 未验证假设 | G0 成对实验与长期行为测量 |
| 九人开局、5 家庭/7 住宅、常住 NPC 规划上限 16＋访客 4 | 本项目产品默认值，尚未实测 | 动态人口、21 人压力档与住房/照护验证 |
| 系统树与 NPC 出生/完整成长/死亡，固定玩家豁免 | 用户新增硬要求，具体机制为本项目设计 | 按 LIFE_SIMULATION.md 与跨代用例验证 |
| 当前 NanoJev 能可靠处理学习/照护/育儿/迁居 | 未验证假设，不可由原游戏操作成绩推导 | 独立 G0-L 与真实双向互动验证 |
| Electron＋Three.js＋本地 Python/SQLite 适合本项目 | 技术选择建议；Electron 为用户要求 | 锁定原生 Windows 依赖并完成安装包集成验证 |
| 参考《极乐迪斯科》并采用新扁平极简风 | 用户方向与本项目视觉设计，见 R09 | 用实际可旋转场景和 UI 验收，不能仅展示概念图 |
| Sub2 可产出最终可用的三维角色和骨骼动画 | 不成立；当前技能是图像生产能力，见 R12 | 源图后必须完成三维派生与游戏内验证 |
| 安装包能在无开发环境的 Windows 直接离线游玩 | 交付目标，尚未实测 | 原生 Windows、断网首启、动态人口与全龄素材验收 |
| 本机可以流畅运行百人实时 NanoJev | 本轮无证据 | 不列为承诺，必须逐档性能测试 |

## 7. 本轮边界与后续资料规则

两轮联网阅读均通过搜索/网页读取工具完成，没有创建浏览器标签页，没有使用 Docker、WSL、其他虚拟化环境或启动参考项目。2026-09-20 仅只读检查既有 JEV 模型配置；2026-09-21 仅更新需求文档并读取指定技能说明，没有生成图片、构建游戏或安装依赖。所有本项目文档写入 JEV-NPC。

初版采用游戏规划技能中的模拟/渲染分离、3D 资源格式、相机与 UI 边界组织需求；0.2 使用 `frontend-design` 细化视觉，并按指定 `sub2-image-gen` 定义素材流程。0.3 使用 `game-studio` 与 `web-game-foundations` 的状态所有权、时钟、持久化与资源边界指导人口和成长设计。技能建议不替代用户要求。

0.3 是依据用户新要求进行的产品/系统设计，本轮没有新增联网调研。两层系统树、六阶段年龄、61 游戏日寿命、迁移/生育预算、技能阈值、教育与遗产规则均为本项目选择，不能写成模型已内置能力、真实生理参数或现有游戏原版机制。新增人物外观采用制作阶段生成的有限模块在离线运行时组合，不能暗中引入在线图片生成。

后续引用新项目时，应记录原始链接、阅读日期、适用部分和局限；实际复用时另记录提交与资源许可。遇到演示、回放、规则替身和真实模型运行时必须分别描述，不混为同一类证据。
