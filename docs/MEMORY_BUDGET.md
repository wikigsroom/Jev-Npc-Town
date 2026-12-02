# 10 GB 内存预算

最新 [0.6.2 便携 EXE](RELEASE_0.6.2.md)已完成 17 项实际启动与游玩检查。[873 次独立采样](<evaluations/portable-中文 路径-0.6.2-r1/complete-process-memory.json>)覆盖解压到退出，全游戏主启动树工作集峰值 **3.472 GB**、私有提交 **4.493 GB**、游戏 Job 提交 **4.894 GB**。第二次打开使用独立提取目录，正常返回且没有替换原模型；第二启动树工作集峰值 0.066 GB，两个树各自峰值之和为 **3.538 GB**，私有提交之和 **4.521 GB**，是保守上界而非同时采样值。没有模型错误、页面错误或内存保护触发。

0.6.2 的[原始嵌入存储](EMBEDDING_STORAGE.md)节省 311,164,928 字节权重存储，两次 84 条分数/概率对照完全一致。冻结目录 [37 项图形恢复](evaluations/graphics-recovery-0.6.2/report.json)通过，完整日志工作集峰值 **3.424 GB**、私有提交 **4.193 GB**、Job 提交 **4.914 GB**；另有 [6 项全进程与异常退出](evaluations/memory-0.6.2/window/report.json)通过，完整日志分别为 **3.339 / 4.028 / 4.927 GB**，强制关闭实际主进程后没有残留服务或模型。以下旧版长测保留原版本身份，不自动转移为 0.6.2 长测。

最新 0.6.1 的 [7142 连续运行](evaluations/realtime-0.6.1-7142/CONTINUATION.md)已完成：预热后 1888 秒、十项检查通过。1859 行完整日志覆盖启动至正常退出，全游戏进程树工作集峰值 **3.959 GB**、私有提交 **4.782 GB**、Job 提交 **5.221 GB**，零模型错误及内存保护触发。21 人运行超过 30 个实际分钟，最后约一分钟因三人正常迁出降至 18 人；不是整场固定 21 人。该组推理 P95 4.832 秒，其他种子与单文件提取另计。

0.6.1 的[实际图形故障恢复](GRAPHICS_RECOVERY.md)已完成 35 项包内检查；完整 54 行日志工作集峰值 3.732 GB、私有提交 4.478 GB、Job 提交 5.220 GB。测试涵盖三轮恢复、第四次故障期间保存退出和重启。0.6.1 单文件因磁盘不足尚未完成提取；该次包装器约 19 MB 不算游戏内存证据。下方 0.6.0 实际便携报告继续保留原版本身份。

用户要求完整 JEV-NPC 不超过 10 GB。本页使用十进制 GB（1,000,000,000 字节），统计 Electron 主进程、渲染/图形/工具子进程、本地服务及实际 JEV 推理进程。实现使用原生 Windows。

最新 **0.6 单文件 EXE 已完成实际验证**：[中文/空格路径十项检查](<evaluations/portable-中文 路径-0.6-profiles-r1/report.json>)通过。[715 次独立采样](<evaluations/portable-中文 路径-0.6-profiles-r1/complete-process-memory.json>)覆盖解压、实际 JEV、移动、决策详情、存读档到正常退出，全部所属进程工作集峰值 **3.685 GB**、私有提交峰值 **4.359 GB**，游戏 Job 提交峰值 **5.165 GB**。没有模型/渲染错误，没有强制结束。EXE SHA256 `812d946db4ef452e4833f588822dffae081a22ebfc1b199b36060c7bf0fc1045`。

最新 0.6 运行目录包含家谱、床位修复与 60 FPS 绘制预算，[包内家谱窗口](evaluations/family-release-0.6/report.json)55 项通过。含退出阶段的完整日志记录全进程工作集峰值 **3.739 GB**、私有提交 **4.403 GB**、Job 提交 **5.201 GB**；全部所属进程退出。资源清单 SHA256 为 `98538e243a45d279fc08914e680408713d84827f04863d6de00588e556547dbe`，单文件验证另计。

同一最新目录的 [操作窗口](evaluations/regression-window-0.6-profiles/report.json)六项通过，100 次输入 P95 77.612ms，3016 步回放一致；完整会话工作集峰值 **3.825 GB**，私有提交峰值 **4.733 GB**。[内存与异常退出](evaluations/memory-0.6-profiles/window/report.json)六项通过，统计涵盖全部 Electron、服务和模型进程，强制退出后无残留。0.6 首次提取因磁盘不足未启动模型，该次失败保留；空间恢复后的单文件通过结果单独记录如上。新目录 21/7142 的短时失焦中断片段峰值 3.843 GB，不计 30 分钟通过。

