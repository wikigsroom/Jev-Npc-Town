# 潮汐里离线内容

游戏内容定义随原生服务打包，源定义为 backend/content.py。六阶段外观、家具、建筑与界面图片随 ui/models 和 ui/art 一并分发，运行时不需要生成服务。

本地 NanoJev 权重位于 models/nanojev。来源与存储精度转换记录位于该目录的 provenance.json。人物的实际行动由本地候选评分配合确定性世界规则完成，不使用云端生成对话。
