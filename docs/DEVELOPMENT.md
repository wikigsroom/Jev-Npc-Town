# 原生 Windows 开发与构建

当前发行身份为 0.6.2。运行游戏只需下载 [便携 EXE](https://github.com/wikigsroom/Jev-Npc-Town/releases/download/v0.6.2/JEV-NPC-Portable-0.6.2-x64.exe)；本页用于修改源码和重新构建。

## 环境与模型

使用 Windows x64、Node.js 22.14 或更新的兼容版本、Python 3.13 和 Git。所有命令在仓库根目录执行，不使用 Docker、WSL 或本地虚拟机。

```powershell
git clone git@github.com:wikigsroom/Jev-Npc-Town.git
cd Jev-Npc-Town
npm ci
py -3.13 -m venv .venv
.venv/Scripts/python.exe -m pip install torch==2.14.0 --index-url https://download.pytorch.org/whl/cpu
.venv/Scripts/python.exe -m pip install -r requirements-build.txt
node scripts/download-model.mjs
```

开发准备需要网络，之后模型在本机 CPU 运行。下载工具顺序获取三个发行权重并核对大小/SHA256；已经存在且校验正确的文件不会重新下载，异常文件不会被静默覆盖。配置和 tokenizer 已在仓库，版本锁在 [model-artifacts.json](../scripts/model-artifacts.json)。也可将 Release 中三个 `.safetensors` 文件放到 `models/nanojev/`，再执行 `node scripts/download-model.mjs --verify-only`。

不要安装 CUDA 版 PyTorch 来运行此版本。`requirements-build.txt` 同时安装图像处理、测试与 PyInstaller；制作阶段的模型训练和历史研究脚本有额外依赖，不属于默认运行或构建入口。

## 运行与检查

```powershell
npm run build
npm run desktop
```

Electron 启动本地 Python 服务并加载构建好的界面。只执行 `npm run dev` 是 Vite 开发服务器，不会自动完成桌面后端启动。常规修改后重新构建再打开 Electron 即可。

现有规则与服务检查不下载权重、不实例化真实 JEV：

```powershell
.venv/Scripts/python.exe -B -m pytest -q --basetemp=.cache/pytest/local
node scripts/check-repository.mjs
```

CI 在 Windows 上执行前端构建和上述规则测试；它不表示真实模型质量、三维窗口或 portable 首启已经通过。实际窗口测试应逐个运行，并保证足够系统余量：

```powershell
node scripts/graphics-recovery-playtest.mjs --packaged --expect-embedding=float16 --out=docs/evaluations/my-graphics-check
node scripts/memory-window-check.mjs --out=docs/evaluations/my-memory-check
```

每次使用新的输出目录，保留失败记录。测试会关闭自己的窗口和服务；不要启动多份推理测试。

## 打包 Windows portable

```powershell
npm run build
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/freeze_backend.ps1
node scripts/build-integrity.mjs
npm run package:portable
node scripts/release-manifest.mjs
```

冻结入口使用项目内 Python 和原生内存预算。目录打包对相同不可变资源使用 NTFS 硬链接，因此项目与输出须位于同一支持硬链接的本地文件系统。便携 EXE 包含全部真实文件字节，分发后不依赖源码目录或这些硬链接。不要原地修改仍由已验证运行目录共享的资源，应重新生成或替换文件。

输出位于 `dist/`。验证单文件时必须真的执行 EXE：

```powershell
node scripts/portable-smoke.mjs --expect-embedding=float16 --check-repeat-launch '--out=docs/evaluations/my-portable-check' --scratch=C:\path\to\Jev-Npc-Town\.cache\my-portable-check
```

将示例 scratch 改为本仓库内的完整路径。当前测试按真实包体预算展开空间；双启动验证约需 6.48 GB 空闲，另外还需保留构建产物的空间。原生目录验证不能代替这一步。

## 美术与截图

分发资源已在 `assets/`，普通构建不需要重新生图。原始项目图像在 `output/imagegen/`，来源/哈希在 `docs/assets/`；三维派生入口为 `npm run assets`。后续缺失图像沿用项目指定 Sub2 制作流程，凭据和网关配置不进入仓库或游戏。

```powershell
node scripts/capture-readme.mjs --revision=my-capture
.venv/Scripts/python.exe -B scripts/prepare-readme-images.py --folder=docs/screenshots/0.6.2-my-capture
```

截图从当前 `dist/win-unpacked` 的真实窗口采集；`capture.json` 记录版本、运行资源身份及实际模型状态。WebP 转换逐像素检查，不重新绘制界面。

## 仓库与发布

`scripts/stage-evidence.mjs` 按文档链接收集精选验证文件，保留版本标签和失败报告，不自动把未完成用例记为通过。原始存档、浏览器缓存及全部实验输出留在本地。发布前运行 `node scripts/check-repository.mjs`，检查 Git 文件列表、体积、秘密信息模式及文档依赖。

发行流程：检查当前源码与运行包 → 提交 main → 创建并推送版本 tag → 创建 Release 草稿 → 上传 EXE、三个开发用权重、发行清单和校验文件 → 核对远端大小与摘要 → 发布。不要覆盖已发布版本或强推现有历史。
