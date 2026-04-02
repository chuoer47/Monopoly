from __future__ import annotations

from collections import deque

from monopoly.models import Card, Space


def build_standard_board() -> list[Space]:
    return [
        Space(0, "起点", "go", description="路过领取 ¥200"),
        Space(1, "地中海大道", "property", 60, 30, 50, (2, 10, 30, 90, 160, 250), "brown"),
        Space(2, "命运", "chest"),
        Space(3, "波罗的海大道", "property", 60, 30, 50, (4, 20, 60, 180, 320, 450), "brown"),
        Space(4, "所得税", "tax", tax_amount=200),
        Space(5, "雷丁铁路", "railroad", 200, 100, description="铁路"),
        Space(6, "东方大道", "property", 100, 50, 50, (6, 30, 90, 270, 400, 550), "lightblue"),
        Space(7, "机会", "chance"),
        Space(8, "佛蒙特大道", "property", 100, 50, 50, (6, 30, 90, 270, 400, 550), "lightblue"),
        Space(9, "康涅狄格大道", "property", 120, 60, 50, (8, 40, 100, 300, 450, 600), "lightblue"),
        Space(10, "监狱 / 探监", "jail"),
        Space(11, "圣查尔斯广场", "property", 140, 70, 100, (10, 50, 150, 450, 625, 750), "pink"),
        Space(12, "电力公司", "utility", 150, 75, description="公用事业"),
        Space(13, "州大道", "property", 140, 70, 100, (10, 50, 150, 450, 625, 750), "pink"),
        Space(14, "弗吉尼亚大道", "property", 160, 80, 100, (12, 60, 180, 500, 700, 900), "pink"),
        Space(15, "宾夕法尼亚铁路", "railroad", 200, 100, description="铁路"),
        Space(16, "圣詹姆斯广场", "property", 180, 90, 100, (14, 70, 200, 550, 750, 950), "orange"),
        Space(17, "机会", "chest"),
        Space(18, "田纳西大道", "property", 180, 90, 100, (14, 70, 200, 550, 750, 950), "orange"),
        Space(19, "纽约大道", "property", 200, 100, 100, (16, 80, 220, 600, 800, 1000), "orange"),
        Space(20, "免费停车", "free"),
        Space(21, "肯塔基大道", "property", 220, 110, 150, (18, 90, 250, 700, 875, 1050), "red"),
        Space(22, "机会", "chance"),
        Space(23, "印第安纳大道", "property", 220, 110, 150, (18, 90, 250, 700, 875, 1050), "red"),
        Space(24, "伊利诺伊大道", "property", 240, 120, 150, (20, 100, 300, 750, 925, 1100), "red"),
        Space(25, "B&O 铁路", "railroad", 200, 100, description="铁路"),
        Space(26, "大西洋大道", "property", 260, 130, 150, (22, 110, 330, 800, 975, 1150), "yellow"),
        Space(27, "文特诺大道", "property", 260, 130, 150, (22, 110, 330, 800, 975, 1150), "yellow"),
        Space(28, "自来水厂", "utility", 150, 75, description="公用事业"),
        Space(29, "马文花园", "property", 280, 140, 150, (24, 120, 360, 850, 1025, 1200), "yellow"),
        Space(30, "进入监狱", "go_to_jail"),
        Space(31, "太平洋大道", "property", 300, 150, 200, (26, 130, 390, 900, 1100, 1275), "green"),
        Space(32, "北卡罗来纳大道", "property", 300, 150, 200, (26, 130, 390, 900, 1100, 1275), "green"),
        Space(33, "命运", "chest"),
        Space(34, "宾夕法尼亚大道", "property", 320, 160, 200, (28, 150, 450, 1000, 1200, 1400), "green"),
        Space(35, "短线铁路", "railroad", 200, 100, description="铁路"),
        Space(36, "机会", "chance"),
        Space(37, "公园街", "property", 350, 175, 200, (35, 175, 500, 1100, 1300, 1500), "darkblue"),
        Space(38, "奢侈税", "tax", tax_amount=100),
        Space(39, "木板路", "property", 400, 200, 200, (50, 200, 600, 1400, 1700, 2000), "darkblue"),
    ]


def build_chance_deck() -> deque[Card]:
    return deque(
        [
            Card("chance", "前进到起点", "move_to", target=0, collect_go=True),
            Card("chance", "前进到伊利诺伊大道", "move_to", target=24, collect_go=True),
            Card("chance", "前进到圣查尔斯广场", "move_to", target=11, collect_go=True),
            Card("chance", "前进到最近的铁路", "nearest_railroad"),
            Card("chance", "后退三格", "move_back", amount=3),
            Card("chance", "银行分红", "collect", amount=50),
            Card("chance", "房屋维修", "street_repair", amount=25),
            Card("chance", "前往监狱", "go_to_jail"),
            Card("chance", "免狱卡", "jail_card"),
            Card("chance", "支付贫困税", "pay", amount=15),
        ]
    )


def build_chest_deck() -> deque[Card]:
    return deque(
        [
            Card("chest", "银行错误，收款", "collect", amount=200),
            Card("chest", "医生费用", "pay", amount=50),
            Card("chest", "股息到账", "collect", amount=50),
            Card("chest", "前进到起点", "move_to", target=0, collect_go=True),
            Card("chest", "前往监狱", "go_to_jail"),
            Card("chest", "免狱卡", "jail_card"),
            Card("chest", "生日快乐，每位玩家送你 ¥10", "collect_from_each", amount=10),
            Card("chest", "学校学费", "pay", amount=50),
            Card("chest", "退税到账", "collect", amount=100),
            Card("chest", "房屋翻修", "street_repair", amount=40),
        ]
    )


COLOR_STYLES = {
    "brown": "#8d5a3b",
    "lightblue": "#6ab9d8",
    "pink": "#d56c95",
    "orange": "#e48b3d",
    "red": "#d75652",
    "yellow": "#d9b43a",
    "green": "#3f9562",
    "darkblue": "#2d5596",
}
