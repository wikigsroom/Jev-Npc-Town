# 0.6 构建候选与验证

本页保留 0.6.0 历史身份；当前版本见 [0.6.2 发行记录](RELEASE_0.6.2.md)。

2026-09-23。最新 0.6 Windows portable EXE 已通过实际中文/空格路径启动、游玩和退出十项检查。包含家谱档案、成人床位修复和 60 FPS 绘制预算；九项资源审计、55 项包内家谱、六项操作与六项内存/退出检查也已通过。完整长测与模型质量门槛仍未全部完成。0.5 文件和历史结果继续保留各自身份。

## 本轮内容

保留同一 NanoJev 和 v5 发行权重，增加自主帮助/邀请的合法候选与对象相关记忆、完整家庭孕育迁出、镇外出生和监护、原身份回访、格式 2 存档保护、保存故障后的暂停和重试。JEV 的完整幅度与小幅校准实验均有未解决的质量缺口，没有进入新构建。

继续执行整个游戏的 10 GB 内存要求：Windows Job 合计提交硬预算 8 GB，7.5 GB 提前保护，200 ms 采样整个所属进程树，系统余量不足时暂停、保存并释放 JEV。提交硬预算与物理工作集口径不同，不能把采样峰值当作每一瞬间的工作集硬上限。

## 最新冻结目录

[资源清单](evaluations/integrity-0.6-profiles.json) SHA256 `98538e243a45d279fc08914e680408713d84827f04863d6de00588e556547dbe`。后台 41,032,418 字节，SHA256 `1d4c4e22af3f8d74b8a392ead87b735d1efb3507e5166de3ef1e1825ce2be053`；界面为 `index-BRs7Q0zw.js` / `index-PWdQ9DFx.css`。[九项资源审计](evaluations/release-audit-0.6-profiles.json)核验 2807 个文件、1,731,620,369 字节，许可证和 v5 权重身份正确，没有打入制作网关、训练数据或玩家存档。

[111 项源码规则与服务检查](evaluations/life-unit-0.6-profiles.xml)通过。[包内家谱窗口](evaluations/family-release-0.6/report.json)使用受限 PATH、真实 CPU JEV、预设家庭存档，55 项通过；24 轮往返后回收堆增加约 0.10 MB。实际两次 JEV 选择均约 3.94 秒、零模型错误；完整日志峰值工作集 3.739 GB、私有提交 4.403 GB、Job 提交 5.201 GB。全部所属进程已退出。详情和预置场景边界见 [家谱记录](FAMILY_ARCHIVE.md)。

[新版实际操作](evaluations/regression-window-0.6-profiles/report.json)六项通过，100 次移动输入 P95 **77.612 ms**，最小化冻结、恢复保持暂停、1280/1920 宽度的 130% 字体布局通过。8 次真实 JEV 选择被采用、2 次过期丢弃、零模型错误；[3016 步回放](evaluations/regression-window-0.6-profiles/replay-verification.json)完整状态哈希一致，回放不推理。含退出阶段的 66 行内存日志峰值为工作集 **3,824,562,176**、私有提交 **4,732,878,848**、Job 提交 **5,178,519,552** 字节。

[新版全进程与强制退出](evaluations/memory-0.6-profiles/window/report.json)六项通过，实际游戏主进程退出后没有遗留服务或模型；28 行完整内存日志峰值工作集 **3,622,502,400**、私有提交 **4,604,149,760**、Job 提交 **5,193,957,376** 字节。已查看实际内存设置和操作截图，全部本项目窗口与进程关闭；没有关闭无关应用。

新单文件 **1,404,737,346 字节**，SHA256 `812d946db4ef452e4833f588822dffae081a22ebfc1b199b36060c7bf0fc1045`，[0.6.0 发行清单](evaluations/release-manifest-0.6.0.json)登记 30 个源文件，先前独立 [候选清单](evaluations/release-manifest-0.6-profiles.json)也保留。首次提取因磁盘不足未启动游戏，[失败报告](<evaluations/portable-中文 路径-0.6-profiles/FAILURE.md>)没有覆盖。测试脚本增加至少 3 GB 的提取前余量检查与 256 MB 提取停止线。

