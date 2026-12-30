"""Frozen pet species catalog, signature actions, palettes, and dialogue templates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

RendererKind = Literal["juhuali_rig", "vector_animal"]


@dataclass(frozen=True)
class PetActionDef:
    """Declarative specification for an interactive or autonomous pet action."""

    key: str
    label: str
    duration: float = 3.0
    weight: float = 1.2
    speech: str = ""
    speech_delay_ms: int = 0
    moves_horizontally: bool = False


@dataclass(frozen=True)
class PetSpeciesDef:
    """Complete metadata, actions, visual palette, and copy for a built-in pet species."""

    style_key: str
    name: str
    subtitle: str
    menu_label: str
    renderer_kind: RendererKind
    signature_actions: tuple[PetActionDef, ...]
    shared_actions: tuple[PetActionDef, ...]
    particle_palette: tuple[str, str, str]
    aura_rgb: tuple[tuple[int, int, int], tuple[int, int, int]]
    exhale_rgb: tuple[tuple[int, int, int], tuple[int, int, int]]
    pat_messages: tuple[str, ...]
    bliss_messages: tuple[str, ...]
    rest_pat_messages: tuple[str, ...]
    exercise_cheers: tuple[str, ...]
    dizzy_message: str
    sneeze_message: str
    cry_template: str
    rest_busy_message: str


# ---------------------------------------------------------------------------
# Action Definitions
# ---------------------------------------------------------------------------
_JUHUALI_SIGNATURE_ACTIONS: tuple[PetActionDef, ...] = (
    PetActionDef(
        "bee_visit",
        "小黄蜂来授粉（官方彩蛋）",
        6.6,
        1.2,
        "呜哇！小黄蜂又来找我授粉啦，快飞走呀！",
        1580,
    ),
    PetActionDef("flower_shake", "抖花冠散花粉", 3.0, 1.1),
    PetActionDef("burrow_peek", "藏进泥巴探头", 6.4, 1.2),
)

_JUHUALI_SHARED_ACTIONS: tuple[PetActionDef, ...] = (
    PetActionDef("roll_tumble", "圆滚滚翻跟头", 2.4, 1.3, moves_horizontally=True),
    PetActionDef(
        "sneeze",
        "超萌打喷嚏撒花瓣",
        3.8,
        1.1,
        "阿——嚏！花瓣都震掉啦~",
        1800,
    ),
    PetActionDef("sing_hum", "开心哼小曲", 6.2, 1.3),
    PetActionDef("yawn_stretch", "伸懒腰打哈欠", 4.6, 0.8),
    PetActionDef("walk", "出去蹦跳散步", 5.0, 2.8, moves_horizontally=True),
    PetActionDef("cry_pout", "委屈大哭表情", 6.5, 0.0),
)


def _animal_shared_actions(sneeze_speech: str) -> tuple[PetActionDef, ...]:
    return (
        PetActionDef("roll_tumble", "圆滚滚翻跟头", 2.4, 1.1, moves_horizontally=True),
        PetActionDef("sneeze", "超萌打喷嚏", 3.8, 0.95, sneeze_speech, 1800),
        PetActionDef("sing_hum", "开心哼小曲", 6.2, 1.15),
        PetActionDef("yawn_stretch", "伸懒腰打哈欠", 4.6, 0.8),
        PetActionDef("walk", "出去蹦跳散步", 5.0, 2.4, moves_horizontally=True),
        PetActionDef("cry_pout", "委屈大哭表情", 6.5, 0.0),
    )


_CUSTOM_SHARED_ACTIONS: tuple[PetActionDef, ...] = (
    PetActionDef(
        "bee_visit",
        "小黄蜂来转圈",
        6.6,
        1.1,
        "呜哇！有只小黄蜂飞过来转圈啦，快飞走呀！",
        1580,
    ),
    PetActionDef("roll_tumble", "圆滚滚翻跟头", 2.4, 1.3, moves_horizontally=True),
    PetActionDef(
        "sneeze",
        "超萌打喷嚏",
        3.8,
        1.1,
        "阿——嚏！差点把星光震掉啦~",
        1800,
    ),
    PetActionDef("sing_hum", "开心哼小曲", 6.2, 1.3),
    PetActionDef("yawn_stretch", "伸懒腰打哈欠", 4.6, 0.8),
    PetActionDef("walk", "出去蹦跳散步", 5.0, 2.8, moves_horizontally=True),
    PetActionDef("cry_pout", "委屈大哭表情", 6.5, 0.0),
)

_JOY_HOP_ACTION = PetActionDef("joy_hop", "开心蹦跳", 4.2, 1.0)


# ---------------------------------------------------------------------------
# Built-in Species Catalog (7 Built-in Styles)
# ---------------------------------------------------------------------------
BUILTIN_PET_STYLES: tuple[str, ...] = (
    "juhuali_yise",
    "juhuali_normal",
    "shiba",
    "capybara",
    "mink",
    "red_panda",
    "lop_bunny",
)

VECTOR_ANIMAL_STYLES: frozenset[str] = frozenset(
    {"shiba", "capybara", "mink", "red_panda", "lop_bunny"}
)

VALID_PET_STYLES: tuple[str, ...] = (*BUILTIN_PET_STYLES, "custom")

_JUHUALI_PAT_MESSAGES: tuple[str, ...] = (
    "嘿嘿，摸摸头花～保持好坐姿哦！",
    "离下次起身还有 {rem}，继续加油~",
    "今天也在认真努力，累了随时休息！",
    "双击我可快速调计时或记备忘哦~",
)
_JUHUALI_BLISS_MESSAGES: tuple[str, ...] = (
    "唔嗯～摸头顶的花瓣好舒服呀！",
    "嘿嘿，再多摸两下我就不躲进泥巴里啦~",
    "蹭蹭你～今天也要保持好心情哦！",
)
_JUHUALI_REST_PAT_MESSAGES: tuple[str, ...] = (
    "盖着小叶子陪休中，还剩 {rem}~",
    "钻进小窝打盹中，还剩 {rem}~",
    "闭目养神中，{rem} 后满血开工~",
)
_JUHUALI_EXERCISE_CHEERS: tuple[str, ...] = (
    "跟着节奏动起来，活力满满~",
    "超标准！再坚持 {rem} 完成~",
    "摸摸花冠充电，慢而稳更有效~",
    "坐着也能悄悄活血，太棒啦~",
)

PET_SPECIES: dict[str, PetSpeciesDef] = {
    "juhuali_yise": PetSpeciesDef(
        style_key="juhuali_yise",
        name="异色菊花梨",
        subtitle="青梨白花 · 炫彩",
        menu_label="异色菊花梨（炫彩）",
        renderer_kind="juhuali_rig",
        signature_actions=_JUHUALI_SIGNATURE_ACTIONS,
        shared_actions=_JUHUALI_SHARED_ACTIONS,
        particle_palette=("#F8FCFF", "#A6E4F4", "#FCE36E"),
        aura_rgb=((186, 242, 132), (168, 232, 255)),
        exhale_rgb=((142, 236, 232), (56, 198, 196)),
        pat_messages=_JUHUALI_PAT_MESSAGES,
        bliss_messages=_JUHUALI_BLISS_MESSAGES,
        rest_pat_messages=_JUHUALI_REST_PAT_MESSAGES,
        exercise_cheers=_JUHUALI_EXERCISE_CHEERS,
        dizzy_message="哎呀呀被你戳晕啦～花蕊都在打转咯！",
        sneeze_message="阿——嚏！花瓣都震掉啦~",
        cry_template="呜呜呜…别欺负{name}啦，快去喝口水活动一下吧！",
        rest_busy_message="正在盖着小叶子休息打盹呢，等休息结束再陪你玩吧~",
    ),
    "juhuali_normal": PetSpeciesDef(
        style_key="juhuali_normal",
        name="原色菊花梨",
        subtitle="金梨橙花 · 经典",
        menu_label="原色菊花梨（经典）",
        renderer_kind="juhuali_rig",
        signature_actions=_JUHUALI_SIGNATURE_ACTIONS,
        shared_actions=_JUHUALI_SHARED_ACTIONS,
        particle_palette=("#FFC978", "#FFE89A", "#F09362"),
        aura_rgb=((255, 224, 130), (255, 184, 118)),
        exhale_rgb=((255, 224, 178), (240, 178, 96)),
        pat_messages=_JUHUALI_PAT_MESSAGES,
        bliss_messages=_JUHUALI_BLISS_MESSAGES,
        rest_pat_messages=_JUHUALI_REST_PAT_MESSAGES,
        exercise_cheers=_JUHUALI_EXERCISE_CHEERS,
        dizzy_message="哎呀呀被你戳晕啦～花蕊都在打转咯！",
        sneeze_message="阿——嚏！花瓣都震掉啦~",
        cry_template="呜呜呜…别欺负{name}啦，快去喝口水活动一下吧！",
        rest_busy_message="正在盖着小叶子休息打盹呢，等休息结束再陪你玩吧~",
    ),
    "shiba": PetSpeciesDef(
        style_key="shiba",
        name="奶黄柴犬",
        subtitle="飞机耳 · 摇尾",
        menu_label="奶黄柴犬（元气）",
        renderer_kind="vector_animal",
        signature_actions=(
            PetActionDef(
                "shiba_tail_chase",
                "转圈追尾巴",
                4.8,
                1.35,
                "汪汪！尾巴别跑，快让我咬住它~",
                1150,
            ),
            PetActionDef(
                "shiba_dig_bone",
                "刨土挖骨头",
                5.8,
                1.3,
                "刨刨刨——哇！挖出一根超大骨头送给你！",
                2700,
            ),
            PetActionDef(
                "shiba_airplane_ears",
                "飞机耳贴贴",
                5.2,
                1.4,
                "耳朵收成小飞机啦～快摸摸我的大脑袋！",
                1000,
            ),
            PetActionDef(
                "shiba_cheek_squish",
                "大饼脸揉揉",
                4.8,
                1.25,
                "脸颊软乎乎的，揉成柴柴大饼给你看！",
                1150,
            ),
        ),
        shared_actions=_animal_shared_actions("阿——嚏！耳朵都被震成小飞机啦！"),
        particle_palette=("#FFD584", "#FFF2CC", "#F9A86C"),
        aura_rgb=((255, 214, 128), (255, 240, 182)),
        exhale_rgb=((255, 234, 194), (242, 178, 102)),
        pat_messages=(
            "汪呜～摸摸大脑袋，尾巴摇成小螺旋桨啦！",
            "离下次起身还有 {rem}，好狗狗陪你一起冲！",
            "坐姿端正奖励一朵小红花～累了就起来遛遛弯！",
            "双击我就能调计时或记备忘哦，汪！",
        ),
        bliss_messages=(
            "呜呼～飞机耳全开，再多揉揉软软大饼脸嘛！",
            "嘿嘿，被顺毛蹭得尾巴都要飞起来啦~",
            "贴贴你！今天也要元气满满地开心哦~",
        ),
        rest_pat_messages=(
            "蜷在暖呼呼狗窝里打盹中，还剩 {rem}~",
            "尾巴盖住小鼻子补觉中，{rem} 后继续守卫工位~",
            "呼噜呼噜充电中，离满血开工还有 {rem}~",
        ),
        exercise_cheers=(
            "汪汪加油！跟着节拍一起舒展超精神~",
            "动作超标准！再坚持 {rem} 就通关啦~",
            "摸摸小柴头充电，慢而稳最护腰颈~",
            "坐着也能摇尾活血，你是最棒的铲屎官~",
        ),
        dizzy_message="呜哇哇被戳晕啦～满眼都是小骨头在转圈！",
        sneeze_message="阿——嚏！耳朵都被震成小飞机啦！",
        cry_template="呜呜呜…别欺负{name}嘛，快去喝口水顺便揉揉我！",
        rest_busy_message="正蜷在软绵绵的小窝里呼呼打盹呢，休息完就陪你玩~",
    ),
    "capybara": PetSpeciesDef(
        style_key="capybara",
        name="佛系卡皮巴拉",
        subtitle="顶橘 · 泡温泉",
        menu_label="佛系卡皮巴拉（淡定）",
        renderer_kind="vector_animal",
        signature_actions=(
            PetActionDef(
                "capy_onsen_soak",
                "温泉泡汤顶橘",
                7.0,
                1.45,
                "泡个温水澡，精神状态稳定如山…",
                1370,
            ),
            PetActionDef(
                "capy_orange_stack",
                "稳稳叠橘子塔",
                6.0,
                1.35,
                "三颗橘子也稳稳当当，问题不大~",
                2520,
            ),
            PetActionDef(
                "capy_munch_leaf",
                "淡定嚼青菜",
                5.8,
                1.3,
                "咔哧咔哧…慢慢吃草，别急着加班~",
                1210,
            ),
            PetActionDef(
                "capy_bird_perch",
                "小黄鸟来歇脚",
                6.6,
                1.35,
                "小鸟随便停，反正我也懒得动~",
                1800,
            ),
        ),
        shared_actions=_animal_shared_actions("阿…嚏。头顶的橘子居然没掉，稳。"),
        particle_palette=("#FDBA74", "#BEF264", "#FEF08A"),
        aura_rgb=((253, 210, 142), (186, 230, 168)),
        exhale_rgb=((224, 246, 232), (144, 206, 178)),
        pat_messages=(
            "嗯…摸吧摸吧，情绪稳定，坐姿也稳。",
            "离下次起身还有 {rem}，不急，慢慢来~",
            "天塌下来先喝口温水，头顶橘子不能晃。",
            "双击我可以调计时或记备忘，随缘安排~",
        ),
        bliss_messages=(
            "嗯哼…这手感不错，像在泡温热柚子汤…",
            "慢慢顺毛，精神状态更加稳定如山了~",
            "贴着发呆也挺好，今天别把自己逼太紧哦。",
        ),
        rest_pat_messages=(
            "泡着温水汤发呆中，还剩 {rem}，很安详~",
            "顶着小橘子闭目养神，还剩 {rem}~",
            "世界很吵，先静静休息 {rem} 再说~",
        ),
        exercise_cheers=(
            "不紧不慢跟着动，稳稳活血最舒服~",
            "很稳，再坚持 {rem} 就练完了~",
            "摸摸大橘子补能，呼吸放缓别耸肩~",
            "淡定拉伸，肩颈松开整个人都通透啦~",
        ),
        dizzy_message="哦呀…有点晕，橘子在天上排成圈了…",
        sneeze_message="阿…嚏。头顶的橘子居然没掉，稳。",
        cry_template="呜…虽然我很淡定，但别欺负{name}啦，快起身喝水吧…",
        rest_busy_message="正在温泉里顶着橘子静静泡汤呢，等休息完再陪你玩~",
    ),
    "mink": PetSpeciesDef(
        style_key="mink",
        name="奶油小水貂",
        subtitle="长条 · 快乐战舞",
        menu_label="奶油小水貂（软糯）",
        renderer_kind="vector_animal",
        signature_actions=(
            PetActionDef(
                "mink_noodle_stretch",
                "长条拉面伸展",
                5.2,
                1.4,
                "咻——拉成一根软糯长条小水貂啦！",
                1300,
            ),
            PetActionDef(
                "mink_war_dance",
                "雪貂快乐战舞",
                5.4,
                1.35,
                "蹦哒蹦哒！小水貂快乐战舞出击！",
                1100,
                moves_horizontally=True,
            ),
            PetActionDef(
                "mink_scarf_peek",
                "钻进围巾探头",
                6.4,
                1.3,
                "钻进暖呼呼的围巾里偷偷观察你~",
                1680,
            ),
            PetActionDef(
                "mink_gem_hoard",
                "藏起闪亮宝贝",
                5.4,
                1.3,
                "亮晶晶的小宝贝归我啦，分你一半好运！",
                1510,
            ),
        ),
        shared_actions=_animal_shared_actions("啾——嚏！软糯长条都抖成波浪啦~"),
        particle_palette=("#FFF6E5", "#F9D5A7", "#93C5FD"),
        aura_rgb=((255, 238, 206), (186, 224, 255)),
        exhale_rgb=((246, 238, 224), (174, 208, 240)),
        pat_messages=(
            "啾啾～摸摸奶油软毛，身体拉长给你看！",
            "离下次起身还有 {rem}，先一起伸个长条懒腰吧~",
            "亮晶晶的好运分你一颗，工作别太拼命哦！",
            "双击我可以快速调计时或记备忘，啾~",
        ),
        bliss_messages=(
            "唔啾～顺着背脊撸好软好舒服，要融化成面条啦！",
            "嘿嘿，再蹭两下我就把私藏小宝石分你一颗~",
            "软乎乎贴贴！今天也要闪闪发光哦~",
        ),
        rest_pat_messages=(
            "卷在暖烘烘针织围巾里打盹，还剩 {rem}~",
            "团成一卷奶油瑞士卷补觉中，还剩 {rem}~",
            "呼呼睡小觉，{rem} 后继续蹦哒战舞~",
        ),
        exercise_cheers=(
            "咻咻拉长身体，跟着节奏超丝滑~",
            "柔韧度满分！再坚持 {rem} 完成~",
            "摸摸奶油小团子充电，松肩活血超有效~",
            "坐着也能像水貂一样灵巧舒展，棒呆啦~",
        ),
        dizzy_message="啾哇哇被戳晕啦～软条条都绕成毛线球咯！",
        sneeze_message="啾——嚏！软糯长条都抖成波浪啦~",
        cry_template="啾呜呜…别欺负{name}啦，快起身喝口水抱抱我吧！",
        rest_busy_message="正钻在暖呼呼的围巾里卷成一团打盹呢，休息完再陪你玩~",
    ),
    "red_panda": PetSpeciesDef(
        style_key="red_panda",
        name="软萌小熊猫",
        subtitle="举手威吓 · 大尾",
        menu_label="软萌小熊猫（憨萌）",
        renderer_kind="vector_animal",
        signature_actions=(
            PetActionDef(
                "panda_scare_pose",
                "经典举手威吓",
                5.4,
                1.45,
                "举高双手威吓你！快起身喝水活动一下！",
                1110,
            ),
            PetActionDef(
                "panda_tail_hug",
                "抱住蓬松大尾巴",
                5.8,
                1.35,
                "大尾巴暖烘烘的，抱着超有安全感~",
                1290,
            ),
            PetActionDef(
                "panda_apple_munch",
                "啃脆甜红苹果",
                5.8,
                1.35,
                "咔嚓咔嚓！脆甜红苹果最治愈啦~",
                1290,
            ),
            PetActionDef(
                "panda_leaf_roll",
                "枫叶打滚撒欢",
                4.2,
                1.25,
                "咕噜咕噜滚过枫叶堆，超开心！",
                1050,
                moves_horizontally=True,
            ),
        ),
        shared_actions=_animal_shared_actions("阿——嚏！大尾巴上的枫叶都飞起来啦！"),
        particle_palette=("#FB923C", "#F87171", "#FDE047"),
        aura_rgb=((255, 190, 128), (255, 224, 156)),
        exhale_rgb=((255, 226, 198), (242, 146, 98)),
        pat_messages=(
            "哼哼～摸摸白边小圆耳，勉强不举手吓你啦！",
            "离下次起身还有 {rem}，坚持完奖励脆甜红苹果~",
            "工作累了就抱抱我的蓬松大尾巴充会儿电吧！",
            "双击我可以快速调计时或记备忘哦~",
        ),
        bliss_messages=(
            "唔嗯～揉揉毛茸茸大尾巴，整只熊都化开啦！",
            "嘿嘿，再多顺两下毛就分你半个脆红苹果~",
            "蹭蹭暖烘烘的你，今天也要元气十足哦！",
        ),
        rest_pat_messages=(
            "把蓬松大尾巴当被子盖着打盹，还剩 {rem}~",
            "窝在秋日枫叶软垫里补觉中，还剩 {rem}~",
            "抱紧尾巴安心小憩，{rem} 后继续精神开工~",
        ),
        exercise_cheers=(
            "举高双爪一起动起来，超有气势~",
            "太稳啦！再坚持 {rem} 就能啃苹果庆祝~",
            "摸摸蓬松大尾巴充电，动作慢而到位更棒~",
            "坐着也能轻松活血舒筋，为你鼓掌！",
        ),
        dizzy_message="哎呀呀被戳晕啦～大尾巴上的条纹都在转圈圈！",
        sneeze_message="阿——嚏！大尾巴上的枫叶都飞起来啦！",
        cry_template="呜呜呜…别欺负{name}啦，再不喝水休息我就举手威吓你哦！",
        rest_busy_message="正抱着蓬松大尾巴当小被子打盹呢，等休息结束再陪你玩~",
    ),
    "lop_bunny": PetSpeciesDef(
        style_key="lop_bunny",
        name="糯米垂耳兔",
        subtitle="长耳 · 啃胡萝卜",
        menu_label="糯米垂耳兔（软萌）",
        renderer_kind="vector_animal",
        signature_actions=(
            PetActionDef(
                "bunny_carrot_munch",
                "抱胡萝卜咔嚓啃",
                5.8,
                1.4,
                "咔嚓咔嚓啃胡萝卜，顺便保护眼睛哦~",
                1210,
            ),
            PetActionDef(
                "bunny_binky_jump",
                "开心螺旋兔跳",
                4.4,
                1.35,
                "咻啪！开心到起飞螺旋兔跳！",
                930,
            ),
            PetActionDef(
                "bunny_ear_groom",
                "洗脸理长耳朵",
                5.6,
                1.35,
                "把长耳朵梳得软软蓬蓬的~",
                1320,
            ),
            PetActionDef(
                "bunny_loaf_melt",
                "融化成兔兔麻薯",
                6.4,
                1.35,
                "融化成一颗圆鼓鼓的兔兔麻薯啦…",
                1440,
            ),
        ),
        shared_actions=_animal_shared_actions("噗——嚏！长耳朵都甩成小蝴蝶结啦~"),
        particle_palette=("#FBCFE8", "#FFF1F2", "#FDBA74"),
        aura_rgb=((255, 206, 224), (255, 232, 204)),
        exhale_rgb=((255, 232, 240), (244, 168, 198)),
        pat_messages=(
            "软乎乎～摸摸长垂耳，小鼻子一耸一耸的！",
            "离下次起身还有 {rem}，记得眺望远处护护眼哦~",
            "累了就跟我一起融化成糯米小麻薯歇一会儿吧！",
            "双击我可以快速调计时或记备忘哦~",
        ),
        bliss_messages=(
            "唔嗯～顺着长垂耳摸下来好治愈，要融化成麻薯啦！",
            "嘿嘿，开心到想原地来一个螺旋兔跳~",
            "软糯贴贴！今天也要被温柔好运包围哦~",
        ),
        rest_pat_messages=(
            "融化成一颗糯米兔兔麻薯打盹中，还剩 {rem}~",
            "用长垂耳盖住脸颊小憩中，还剩 {rem}~",
            "抱紧小胡萝卜安心补觉，{rem} 后元气回归~",
        ),
        exercise_cheers=(
            "轻盈跟上节拍，像兔兔一样灵动舒展~",
            "超棒的节奏！再坚持 {rem} 就完成啦~",
            "摸摸长垂耳充能，放慢呼吸肩颈更放松~",
            "坐着也能轻松活血护眼，给你点个大赞~",
        ),
        dizzy_message="唔呀呀被戳晕啦～胡萝卜和小星星都在绕着长耳朵飞！",
        sneeze_message="噗——嚏！长耳朵都甩成小蝴蝶结啦~",
        cry_template="呜呜呜…别欺负{name}啦，长耳朵都垂下来了，快去喝水吧！",
        rest_busy_message="正融化成软糯兔兔麻薯呼呼打盹呢，休息完再陪你玩~",
    ),
}

DEFAULT_PET_NAMES: frozenset[str] = frozenset(
    {
        *(spec.name for spec in PET_SPECIES.values()),
        "异色菊花梨",
        "原色菊花梨",
        "菊花梨",
    }
)

ALL_SIGNATURE_ACTION_KEYS: frozenset[str] = frozenset(
    action.key
    for spec in PET_SPECIES.values()
    for action in spec.signature_actions
)


# ---------------------------------------------------------------------------
# Query Helpers
# ---------------------------------------------------------------------------
def get_pet_spec(style_key: str) -> PetSpeciesDef:
    """Return the `PetSpeciesDef` for `style_key`, falling back to `juhuali_yise`."""
    return PET_SPECIES.get(style_key, PET_SPECIES["juhuali_yise"])


def get_menu_actions(style_key: str) -> tuple[list[PetActionDef], list[PetActionDef]]:
    """Return `(signature_actions, shared_actions)` for context menu presentation."""
    if style_key == "custom":
        return ([], list(_CUSTOM_SHARED_ACTIONS))
    spec = get_pet_spec(style_key)
    return (list(spec.signature_actions), list(spec.shared_actions))


def get_action_def(style_key: str, action_key: str) -> PetActionDef | None:
    """Look up a `PetActionDef` valid for `style_key`, or `None` if unsupported."""
    if action_key == "joy_hop":
        return _JOY_HOP_ACTION
    sig_list, shared_list = get_menu_actions(style_key)
    for act in sig_list:
        if act.key == action_key:
            return act
    for act in shared_list:
        if act.key == action_key:
            return act
    return None


def is_action_valid_for_style(style_key: str, action_key: str) -> bool:
    """Return whether `action_key` is supported by `style_key`."""
    return get_action_def(style_key, action_key) is not None


def get_auto_behavior_pool(
    style_key: str,
    hour: int,
    free_roam: bool,
) -> list[tuple[str, float]]:
    """Return weighted autonomous living behaviors valid for `style_key`."""
    yawn_w = 1.7 if (13 <= hour <= 15 or hour >= 19) else 0.8

    if style_key == "custom":
        pool: list[tuple[str, float]] = [
            ("sneeze", 1.1),
            ("sing_hum", 1.3),
            ("bee_visit", 1.1),
            ("joy_hop", 1.0),
            ("yawn_stretch", yawn_w),
        ]
        if free_roam:
            pool.append(("walk", 2.8))
            pool.append(("roll_tumble", 1.3))
        else:
            pool.append(("roll_tumble", 0.9))
        return pool

    spec = get_pet_spec(style_key)
    is_juhuali = spec.renderer_kind == "juhuali_rig"
    pool = []

    for act in spec.signature_actions:
        if act.weight <= 0.0:
            continue
        w = act.weight
        if act.moves_horizontally and not free_roam:
            w *= 0.75
        pool.append((act.key, w))

    for act in spec.shared_actions:
        if act.key == "cry_pout":
            continue
        if act.key == "walk":
            if free_roam:
                pool.append(("walk", 2.8 if is_juhuali else act.weight))
            continue
        if act.key == "roll_tumble":
            if free_roam:
                pool.append(("roll_tumble", 1.3 if is_juhuali else act.weight))
            else:
                pool.append(("roll_tumble", 0.9 if is_juhuali else 0.8))
            continue
        if act.key == "yawn_stretch":
            pool.append(("yawn_stretch", yawn_w))
            continue
        if act.weight > 0.0:
            pool.append((act.key, act.weight))

    pool.append(("joy_hop", 1.0))
    return pool