此前 0.6 候选的复核见 [构建候选](RELEASE_0.6_CANDIDATE.md)：实际决策与六龄窗口累计工作集峰值约 **3.776 GB**，进程覆盖/强制退出六项和压力恢复十项均通过。100 次移动输入 P95 83.774ms、2905 步回放一致；这些历史结果保留各自源码身份。

0.6 未限帧 21 人首组随后完成 1873 秒，整个游戏工作集峰值 **3.993 GB**、私有提交峰值 **4.893 GB**、Job 提交峰值 **5.208 GB**，模型错误为零；内存门槛通过，但采用率 69.86% 未达到 70%，不将整组记为通过。下一候选增加[60 FPS 绘制预算](RENDER_BUDGET.md)，短时窗口全进程工作集峰值 3.826 GB，100 次输入 P95 78.228ms。

限帧 21/2301 完整对照已完成 **1880 秒**，十项连续运行检查通过，工作集峰值 **3.964 GB**、私有提交峰值 **4.779 GB**、Job 提交峰值 **5.213 GB**。零模型错误、采用率 70.64%；推理 P95 6.758 秒仍高于另列的 5 秒目标。结束截图与保存后的全部内存日志仍为相同峰值，窗口、后台与模型正常退出，无所属进程残留。[完整记录](evaluations/realtime-0.6-rendercap-r1/CONTINUATION.md)保留初始场景核验和中断尝试；这是较早限帧构建的对照。最新单文件已单独完成上述实际启动/游玩，其他种子完整长测仍未完成。

## 限制与恢复

后续[家谱源码窗口](FAMILY_ARCHIVE.md)55 项检查通过。档案只保留当前人物和当前页，关闭即释放；24 轮往返后回收的 JS 堆增加约 0.16 MB，全会话工作集峰值 **3.698 GB**、私有提交峰值 **4.389 GB**、Job 峰值 **5.181 GB**，实际 JEV 零模型错误。该功能未增加模型或扩大任何预算；这是短时原生源码证据，不替代冻结目录和单文件的长测。

- Windows Job Object 的**合计提交内存硬预算为 8 GB**，预留 2 GB 余量，并从预算扣除绑定前的私有内存。已进入 Chromium 沙箱的启动子进程使用独立 0.5 GB 分组，其额度从主组扣除，合计不变。后续子进程继承所属分组。
- 每 **200 ms** 统计全部分组的私有提交内存与工作集，同时读取系统可用物理内存、剩余提交空间。工作集包含映射与共享页，不能仅用 Electron 渲染进程代表整个游戏。
- 游戏私有内存或工作集合计达到 **7.5 GB**，或系统物理余量不足 **1.5 GB**、提交余量不足 **2 GB**，即暂停、取消待执行决策、释放本次模型进程树并保存。
- 加载或重载前，系统物理余量和提交余量分别至少 **6 GB**，游戏既有占用不得超过 2 GB；否则不创建推理进程，展示原因和重试入口。
- 推理分配内存失败也触发保护。回收包含 Windows 虚拟环境启动器背后的实际 Python 子进程。保护后不自动循环重载、不自动恢复时间；玩家释放其他应用占用后手动重载，原小镇保持暂停。
- 启动时按父子关系及 Windows 创建时间识别所属进程；旧进程记录中的父 PID 被新游戏进程复用时，旧进程不会被归入、限制或计入游戏。独立便携采样器同时保留进程句柄，防止采样期间 PID 身份混淆。

硬限制口径是**提交内存**；物理工作集另行监测。200 ms 采样峰值不能当作每一瞬间的内核工作集上限。日志还保留 Windows 进程峰值和 Job 峰值。独立显存不计入系统内存。

