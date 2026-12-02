"""Versioned game content. Distances are metres; simulation time is game minutes."""
from __future__ import annotations

CONTENT_VERSION = "tidehaven-1"
SAVE_SCHEMA = 2
READABLE_SAVE_SCHEMAS = (1, SAVE_SCHEMA)
DAY = 1440.0
NEEDS = {"hunger": "饱腹", "energy": "精力", "hygiene": "卫生", "bladder": "舒适", "social": "社交", "fun": "娱乐"}
SKILLS = {"fitness": "运动", "selfcare": "自理", "knowledge": "学识", "social": "表达", "cooking": "烹饪", "craft": "手作"}
STAGES = [
    ("infant", "婴儿", 0.0, 0.0),
    ("toddler", "幼儿", 2.0, 0.65),
    ("child", "儿童", 5.0, 1.10),
    ("teen", "青少年", 12.0, 1.30),
    ("adult", "成年", 19.0, 1.42),
    ("elder", "老年", 47.0, 1.03),
]
STAGE_LABELS = {s[0]: s[1] for s in STAGES}
COLORS = ["#B86645", "#48626A", "#D4C9AF", "#6C795F", "#B39A64", "#64777D", "#365B60", "#98533A", "#65765F"]
BUILDINGS = [
    {"id": "home0", "name": "海风居", "kind": "house", "x": -20, "z": 18, "w": 10, "d": 8, "color": "#E2D9C5"},
    {"id": "home1", "name": "石阶小屋", "kind": "house", "x": -21, "z": -1, "w": 10, "d": 8, "color": "#D6D9D4"},
    {"id": "home2", "name": "蓝窗小屋", "kind": "house", "x": -20, "z": -21, "w": 10, "d": 8, "color": "#9CADB0"},
    {"id": "home3", "name": "桂树小屋", "kind": "house", "x": -3, "z": -22, "w": 10, "d": 8, "color": "#C4C7AF"},
    {"id": "home4", "name": "陶色小屋", "kind": "house", "x": 14, "z": -22, "w": 10, "d": 8, "color": "#CDA28D"},
    {"id": "home5", "name": "向晚小屋", "kind": "house", "x": -3, "z": 21, "w": 10, "d": 8, "color": "#D8CEB7"},
    {"id": "home6", "name": "松影小屋", "kind": "house", "x": 14, "z": 21, "w": 10, "d": 8, "color": "#A9BAB3"},
    {"id": "shop", "name": "转角杂货", "kind": "shop", "x": 21, "z": -7, "w": 9, "d": 8, "color": "#D8BCA0"},
    {"id": "cafe", "name": "潮汐咖啡", "kind": "cafe", "x": 21, "z": 7, "w": 9, "d": 8, "color": "#AFB9AC"},
    {"id": "workshop", "name": "邻里工坊", "kind": "workshop", "x": -1, "z": -5, "w": 13, "d": 10, "color": "#C7CBC4"},
]
CATALOG = {
    "bed": {"name": "木床", "w": 1.3, "d": 2.1, "price": 180, "action": "sleep", "capacity": 1},
    "fridge": {"name": "食物柜", "w": .8, "d": .7, "price": 160, "action": "eat", "capacity": 1},
    "stove": {"name": "炉灶", "w": .8, "d": .7, "price": 130, "action": "cook", "capacity": 1},
    "table": {"name": "餐桌", "w": 1.1, "d": .8, "price": 85, "action": "eat", "capacity": 2},
    "chair": {"name": "木椅", "w": .5, "d": .5, "price": 35, "action": "rest", "capacity": 1},
    "toilet": {"name": "洗手间", "w": .65, "d": .75, "price": 100, "action": "toilet", "capacity": 1},
    "shower": {"name": "淋浴", "w": .9, "d": .9, "price": 125, "action": "shower", "capacity": 1},
    "sofa": {"name": "布沙发", "w": 1.7, "d": .8, "price": 145, "action": "rest", "capacity": 1},
    "tv": {"name": "收音电视", "w": .75, "d": .45, "price": 95, "action": "relax", "capacity": 1},
    "shelf": {"name": "书架", "w": .9, "d": .35, "price": 90, "action": "read", "capacity": 1},
    "workbench": {"name": "手作台", "w": 1.4, "d": .8, "price": 200, "action": "work", "capacity": 1},
    "counter": {"name": "柜台", "w": 1.8, "d": .75, "price": 200, "action": "buy", "capacity": 1},
    "crib": {"name": "婴儿床", "w": 1.25, "d": 1.85, "price": 140, "action": "care", "capacity": 1},
    "care": {"name": "照护台", "w": 1, "d": .65, "price": 120, "action": "care", "capacity": 1},
    "desk": {"name": "学习桌", "w": 1.1, "d": .65, "price": 100, "action": "study", "capacity": 1},
    "memorial": {"name": "纪念石", "w": .75, "d": .55, "price": 60, "action": "remember", "capacity": 1},
    "bench": {"name": "公园长椅", "w": 1.5, "d": .6, "price": 100, "action": "rest", "capacity": 2},
}
ACTIONS = {
    "wait": {"name": "稍作停留", "duration": 8},
    "walk": {"name": "前往", "duration": 0},
    "eat": {"name": "吃一餐", "duration": 9, "need": "hunger", "gain": 56, "skill": "selfcare", "xp": 4},
    "cook": {"name": "做饭", "duration": 18, "skill": "cooking", "xp": 12},
    "sleep": {"name": "睡眠", "duration": 320, "need": "energy", "gain": 90, "skill": "selfcare", "xp": 2},
    "rest": {"name": "休息", "duration": 35, "need": "energy", "gain": 22},
    "shower": {"name": "淋浴", "duration": 14, "need": "hygiene", "gain": 85, "skill": "selfcare", "xp": 3},
    "toilet": {"name": "如厕", "duration": 7, "need": "bladder", "gain": 92},
    "relax": {"name": "休闲", "duration": 35, "need": "fun", "gain": 35},
    "read": {"name": "阅读", "duration": 40, "need": "fun", "gain": 18, "skill": "knowledge", "xp": 14},
    "study": {"name": "上课与练习", "duration": 110, "need": "fun", "gain": 10, "skill": "knowledge", "xp": 35},
    "exercise": {"name": "活动身体", "duration": 35, "need": "fun", "gain": 20, "skill": "fitness", "xp": 18},
    "work": {"name": "工作", "duration": 150, "skill": "craft", "xp": 32},
    "buy": {"name": "购买食材", "duration": 5},
    "chat": {"name": "交谈", "duration": 25, "need": "social", "gain": 30, "skill": "social", "xp": 12},
    "help": {"name": "帮助邻居", "duration": 12, "need": "social", "gain": 20, "skill": "social", "xp": 10},
    "care": {"name": "照护孩子", "duration": 20, "skill": "selfcare", "xp": 12},
    "mentor": {"name": "分享经验", "duration": 35, "need": "social", "gain": 20, "skill": "social", "xp": 9},
    "remember": {"name": "纪念故人", "duration": 20, "need": "social", "gain": 12},
    "visit": {"name": "在小镇走走", "duration": 20, "need": "fun", "gain": 20},
    "leave": {"name": "离开小镇", "duration": 0},
    "move_out": {"name": "迁出小镇", "duration": 0},
    "partner": {"name": "表达伴侣意愿", "duration": 0},
    "family": {"name": "商量家庭计划", "duration": 0},
    "invite": {"name": "邀请做客", "duration": 0},
    "cohabit": {"name": "商量共同居住", "duration": 8},
    "promote": {"name": "申请晋升", "duration": 10},
}
JOBS = {
    "shop": {"name": "杂货店员", "building": "shop", "skill": "social", "hourly": 18, "hours": [8, 18], "capacity": 5},
    "cafe": {"name": "咖啡厨师", "building": "cafe", "skill": "cooking", "hourly": 20, "hours": [7, 19], "capacity": 5},
    "workshop": {"name": "工坊匠人", "building": "workshop", "skill": "craft", "hourly": 22, "hours": [8, 18], "capacity": 6},
}
RESIDENTS = [
    ("阿林", "m", 25, "house1", "workshop", [62, 76, 83, 58, 52]),
    ("小夏", "f", 23, "house1", "cafe", [78, 88, 66, 46, 54]),
    ("陈舟", "m", 32, "house2", "shop", [35, 64, 82, 80, 50]),
    ("陈遥", "f", 18.4, "house2", None, [78, 68, 70, 32, 73]),
    ("舒宁", "f", 36, "house3", "cafe", [52, 92, 75, 58, 45]),
    ("秋婆婆", "f", 56, "house3", None, [62, 92, 62, 78, 46]),
    ("言川", "m", 28, "house4", "workshop", [70, 65, 88, 40, 75]),
    ("蓝禾", "f", 27, "house4", "shop", [56, 82, 70, 65, 58]),
]
GIVEN_NAMES = ["沐禾", "栖风", "知雨", "青遥", "小满", "南星", "林溪", "云笙", "闻舟", "子衿", "海棠", "时安", "乔木", "晴川", "初宁", "苏叶"]
FAMILY_NAMES = ["沈", "陆", "江", "温", "白", "顾", "季", "许"]
TREE_VERSION = "town-life-1"