磁盘余量随后恢复，重新启动前实际可用 **6,465,806,336 字节**。使用新的压缩临时目录、受限 PATH、清空开发 Python 和模型 API key 环境，[实际 EXE 十项检查](<evaluations/portable-中文 路径-0.6-profiles-r1/report.json>)全部通过。61.53 秒就绪，三次真实 JEV 采用耗时约 3.31–3.87 秒、零模型错误；移动、决策原始分数、中文姓名存读档、数据随 EXE 与正常退出均通过，无渲染错误或外部页面请求。[715 次独立采样](<evaluations/portable-中文 路径-0.6-profiles-r1/complete-process-memory.json>)覆盖解压到退出，完整进程树峰值工作集 **3,684,745,216 字节**、私有提交 **4,358,909,952 字节**，游戏 Job 提交峰值 **5,165,412,352 字节**。已检视三份实际界面截图，未强制收尾；包装器正常移除自己本次成功提取的运行目录，玩家测试存档保留。

最新目录 21/7142 连续测试完成预热后因失焦在 87 秒中断，[记录](evaluations/realtime-0.6-profiles-7142/CONTINUATION.md)保留。增加原生焦点诊断后的[第二次尝试](evaluations/realtime-0.6-profiles-7142-r1/CONTINUATION.md)在预热阶段收到原生 blur，随后暂停；窗口仍可见且未最小化，没有模型错误或崩溃。两次 9 人组均未开始，均不算完整长测；没有改变游戏暂停规则。

另外完成同一 JEV 的 [CPU INT8 筛查](evaluations/quantization-0.6/ASSESSMENT.md)：占用和耗时降低，但部分必要行为退步，因此不采用。发行源码、权重与本页 EXE 均未因实验修改。

## 早期 0.6 候选证据

下表及随后连续运行均对应各自历史清单，不能自动解释为最新家谱目录的重复验收。

| 检查 | 结果 |
| --- | --- |
| [源码规则与实际服务](evaluations/life-unit-0.6-storage.xml) | 当前冻结候选对应 91 项通过，组装前仅另改界面版本文字；前端完整构建通过。后续源码床位修复另计 |
| [新人口规则长程](evaluations/long-life-0.6-r1/CONTINUATION.md) | 三个种子各 244 日；出生 49/51/45，镇外出生 1/3/0，后续世代 22/28/17；不加载模型 |
| [运行资源审计](evaluations/release-audit-0.6.0.json) | 2807 个运行文件、1,731,601,185 字节，全部哈希一致；v5 权重身份与许可通过 |
| [实际决策与六龄窗口](evaluations/rework-release-0.6.0/report.json) | 13 项通过，8 次真实选择被采用、零模型错误；显示准确的气泡记录、原始候选和分数、状态快照与读档分支；六龄截图齐全 |
| [整个进程树与强制退出](evaluations/memory-0.6.0/window/report.json) | 6 项通过，包含 Electron、图形/工具、后台与模型，工作集峰值 3.640 GB；强制退出后所属服务和模型全部退出 |
| [内存压力恢复](evaluations/memory-0.6.0/protection-report.json) | 10 项通过。注入低系统余量后，服务与模型从约 2.878 GB 降到 31.6 MB，保存暂停，手动重载同一小镇并继续推理；未耗尽真实主机 |
| [实际窗口操作](evaluations/regression-window-0.6.0/report.json) | 6 项通过，100 次移动输入 P95 83.774 ms，最小化冻结、恢复仍暂停，1280/1920 宽度与 130% 字体可见；模型零错误 |
| [记录回放](evaluations/regression-window-0.6.0/replay-verification.json) | 2905 步完整状态哈希一致，回放不重新调用模型 |