依据：[Windows Job 内存限制](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information)、[分组与继承](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject)、[指标口径](https://learn.microsoft.com/zh-cn/windows/win32/memory/memory-performance-information)。

## 实际优化

使用 safetensors 直接读取，每次处理一个张量、及时释放源数据，减少 F16 源权重与 FP32 权重同时驻留。0.6.2 源码进一步直接保留嵌入表的原始 F16 存储，查出的向量再转回 FP32。仍使用原本的本地 NanoJev、FP32 计算和小镇适配权重，没有引入有损量化或更换模型。

长输入的候选评估分批，共享上下文缓存；最后仍将所有候选的特征共同送入集合注意力决策头，没有删去候选或静默截断状态。普通短输入维持完整候选批次。人物独立骨骼纹理在销毁时回收，共享网格与材质继续复用。模型最多三个真实在途任务；完整决策历史存于 SQLite。内存日志轮转，每份不超过 2 MB、保留两份备份。

## 源码验证

- [旧加载器](evaluations/memory-0.5/model-reference.json)与[新加载器](evaluations/memory-0.5/model-optimized.json)顺序比较：JEV 单进程 Windows 工作集峰值从 **3.895 GB** 降到 **2.753 GB**；三组输入 logits 最大差为 **0**。这验证数值一致性，不代表决策质量达标。
- [保护流程](evaluations/memory-0.5/protection-report.json) **10 项通过**：拒绝低余量启动、实际模型选择、保存暂停、完整进程树释放、同一小镇重载与继续推理。压力读数为显式测试注入，没有耗尽主机内存。
- [63 项规则检查](evaluations/life-unit-0.5.xml)通过，包含真实 Windows 子进程继承预算并被拒绝 128 MB 超额分配，以及旧应用父 PID 复用的归属检查。
- [源码窗口](evaluations/rework-0.5/report.json) **13 项通过**，实际 JEV 无模型错误，完整游戏工作集采样峰值约 **3.71 GB**。

[成品运行包内存检查](evaluations/memory-0.5/window/report.json)六项通过：所有 Electron 进程及服务/模型均在总量统计内；总工作集峰值 **3.637 GB**、私有提交采样峰值 **4.319 GB**、内核 Job 提交峰值 **5.221 GB**。终止实际游戏主进程后，服务与推理进程全部退出，没有遗留模型。Windows 原始启动器 PID 与游戏主进程 PID 不同，测试通过应用自身获得真实 PID 后实施退出检查；此前误杀启动器的失败尝试独立保留。

[历史 0.5 便携 EXE](<evaluations/portable-中文 路径-0.5/report.json>)十项通过，44.6 秒就绪，模型、保存恢复与正常退出均通过。[610 次独立采样](<evaluations/portable-中文 路径-0.5/complete-process-memory.json>)的全程工作集峰值 **3.678 GB**，私有提交峰值 **4.379 GB**，内核 Job 峰值 **5.222 GB**。文件为 1,404,716,890 字节，SHA256 `9c2261ee9d33db3cf6dd5cc17890d64fc5ebec4b59ee91c4cd9d5c83192f8063`。

[内存版便携 EXE 检查](<evaluations/portable-中文 路径-0.5/report-before-input.json>)十项通过。705 次独立进程采样覆盖展开到退出：[工作集峰值 3.724 GB、私有提交采样峰值 4.422 GB](<evaluations/portable-中文 路径-0.5/complete-process-memory-before-input.json>)；游戏 Job 内核峰值 5.227 GB，绑定前预算另行预留。约 48.7 秒就绪，无模型或页面错误，正常退出。该历史 EXE 为 1,404,715,962 字节，SHA256 `f3bc6181bdef8eeb259bd8bce176f929392ea7b35a9ad54c81a55b9dad35fdd6`。

之后的低优先级推理候选 [在系统 CPU 争用时超时](<evaluations/portable-中文 路径-0.5/report-low-priority-timeout.json>)，内存峰值仍为 3.730 GB；这属于未通过的完整运行，不能用内存单项通过代替。调度改回普通优先级，并只对自有推理子进程设置 `OMP_WAIT_POLICY=PASSIVE`、`KMP_BLOCKTIME=0`，减少计算线程等待时的空转。依据为 [OpenMP 等待策略](https://www.openmp.org/spec-html/5.1/openmpse64.html)和 [Intel 线程等待时间说明](https://www.intel.com/content/www/us/en/develop/documentation/oneapi-dpcpp-cpp-compiler-dev-guide-and-reference/top/optimization-and-programming/openmp-support/openmp-library-support/intel-compiler-extension-routines-to-openmp.html)。[新独立加载检查](evaluations/memory-0.5/model-passive-scheduling.json)约 4.72 秒，峰值 2.753 GB，三组分数与先前完全一致；成品复验另计。

连续运行已完成种子 2301 的 21 人和 9 人两组，各超过 30 分钟。两组没有模型错误、渲染异常或内存保护触发，完整会话累计工作集峰值 **4.039 GB**、私有提交峰值 **5.073 GB**；原始报告在 [21 人](evaluations/realtime-0.5/21-2301/report.json)与 [9 人](evaluations/realtime-0.5/9-2301/report.json)。其余四组未完成；两次失焦中断均保留且不计完整通过，详见 [连续验证记录](evaluations/realtime-0.5/CONTINUATION.md)。

后续 [父 PID 复用失败报告](<evaluations/portable-中文 路径-0.5/report-reused-parent-pid.json>)与修正见实施记录；该次游戏服务拒绝启动，完整便携不计通过。旧采样器也误计了无关应用，因此该次采样不能作为最终内存口径证据。
