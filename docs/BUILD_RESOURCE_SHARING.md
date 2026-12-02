# 构建空间与相同资源复用

2026-09-23。本轮开始时 C 盘空闲约 554 MB；项目临时 CUDA 目录的删除此前被自动审批拒绝，仍未获得新授权。该删除没有重试。本轮改用逐文件哈希核验后的 NTFS 硬链接，以及保持字节不变的文件压缩，继续推进构建。

## 已执行的范围

[资源核对计划](evaluations/shared-test-resources-plan.json)固定了两个已关闭的旧原生测试解压目录，只纳入包清单中可核对的模型、后台依赖、图像和三维成品。源文件和目标文件都检查真实路径、常规文件类型、大小、SHA256、卷和文件标识；拒绝重解析路径。执行前再次确认没有本项目游戏、Python 服务或模型在运行。

[第一轮执行结果](evaluations/shared-test-resources-result.json)记录 5,440 个文件，逻辑字节合计 2,143,970,706。每个目标的文件名与内容保留，通过一个临时硬链接原子替换相同内容的独立副本，再复核文件身份和 SHA256。截断的旧模型文件与一个不同版本的 `base_library.zip` 被跳过，失败解压证据仍在原处。完成时 C 盘约 2.51 GB 空闲；该数值是全盘观测值，不把并行的系统磁盘变化解释为精确回收量。

[Electron 核对计划](evaluations/shared-electron-resources-plan.json)和[结果](evaluations/shared-electron-resources-result.json)另外复用 207 个字节相同的 DLL、语言包和数据文件，来源为项目固定的 Electron 44.4.3。三个游戏主 EXE 与原 Electron EXE 的字节不同，全部跳过，不共享应用入口。没有将 `app.asar`、存档、用户 profile 或运行日志纳入共享。

两份关闭的旧测试 EXE 经原生 LZX 压缩，492,518,400 个逻辑字节占用 208,936,960 字节；压缩前后的 SHA256 分别保持 `f2fd28943e8da586fd839c56f2f93240268c54bb641074cfe40eee016341768c` 与 `820c5ea94880b3d956db48a4e80540c6779d55408961f5f790995c8b5cca614d`。此阶段 C 盘余量约 3.12 GB，随后开始冻结后台。

后台重新冻结和 Electron 组装会重新复制部分运行库，因此重新生成[后续资源计划](evaluations/shared-test-resources-profiles-plan.json)，并完成[5,430 个文件的复核复用](evaluations/shared-test-resources-profiles-result.json)。另有 [69 个 Electron 文件](evaluations/shared-electron-resources-profiles-result.json)经[独立计划](evaluations/shared-electron-resources-profiles-plan.json)复用。每轮都保留自己的计划与结果，不复写旧报告。

已关闭的七个历史测试 profile 仅做透明压缩，存档数据库在其外部，没有纳入该操作。项目 Electron 原始入口与新运行目录入口的透明压缩又将 492,495,360 个逻辑字节压缩到 208,900,096 字节。全部压缩完成后 C 盘约 3.57 GB 空闲；随后才开始新原生窗口测试，压缩进程没有与该窗口性能记录重叠。

## 共享后的约束

硬链接共享同一份字节，后续制作必须以新文件原子替换方式更新资源，不能就地改写共享的旧文件。前端构建先建立新成品，后台冻结重建输出目录；完整性清单也已改为临时文件写完后再原子替换。真正修改某份旧测试资源时，应先复制为独立文件。所有路径都是普通本机文件，没有符号链接或对外部目录的依赖；便携打包会读取并嵌入完整字节。

范围不包括 CUDA 制作依赖、下载缓存清理、旧单文件 EXE、世界数据库或模型输出报告。当前 0.5 单文件继续保留。上一份限帧候选的主后台、ASAR、HTML、JS 与 CSS 另在 [运行身份备份](evaluations/rendercap-runtime-backup/) 保留，可核对已有长测的资源身份。

## 新构建记录

PyInstaller 6.22.3 / Python 3.13.1 已成功冻结新增档案接口和床位修复，`backend.profiles` 位于编译模块清单中。新后台 SHA256 为 `1d4c4e22af3f8d74b8a392ead87b735d1efb3507e5166de3ef1e1825ce2be053`；[资源清单](evaluations/integrity-0.6-profiles.json) SHA256 为 `98538e243a45d279fc08914e680408713d84827f04863d6de00588e556547dbe`，2,807 个文件共 1,731,620,369 字节。[发行审计](evaluations/release-audit-0.6-profiles.json)九项通过。