决策/六龄窗口的 [最终内存日志](evaluations/rework-release-0.6.0/JEV-NPC-data/logs/memory.jsonl)覆盖该窗口后续加载 21 人场景，总工作集累计峰值 **3,775,545,344 字节**，私有提交峰值 4,476,616,704 字节，Job 提交峰值 5,208,223,744 字节。报告中较早截取的 3.756 GB 不包含最后六龄截图阶段。全部短时测试窗口已按各自流程关闭；多种子连续测试另计。

已检视城镇与决策截图，三维场景和面板正常显示。帧时间 P95 约 9.2–9.4 ms 是上述短时窗口样本，不能代替完整连续压力结果。G0、系统级断网、新 Windows 账户与跨设备兼容性仍未全部通过。

未限帧候选首组 21/2301 完成 1873.37 秒、工作集峰值 3.993 GB、零模型错误，但采用率 350/501（69.86%）低于 70%，整组未通过；推理 P95 7.472 秒。之后主动正常关闭该候选以验证限帧优化，9 人片段约 36 秒、其余四组未开始，均不计通过。详见 [完整记录](evaluations/realtime-0.6.0/CONTINUATION.md)。

连续测试开始后，源码新增[在途决策与入住检查](PENDING_LIFE_AND_HOUSING.md)，修复首次入住未核验成人床的问题；完整 100 项规则与服务检查通过。**当时的连续运行候选不含这条后续修复**，没有在长测中替换运行文件；当前最新目录已经包含。

源码随后加入[60 FPS 绘制预算](RENDER_BUDGET.md)，只限制三维绘制，保留现有输入和状态同步频率。旧窗口退出后已将该前端组装为对照候选，资源清单 SHA256 `1ebcbcfefae9a27deaf2784602e2feb4ea0f82a93c1affec71282e46af2bc39e`，[九项审计](evaluations/release-audit-0.6-rendercap.json)通过。后台与模型资源逐字保持一致，床位修复仍未冻结。对照候选窗口六项通过、100 次输入 P95 78.228 ms、2934 步回放一致；重新准备初始场景后的 21 人完整对照完成 1880 秒，工作集峰值 3.964 GB、模型错误零、采用率 70.64%，十项连续运行检查通过。推理 P95 6.758 秒仍高于 5 秒目标，其他种子未完成；[具体条件](evaluations/realtime-0.6-rendercap-r1/CONTINUATION.md)与未合格片段均保留。

## 构建身份与剩余步骤

开发态家谱窗口先完成 55 项检查，完整会话工作集峰值 3.698 GB；随后才一起冻结后台与前端，得到上方最新目录。新后台提供按需档案接口，开发启动支持项目内独立数据路径；打包态忽略开发路径参数。源码窗口与包内窗口保留不同报告。

首次未限帧资源清单 SHA256 为 `0a685207b88f747d927f41ccbdc4a4c414a741e74b03dc11323016d2255cbdd1`，保存在 [候选 1 清单](evaluations/integrity-0.6-candidate1.json)；其界面包为 `index-C1BqQgvs.js`。早期限帧候选使用上述 `1ebcbcf...` 清单，保存在 [限帧清单](evaluations/integrity-0.6-rendercap.json)，界面为 `index-BNsN9DMj.js`。两者均使用 `index-D0EKfQQZ.css`，冻结后台 SHA256 均为 `6b0483c9a3a57e8fe90d0c504da565a210e8aa363bb7215abd0069e7085fa95c`。旧 0.5 清单在 [发行身份](evaluations/release-manifest-0.5.0.json)与 [资源清单](evaluations/integrity-0.5.0.json)独立保留。

C 盘此前空间不足；[资源共享与透明压缩](BUILD_RESOURCE_SHARING.md)恢复构建空间，之后磁盘可用量又恢复，已完成新单文件解压、运行与身份登记。临时 CUDA 依赖和此前失败提取目录未删除，待确认清理不再是验证前提。连续运行和质量门槛继续单独验收。