本项目固定的 electron-builder 26.15.3 在 portable + `useZip: true` 下采用 `APP_DIR_64` 和 NSIS `File /r`，直接嵌入运行目录，使用非 solid 的 zlib 压缩；没有先生成独立 ZIP 的那条分支。构建器仍可能有工作临时文件，实际峰值和最终解压另测，不能只根据新 EXE 预计体积判断空间够用。

单文件随后构建成功，1,404,737,346 字节，SHA256 `812d946db4ef452e4833f588822dffae081a22ebfc1b199b36060c7bf0fc1045`。首次提取前空闲 2,474,688,512 字节，提取途中降至约 50 MB，游戏未启动。输出根提前启用了 NTFS 普通压缩，但不足以保证这次空间充足；不能按压缩后的预期体积继续冒险。该次 [失败与进程采样](<evaluations/portable-中文 路径-0.6-profiles/FAILURE.md>)保留，测试包装进程核对身份后结束。

只计划清理本次新建提取根下的两个失败临时子目录，已经核验无重解析点、无活动进程、无玩家数据；自动审批在执行前以 `blocked by policy` 拒绝，未删除，也未换命令重试。随后对其中内容完整且与新运行包逐字一致的资源做保留路径的共享：[2638 个资源](evaluations/shared-test-resources-partial-profiles-result.json)和 [69 个 Electron 文件](evaluations/shared-electron-resources-partial-profiles-result.json)，合计 594,598,970 个逻辑字节。截断的 `best.safetensors` 大小不同，明确跳过、原样保留；提取目录没有被移除。共享结束时 C 盘约 1.16 GB 空闲，足够完成目录版的后续窗口检查，仍不够新一次完整提取。

已明确向用户请求清理本轮临时 CUDA 依赖及两个失败提取子目录的授权；未收到答复前不执行删除。源权重、候选输出、EXE、存档和测试报告都不在清理范围。portable 测试增加启动前 3 GB 磁盘余量检查，以及提取期间 256 MB 停止线；此前失败不会覆盖重跑报告。

后续只读检查观察到 C 盘余量恢复；实际重跑启动时为 6,465,806,336 字节。没有执行上述清理，也不把整个系统空间变化归于项目操作。新建 `.cache/portable-0.6-profiles-r1/`，按相同 NTFS 普通压缩方式提取，同一 EXE 的 [十项完整启动/游玩检查](<evaluations/portable-中文 路径-0.6-profiles-r1/report.json>)通过。包装器在正常退出时按原有流程移除自己这次成功生成的运行目录，测试存档、报告和首次失败目录保留；这没有重试删除此前被拒绝的路径。清理授权不再是继续验证的前提。

## 0.6.1 后续构建

图形恢复修复后生成新的独立 EXE，旧 0.5/0.6 成品保留。对已关闭的 backend、CPU venv、node_modules、历史评估文件和新原生主程序做透明 LZX 压缩，文件与路径保留。物理存储分别记录为：后台约 177.4 MB、完整 venv 260.5 MB、node_modules 242.0 MB、历史评估 824.2 MB、新原生主程序 104.5 MB；共享文件不重复计为额外节省。压缩后的 [九项资源审计](evaluations/release-audit-0.6.1-post-compression.json)再次核验 2807 个文件，全部哈希一致。

实际 0.6.1 提取在 3.522 GB 可用空间下仍中断，见 [失败记录](evaluations/portable-中文/FAILURE.md)。本轮两个新临时目录的删除再次被自动审批拒绝，未执行。只对本轮固定提取根中的 [2638 个运行文件](evaluations/shared-test-resources-061-failed-result.json)和 [70 个 Electron 文件](evaluations/shared-electron-resources-061-failed-result.json)做逐字校验后共享，合计 840,858,170 个逻辑字节。此次 Electron 源为已冻结的 0.6.1 目录，所以同版本主程序也可共享；截断模型大小不匹配，保留原样。

共享后 C 盘观测余量为 1,631,670,272 字节，大于单靠上述逻辑字节能解释的回收幅度，说明期间还有其他全盘空间变化；不将其归为本项目操作。新的保守预检需要 4.233 GB，并于启动包装器前拒绝了不足的余量。[清理清单](CLEANUP_0.6.1.md)已明确列出制作 CUDA 环境和这两个新失败目录，等待确认，旧的被拒绝目录同样未删除。
