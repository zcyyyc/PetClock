"""Seated blood-circulation exercise catalog, routines, and rhythm cycle engine.

All 18 exercises are designed to be performed right at the desk without leaving
your chair, targeting lower-limb venous return, cervical/shoulder decompression,
lumbar/spine mobilization, hand/wrist circulation, oxygenation, and eye relaxation.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Literal

ExerciseCategory = Literal[
    "下肢循环",
    "肩颈放松",
    "腰背舒展",
    "手腕上肢",
    "呼吸护眼",
]

EXERCISE_CATEGORIES: tuple[ExerciseCategory, ...] = (
    "下肢循环",
    "肩颈放松",
    "腰背舒展",
    "手腕上肢",
    "呼吸护眼",
)

EXERCISE_CATEGORY_COLORS: dict[str, str] = {
    "下肢循环": "#10B981",
    "肩颈放松": "#0EA5E9",
    "腰背舒展": "#8B5CF6",
    "手腕上肢": "#F59E0B",
    "呼吸护眼": "#06B6D4",
}

StealthLevel = Literal["stealth", "gentle", "stretch"]

STEALTH_LABELS: dict[StealthLevel, str] = {
    "stealth": "隐蔽可做",
    "gentle": "坐姿轻动",
    "stretch": "舒展放松",
}

ViewMode = Literal[
    "side_seated",
    "front_upper",
    "foot_closeup",
    "hand_closeup",
    "vision_field",
]

VIEW_MODE_LABELS: dict[ViewMode, str] = {
    "side_seated": "侧面坐姿",
    "front_upper": "正面镜面",
    "foot_closeup": "足踝特写",
    "hand_closeup": "手腕特写",
    "vision_field": "宽幅护眼",
}


CueSound = Literal[
    "up",
    "down",
    "hold",
    "release",
    "open",
    "close",
    "left",
    "right",
    "center",
    "circle",
    "shake",
    "inhale",
    "exhale",
    "eyes_close",
    "eyes_open",
]


@dataclass(frozen=True)
class ExerciseStep:
    """One timed phase inside an exercise repetition cycle."""

    label: str
    detail: str
    duration_sec: float
    anim_phase: str
    cue_sound: CueSound = "center"
    voice_key: str = ""
    voice_text: str = ""


@dataclass(frozen=True)
class SeatedExercise:
    """A seated blood-circulation desk exercise linked with human FK guide & 菊花梨 choreography."""

    id: str
    name: str
    category: ExerciseCategory
    anim_id: str
    duration_sec: int
    cycle_steps: tuple[ExerciseStep, ...]
    benefit: str
    how_to: str
    stealth_level: StealthLevel
    vitality_reward: int
    pet_intro: str
    pet_outro: str
    view_mode: ViewMode
    mirror_mode: bool
    target_area: str
    avoid_tip: str
    breathing_cue: str
    prep_cue: str

    @property
    def cycle_duration(self) -> float:
        return sum(max(0.1, s.duration_sec) for s in self.cycle_steps)


@dataclass(frozen=True)
class ExerciseRoutine:
    """A curated multi-step seated workout playlist."""

    id: str
    name: str
    subtitle: str
    exercise_ids: tuple[str, ...]
    accent_hex: str
    badge: str


@dataclass(frozen=True)
class ExerciseCycleState:
    """Real-time rhythm state at a given elapsed time inside an exercise."""

    step_index: int
    step: ExerciseStep
    step_progress: float  # 0.0 .. 1.0
    step_remaining_sec: float
    rep_number: int  # 1-based current repetition
    total_reps: int


EXERCISES: tuple[SeatedExercise, ...] = (
    # ------------------------------------------------------------------
    # 1. 下肢循环 (Lower-Limb Venous Return — Calf Muscle Pump!)
    # ------------------------------------------------------------------
    SeatedExercise(
        id="ankle_pump",
        name="踝泵促循环",
        category="下肢循环",
        anim_id="ex_ankle_pump",
        duration_sec=48,
        cycle_steps=(
            ExerciseStep(
                "勾脚尖",
                "脚背回勾，拉紧小腿后侧",
                3.0,
                "up",
                cue_sound="up",
                voice_key="ankle_up",
                voice_text="勾脚尖",
            ),
            ExerciseStep(
                "绷脚尖",
                "脚背下压，推动静脉回流",
                3.0,
                "down",
                cue_sound="down",
                voice_key="ankle_down",
                voice_text="绷脚尖",
            ),
        ),
        benefit="激活小腿肌泵，缓解久坐脚胀",
        how_to="双腿微伸，交替最大幅度勾脚与绷脚",
        stealth_level="stealth",
        vitality_reward=12,
        pet_intro="桌下动脚尖，一起泵血吧~",
        pet_outro="泵血完成，双脚暖呼呼啦~",
        view_mode="foot_closeup",
        mirror_mode=False,
        target_area="小腿 · 脚踝",
        avoid_tip="做足幅度，勿草率轻晃脚尖",
        breathing_cue="勾脚吸气，绷脚呼气",
        prep_cue="双腿微伸，脚跟轻着地",
    ),
    SeatedExercise(
        id="heel_raise",
        name="坐姿提踵",
        category="下肢循环",
        anim_id="ex_heel_raise",
        duration_sec=45,
        cycle_steps=(
            ExerciseStep(
                "踮脚跟",
                "前脚掌踩实，抬高脚跟停顿",
                2.5,
                "up",
                cue_sound="up",
                voice_key="heel_up",
                voice_text="踮脚跟",
            ),
            ExerciseStep(
                "慢落下",
                "控制小腿，轻柔放回脚跟",
                2.5,
                "down",
                cue_sound="down",
                voice_key="heel_down",
                voice_text="慢落下",
            ),
        ),
        benefit="收缩小腿肌群，赶走冰凉酸胀",
        how_to="双脚平放，有节奏地反复踮高与慢落",
        stealth_level="stealth",
        vitality_reward=12,
        pet_intro="踩稳地板，一起悄悄踮脚~",
        pet_outro="提踵打卡，小腿轻快多啦~",
        view_mode="foot_closeup",
        mirror_mode=False,
        target_area="腓肠肌 · 比目鱼肌",
        avoid_tip="慢落脚跟，勿直接砸向地面",
        breathing_cue="踮脚呼气，落回吸气",
        prep_cue="双脚平踩地，与肩同宽",
    ),
    SeatedExercise(
        id="ankle_circle",
        name="脚踝画圈",
        category="下肢循环",
        anim_id="ex_ankle_circle",
        duration_sec=48,
        cycle_steps=(
            ExerciseStep(
                "顺时针圈",
                "脚尖带动脚踝缓慢画大圈",
                4.0,
                "circle_cw",
                cue_sound="circle",
                voice_key="circle_cw",
                voice_text="顺时针画圈",
            ),
            ExerciseStep(
                "逆时针圈",
                "反方向画大圈，松解踝关节",
                4.0,
                "circle_ccw",
                cue_sound="circle",
                voice_key="circle_ccw",
                voice_text="逆时针画圈",
            ),
        ),
        benefit="松解踝关节，打通足尖微循环",
        how_to="双脚微离地，固定小腿交替画大圆",
        stealth_level="stealth",
        vitality_reward=12,
        pet_intro="转转小脚丫，给脚踝放松~",
        pet_outro="脚踝好灵活，足尖暖暖的~",
        view_mode="foot_closeup",
        mirror_mode=False,
        target_area="踝关节 · 足部末梢",
        avoid_tip="固定小腿，只靠脚踝发力",
        breathing_cue="匀速深呼吸，柔和换气",
        prep_cue="双脚微离地，小腿放松",
    ),
    SeatedExercise(
        id="leg_extend",
        name="直腿勾脚",
        category="下肢循环",
        anim_id="ex_leg_extend",
        duration_sec=48,
        cycle_steps=(
            ExerciseStep(
                "伸左腿",
                "左腿缓缓抬平，回勾脚尖",
                4.0,
                "left",
                cue_sound="left",
                voice_key="leg_left",
                voice_text="伸左腿",
            ),
            ExerciseStep(
                "伸右腿",
                "右腿缓缓抬平，回勾脚尖",
                4.0,
                "right",
                cue_sound="right",
                voice_key="leg_right",
                voice_text="伸右腿",
            ),
        ),
        benefit="激活大腿肌群，防膝僵促回血",
        how_to="背靠椅背，左右腿交替抬平并勾脚",
        stealth_level="stealth",
        vitality_reward=14,
        pet_intro="左右交替伸腿，唤醒大腿~",
        pet_outro="大腿膝盖都暖起来啦，赞~",
        view_mode="side_seated",
        mirror_mode=False,
        target_area="大腿前侧 · 膝周",
        avoid_tip="勿猛甩膝盖或后仰借力",
        breathing_cue="抬腿呼气，放下吸气",
        prep_cue="背轻靠椅背，双脚踩地",
    ),
    SeatedExercise(
        id="knee_march",
        name="坐姿踏步",
        category="下肢循环",
        anim_id="ex_knee_march",
        duration_sec=40,
        cycle_steps=(
            ExerciseStep(
                "抬左膝",
                "收核心轻抬左膝，轻落脚步",
                1.25,
                "left",
                cue_sound="left",
                voice_key="march_left",
                voice_text="左",
            ),
            ExerciseStep(
                "抬右膝",
                "换右膝轻快抬高，稳住节拍",
                1.25,
                "right",
                cue_sound="right",
                voice_key="march_right",
                voice_text="右",
            ),
        ),
        benefit="温和提心率，快速驱散犯困",
        how_to="挺直腰背，原地轻快交替抬高双膝",
        stealth_level="gentle",
        vitality_reward=15,
        pet_intro="一二一原地踏步，赶走困意",
        pet_outro="血脉唤醒啦，瞬间精神百倍",
        view_mode="side_seated",
        mirror_mode=False,
        target_area="髋屈肌 · 下肢动脉",
        avoid_tip="勿驼背塌腰，轻抬轻落",
        breathing_cue="每抬两步一吸一呼",
        prep_cue="坐椅前半段，挺直腰背",
    ),
    # ------------------------------------------------------------------
    # 2. 肩颈放松 (Cervical & Shoulder Decompression)
    # ------------------------------------------------------------------
    SeatedExercise(
        id="neck_tilt",
        name="颈部侧倾",
        category="肩颈放松",
        anim_id="ex_neck_tilt",
        duration_sec=48,
        cycle_steps=(
            ExerciseStep(
                "向左倾",
                "左耳轻靠左肩，右肩下沉",
                4.0,
                "left",
                cue_sound="left",
                voice_key="neck_left",
                voice_text="向左倾",
            ),
            ExerciseStep(
                "回正",
                "轻柔回到中立位，匀气",
                2.0,
                "center",
                cue_sound="center",
                voice_key="center",
                voice_text="回正",
            ),
            ExerciseStep(
                "向右倾",
                "右耳轻靠右肩，左肩下沉",
                4.0,
                "right",
                cue_sound="right",
                voice_key="neck_right",
                voice_text="向右倾",
            ),
            ExerciseStep(
                "回正",
                "回到正中，感受颈侧放松",
                2.0,
                "center",
                cue_sound="center",
                voice_key="center",
                voice_text="回正",
            ),
        ),
        benefit="松解紧绷颈侧，缓解头沉颈酸",
        how_to="双肩下沉，头部缓慢向两侧轻柔倾倒",
        stealth_level="gentle",
        vitality_reward=12,
        pet_intro="慢慢歪歪头，动作要轻柔~",
        pet_outro="脖子松开啦，脑袋清亮多啦",
        view_mode="front_upper",
        mirror_mode=True,
        target_area="斜方肌 · 颈侧肌群",
        avoid_tip="勿耸肩凑耳，切忌猛甩头",
        breathing_cue="呼气侧倾，吸气回正",
        prep_cue="端坐正视，双肩下沉",
    ),
    SeatedExercise(
        id="chin_tuck",
        name="收下巴",
        category="肩颈放松",
        anim_id="ex_chin_tuck",
        duration_sec=42,
        cycle_steps=(
            ExerciseStep(
                "收下巴",
                "平视前方，下巴水平后移",
                4.0,
                "hold",
                cue_sound="hold",
                voice_key="chin_in",
                voice_text="收下巴",
            ),
            ExerciseStep(
                "轻放松",
                "缓慢还原，头顶轻向上提",
                3.0,
                "release",
                cue_sound="release",
                voice_key="relax",
                voice_text="放松",
            ),
        ),
        benefit="改善探颈体态，减轻颈椎压迫",
        how_to="平视不低头，下巴水平向后平移拉长",
        stealth_level="stealth",
        vitality_reward=12,
        pet_intro="告别乌龟颈，拉长天鹅颈~",
        pet_outro="天鹅颈打卡，颈椎轻松多啦",
        view_mode="side_seated",
        mirror_mode=False,
        target_area="颈深屈肌 · 后颈",
        avoid_tip="勿低头缩脖，保持视线水平",
        breathing_cue="呼气后收，吸气放松",
        prep_cue="挺直上背，视线平视",
    ),
    SeatedExercise(
        id="shoulder_roll",
        name="双肩绕环",
        category="肩颈放松",
        anim_id="ex_shoulder_roll",
        duration_sec=40,
        cycle_steps=(
            ExerciseStep(
                "向前绕肩",
                "双肩向前向上缓慢画大圆",
                2.5,
                "circle_cw",
                cue_sound="up",
                voice_key="sh_fwd",
                voice_text="向前绕肩",
            ),
            ExerciseStep(
                "向后展开",
                "肩胛后夹下沉，彻底展胸",
                2.5,
                "circle_ccw",
                cue_sound="open",
                voice_key="sh_back",
                voice_text="向后展开",
            ),
        ),
        benefit="润滑肩袖关节，扫除肩背沉重",
        how_to="双臂自然垂放，肩峰带动缓慢画大圆",
        stealth_level="gentle",
        vitality_reward=12,
        pet_intro="双肩画大圈，甩飞酸痛感~",
        pet_outro="肩膀轻飘飘，舒服得冒泡~",
        view_mode="front_upper",
        mirror_mode=True,
        target_area="肩袖 · 肩胛骨周围",
        avoid_tip="勿甩臂代偿，头部保持稳定",
        breathing_cue="前上吸气，后下呼气",
        prep_cue="端坐椅上，双臂自然垂",
    ),
    SeatedExercise(
        id="shoulder_shrug",
        name="耸肩泄压",
        category="肩颈放松",
        anim_id="ex_shoulder_shrug",
        duration_sec=42,
        cycle_steps=(
            ExerciseStep(
                "吸气耸肩",
                "深吸气，双肩高耸贴近耳朵",
                3.0,
                "up",
                cue_sound="inhale",
                voice_key="shrug_up",
                voice_text="吸气耸肩",
            ),
            ExerciseStep(
                "呼气沉肩",
                "长呼气瞬间卸力，彻底沉肩",
                4.0,
                "down",
                cue_sound="exhale",
                voice_key="shrug_down",
                voice_text="呼气沉肩",
            ),
        ),
        benefit="先收后松泵血，冲散肩颈乳酸",
        how_to="吸气用力耸肩蓄力，呼气瞬间彻底松肩",
        stealth_level="gentle",
        vitality_reward=12,
        pet_intro="吸气缩成梨，呼气大松肩~",
        pet_outro="卸下重担啦，超解压满分~",
        view_mode="front_upper",
        mirror_mode=True,
        target_area="斜方肌 · 肩颈肌泵",
        avoid_tip="勿前缩头颈，落肩要松到底",
        breathing_cue="吸气耸肩，长呼沉肩",
        prep_cue="坐直松下巴，双臂下垂",
    ),
    # ------------------------------------------------------------------
    # 3. 腰背舒展 (Lumbar, Spine & Glute Circulation)
    # ------------------------------------------------------------------
    SeatedExercise(
        id="glute_squeeze",
        name="臀肌激活",
        category="腰背舒展",
        anim_id="ex_glute_squeeze",
        duration_sec=42,
        cycle_steps=(
            ExerciseStep(
                "夹紧臀部",
                "坐稳默默夹紧双侧臀肌核心",
                4.0,
                "hold",
                cue_sound="hold",
                voice_key="glute_hold",
                voice_text="夹紧臀部",
            ),
            ExerciseStep(
                "彻底放松",
                "缓慢松开，感受温热血流",
                3.0,
                "release",
                cue_sound="release",
                voice_key="relax",
                voice_text="放松",
            ),
        ),
        benefit="唤醒久坐臀肌，畅通盆底血流",
        how_to="端坐不动，交替用力夹紧臀部与彻底放松",
        stealth_level="stealth",
        vitality_reward=13,
        pet_intro="超隐蔽必杀，悄悄夹紧发力",
        pet_outro="臀部重新通血唤醒，超稳~",
        view_mode="side_seated",
        mirror_mode=False,
        target_area="臀大肌 · 骨盆底",
        avoid_tip="发力勿憋气，上半身保持放松",
        breathing_cue="呼气夹紧，吸气放松",
        prep_cue="双脚踩地，端坐椅中央",
    ),
    SeatedExercise(
        id="chest_open",
        name="W字扩胸",
        category="腰背舒展",
        anim_id="ex_chest_open",
        duration_sec=48,
        cycle_steps=(
            ExerciseStep(
                "扩胸夹背",
                "屈肘呈W字后拉，夹紧肩胛",
                4.0,
                "open",
                cue_sound="open",
                voice_key="chest_open",
                voice_text="扩胸夹背",
            ),
            ExerciseStep(
                "回正放松",
                "双臂回前放松，均匀呼吸",
                2.0,
                "close",
                cue_sound="release",
                voice_key="relax",
                voice_text="放松",
            ),
        ),
        benefit="舒展含胸肌群，打开胸廓增氧",
        how_to="双臂屈肘呈W形，后下拉肘充分扩胸",
        stealth_level="stretch",
        vitality_reward=14,
        pet_intro="张开双臂，像梨花盛开扩胸",
        pet_outro="胸口打开啦，呼吸又深又爽",
        view_mode="front_upper",
        mirror_mode=True,
        target_area="胸大肌 · 中下斜方",
        avoid_tip="勿耸肩塌腰，专注夹紧肩胛",
        breathing_cue="吸气扩胸，呼气回正",
        prep_cue="离桌半步，屈肘举体侧",
    ),
    SeatedExercise(
        id="seated_twist",
        name="脊柱扭转",
        category="腰背舒展",
        anim_id="ex_seated_twist",
        duration_sec=48,
        cycle_steps=(
            ExerciseStep(
                "向左转体",
                "右手扶左膝，呼气轻转向左",
                5.0,
                "left",
                cue_sound="left",
                voice_key="twist_left",
                voice_text="向左转体",
            ),
            ExerciseStep(
                "回正",
                "吸气柔和转回正面",
                1.0,
                "center",
                cue_sound="center",
                voice_key="center",
                voice_text="回正",
            ),
            ExerciseStep(
                "向右转体",
                "左手扶右膝，呼气轻转向右",
                5.0,
                "right",
                cue_sound="right",
                voice_key="twist_right",
                voice_text="向右转体",
            ),
            ExerciseStep(
                "回正",
                "吸气柔和转回正面",
                1.0,
                "center",
                cue_sound="center",
                voice_key="center",
                voice_text="回正",
            ),
        ),
        benefit="温和按摩脊柱，缓解久坐僵腰",
        how_to="骨盆朝前，手扶对侧膝随呼气轻转",
        stealth_level="stretch",
        vitality_reward=14,
        pet_intro="左右轻扭扭，给脊柱上润滑",
        pet_outro="小腰咔哒松快，弹性满满~",
        view_mode="front_upper",
        mirror_mode=True,
        target_area="胸腰椎 · 腹斜肌",
        avoid_tip="先挺直脊柱，勿驼背硬拧腰",
        breathing_cue="吸气延展，呼气轻转",
        prep_cue="双脚踩稳，膝盖朝正前",
    ),
    SeatedExercise(
        id="seated_cat_cow",
        name="猫牛波浪背",
        category="腰背舒展",
        anim_id="ex_seated_cat_cow",
        duration_sec=48,
        cycle_steps=(
            ExerciseStep(
                "吸气挺胸",
                "手搭膝盖，吸气开胸微抬头",
                4.0,
                "open",
                cue_sound="inhale",
                voice_key="cat_inhale",
                voice_text="吸气挺胸",
            ),
            ExerciseStep(
                "呼气拱背",
                "呼气收腹低头，背部如拱桥",
                4.0,
                "close",
                cue_sound="exhale",
                voice_key="cat_exhale",
                voice_text="呼气拱背",
            ),
        ),
        benefit="逐节活动脊柱，促躯干气血",
        how_to="手搭双膝，随呼吸交替挺胸与拱背",
        stealth_level="gentle",
        vitality_reward=14,
        pet_intro="挺胸晒太阳，拱背团小圆~",
        pet_outro="整条脊柱暖融融活起来啦~",
        view_mode="side_seated",
        mirror_mode=False,
        target_area="脊柱 · 胸腰筋膜",
        avoid_tip="勿过度仰颈，核心带动轻弯",
        breathing_cue="吸气挺胸，呼气拱背",
        prep_cue="坐椅前半段，手搭双膝",
    ),
    # ------------------------------------------------------------------
    # 4. 手腕上肢 (Hands, Wrists & Upper Limbs)
    # ------------------------------------------------------------------
    SeatedExercise(
        id="wrist_shake",
        name="绕腕抖手",
        category="手腕上肢",
        anim_id="ex_wrist_shake",
        duration_sec=40,
        cycle_steps=(
            ExerciseStep(
                "转动手腕",
                "虚握双拳，内外柔和转手腕",
                5.0,
                "circle_cw",
                cue_sound="circle",
                voice_key="wrist_roll",
                voice_text="转动手腕",
            ),
            ExerciseStep(
                "放松抖手",
                "张开五指，如甩水珠般轻抖",
                5.0,
                "shake",
                cue_sound="shake",
                voice_key="wrist_shake",
                voice_text="放松抖手",
            ),
        ),
        benefit="松解腕管指节，促指尖回血",
        how_to="虚握拳交替绕腕，再彻底松手轻抖",
        stealth_level="gentle",
        vitality_reward=11,
        pet_intro="甩甩手腕，抖掉酸胀水珠~",
        pet_outro="十指暖呼呼，打字手感up",
        view_mode="hand_closeup",
        mirror_mode=True,
        target_area="腕管 · 前臂与指尖",
        avoid_tip="勿死攥僵甩，手腕要松软",
        breathing_cue="轻松呼吸，随抖动卸力",
        prep_cue="离开键鼠，前臂轻抬",
    ),
    SeatedExercise(
        id="finger_spread",
        name="握拳弹指",
        category="手腕上肢",
        anim_id="ex_finger_spread",
        duration_sec=36,
        cycle_steps=(
            ExerciseStep(
                "握紧拳头",
                "十指收拢攥紧，前臂发力",
                3.0,
                "close",
                cue_sound="close",
                voice_key="fist_close",
                voice_text="握紧拳头",
            ),
            ExerciseStep(
                "张开五指",
                "用力撑开十指至指尖延展",
                3.0,
                "open",
                cue_sound="open",
                voice_key="fist_open",
                voice_text="张开五指",
            ),
        ),
        benefit="手掌肌群泵血，改善手凉僵麻",
        how_to="攥拳停顿后用力撑开五指，交替循环",
        stealth_level="stealth",
        vitality_reward=10,
        pet_intro="握拳再弹开，像花瓣绽放~",
        pet_outro="掌心微微发热，手暖多啦~",
        view_mode="hand_closeup",
        mirror_mode=True,
        target_area="手掌屈伸肌 · 前臂",
        avoid_tip="撑开时拉宽指缝，勿半张应付",
        breathing_cue="握拳吸气，弹指呼气",
        prep_cue="双手轻置桌面或胸前",
    ),
    SeatedExercise(
        id="overhead_reach",
        name="举臂伸懒腰",
        category="手腕上肢",
        anim_id="ex_overhead_reach",
        duration_sec=42,
        cycle_steps=(
            ExerciseStep(
                "向上伸展",
                "十指交扣翻掌，向上拉长",
                4.0,
                "up",
                cue_sound="up",
                voice_key="reach_up",
                voice_text="向上伸展",
            ),
            ExerciseStep(
                "向左微弯",
                "举臂轻倒向左，拉伸右腰",
                3.0,
                "left",
                cue_sound="left",
                voice_key="bend_left",
                voice_text="向左微弯",
            ),
            ExerciseStep(
                "向右微弯",
                "举臂轻倒向右，舒展左肋",
                3.0,
                "right",
                cue_sound="right",
                voice_key="bend_right",
                voice_text="向右微弯",
            ),
            ExerciseStep(
                "放下双臂",
                "随呼气慢落双臂，彻底松肩",
                4.0,
                "down",
                cue_sound="down",
                voice_key="arms_down",
                voice_text="放下双臂",
            ),
        ),
        benefit="拉开躯干通道，提神解压醒脑",
        how_to="十指交扣上举伸展，左右微弯再慢落",
        stealth_level="stretch",
        vitality_reward=14,
        pet_intro="伸个大懒腰，向阳光生长~",
        pet_outro="舒坦！感觉长高了两厘米~",
        view_mode="front_upper",
        mirror_mode=True,
        target_area="背阔肌 · 肋间肌",
        avoid_tip="臀部稳坐不翘，勿耸肩夹颈",
        breathing_cue="上举吸气，侧弯落臂呼气",
        prep_cue="坐稳椅面，十指胸前扣",
    ),
    # ------------------------------------------------------------------
    # 5. 呼吸护眼 (Oxygenation & Vision Circulation)
    # ------------------------------------------------------------------
    SeatedExercise(
        id="belly_breath",
        name="4-2-6 呼吸",
        category="呼吸护眼",
        anim_id="ex_belly_breath",
        duration_sec=48,
        cycle_steps=(
            ExerciseStep(
                "慢吸 4s",
                "鼻腔慢吸4秒，腹部轻鼓",
                4.0,
                "inhale",
                cue_sound="inhale",
                voice_key="breath_in",
                voice_text="慢吸气",
            ),
            ExerciseStep(
                "轻停 2s",
                "轻屏息2秒，充分换气",
                2.0,
                "hold",
                cue_sound="hold",
                voice_key="breath_hold",
                voice_text="停住",
            ),
            ExerciseStep(
                "慢呼 6s",
                "抿嘴长呼6秒，彻底沉肩",
                6.0,
                "exhale",
                cue_sound="exhale",
                voice_key="breath_out",
                voice_text="慢呼气",
            ),
        ),
        benefit="提升血氧平心率，快速稳情绪",
        how_to="一手放胸一手放腹，4吸2停6慢呼",
        stealth_level="stealth",
        vitality_reward=13,
        pet_intro="吸气鼓肚皮，呼气软沉肩~",
        pet_outro="大脑氧气满满，透亮又宁静",
        view_mode="side_seated",
        mirror_mode=False,
        target_area="膈肌 · 血氧与神经",
        avoid_tip="吸气勿耸肩，让腹部起伏",
        breathing_cue="4吸 · 2停 · 6慢呼",
        prep_cue="靠坐松肩，手轻放胸腹",
    ),
    SeatedExercise(
        id="eye_track",
        name="追光护眼",
        category="呼吸护眼",
        anim_id="ex_eye_track",
        duration_sec=48,
        cycle_steps=(
            ExerciseStep(
                "睁眼追光",
                "头不动，眼球柔顺追随光点",
                4.0,
                "left",
                cue_sound="eyes_open",
                voice_key="eyes_open_track",
                voice_text="睁眼追光",
            ),
            ExerciseStep(
                "∞字追光",
                "眼球随光点画∞字松睫状肌",
                4.0,
                "right",
                cue_sound="circle",
                voice_key="eyes_infinity",
                voice_text="画八字追光",
            ),
            ExerciseStep(
                "轻闭眼",
                "轻合双眼，听音睁眼",
                4.0,
                "close",
                cue_sound="eyes_close",
                voice_key="eyes_close",
                voice_text="轻轻闭眼",
            ),
        ),
        benefit="放松眼肌微循环，缓解干涩",
        how_to="头端正不动，眼球追光点并听音闭睁",
        stealth_level="stealth",
        vitality_reward=12,
        pet_intro="头别动，跟我追金色光点~",
        pet_outro="眨眨眼，双眸水润明亮多啦",
        view_mode="vision_field",
        mirror_mode=False,
        target_area="眼周 · 睫状肌",
        avoid_tip="头勿随光晃动，闭眼不挤眼",
        breathing_cue="自然眨眼，保持深呼吸",
        prep_cue="距屏一臂，头端正不动",
    ),
)

_EXERCISE_BY_ID: dict[str, SeatedExercise] = {ex.id: ex for ex in EXERCISES}


EXERCISE_ROUTINES: tuple[ExerciseRoutine, ...] = (
    ExerciseRoutine(
        id="lower_circulation",
        name="下肢回血防肿流",
        subtitle="激活小腿肌泵，告别脚胀",
        exercise_ids=("ankle_pump", "heel_raise", "leg_extend"),
        accent_hex="#10B981",
        badge="全隐蔽",
    ),
    ExerciseRoutine(
        id="neck_shoulder_relief",
        name="肩颈松绑解压操",
        subtitle="告别探颈僵肩，打通循环",
        exercise_ids=("neck_tilt", "shoulder_shrug", "shoulder_roll", "chest_open"),
        accent_hex="#0EA5E9",
        badge="解酸痛",
    ),
    ExerciseRoutine(
        id="stealth_meeting",
        name="静音隐蔽摸鱼操",
        subtitle="极小幅度，开会悄悄活血",
        exercise_ids=("ankle_pump", "glute_squeeze", "belly_breath"),
        accent_hex="#8B5CF6",
        badge="会议友好",
    ),
    ExerciseRoutine(
        id="eye_brain_refresh",
        name="护眼醒脑回血波",
        subtitle="放松眼周手腕，赶走犯困",
        exercise_ids=("eye_track", "wrist_shake", "overhead_reach"),
        accent_hex="#06B6D4",
        badge="提神醒脑",
    ),
    ExerciseRoutine(
        id="full_desk_recharge",
        name="全套工位满血操",
        subtitle="脚尖到胸廓，微循环重启",
        exercise_ids=("ankle_pump", "knee_march", "seated_cat_cow", "chest_open", "belly_breath"),
        accent_hex="#F59E0B",
        badge="深度回血",
    ),
)

_ROUTINE_BY_ID: dict[str, ExerciseRoutine] = {r.id: r for r in EXERCISE_ROUTINES}


def get_exercise(ex_id: str) -> SeatedExercise | None:
    return _EXERCISE_BY_ID.get(ex_id)


def get_routine(routine_id: str) -> ExerciseRoutine | None:
    return _ROUTINE_BY_ID.get(routine_id)


def routine_exercises(routine: ExerciseRoutine) -> list[SeatedExercise]:
    return [_EXERCISE_BY_ID[eid] for eid in routine.exercise_ids if eid in _EXERCISE_BY_ID]


def routine_total_seconds(routine: ExerciseRoutine) -> int:
    return sum(ex.duration_sec for ex in routine_exercises(routine))


def format_duration_cn(seconds: int) -> str:
    secs = max(0, int(seconds))
    mins, rem = divmod(secs, 60)
    if mins <= 0:
        return f"{rem}秒"
    if rem == 0:
        return f"{mins}分钟"
    return f"{mins}分{rem:02d}秒"


def compute_cycle_state(exercise: SeatedExercise, elapsed_sec: float) -> ExerciseCycleState:
    """Deterministically compute the active rhythm step and rep count at `elapsed_sec`."""
    steps = exercise.cycle_steps
    cycle_dur = max(0.1, exercise.cycle_duration)
    total_reps = max(1, int(round(exercise.duration_sec / cycle_dur)))
    clamped = max(0.0, float(elapsed_sec))

    rep_idx = int(clamped // cycle_dur)
    rep_number = min(total_reps, rep_idx + 1)
    in_cycle = clamped % cycle_dur

    acc = 0.0
    for idx, step in enumerate(steps):
        dur = max(0.1, step.duration_sec)
        if in_cycle < acc + dur or idx == len(steps) - 1:
            local_t = max(0.0, min(dur, in_cycle - acc))
            progress = max(0.0, min(1.0, local_t / dur))
            remaining = max(0.0, dur - local_t)
            return ExerciseCycleState(
                step_index=idx,
                step=step,
                step_progress=progress,
                step_remaining_sec=remaining,
                rep_number=rep_number,
                total_reps=total_reps,
            )
        acc += dur

    # Fallback (unreachable with non-empty steps)
    last = steps[-1]
    return ExerciseCycleState(
        step_index=len(steps) - 1,
        step=last,
        step_progress=1.0,
        step_remaining_sec=0.0,
        rep_number=total_reps,
        total_reps=total_reps,
    )


def step_start_elapsed(exercise: SeatedExercise, step_index: int) -> float:
    """Return elapsed seconds within one cycle where `step_index` begins."""
    acc = 0.0
    clamped = max(0, min(len(exercise.cycle_steps) - 1, int(step_index)))
    for i in range(clamped):
        acc += max(0.1, exercise.cycle_steps[i].duration_sec)
    return acc


def pick_recommended_exercise(
    recent_ids: list[str] | None = None,
    favorites: list[str] | None = None,
    exclude_id: str = "",
) -> SeatedExercise:
    """Pick a fresh circulation exercise avoiding recent repeats and balancing categories."""
    recent = list(recent_ids or [])
    fav_set = set(favorites or [])
    avoid_recent = set(recent[-4:])
    last_cat = ""
    if recent and recent[-1] in _EXERCISE_BY_ID:
        last_cat = _EXERCISE_BY_ID[recent[-1]].category
    elif exclude_id and exclude_id in _EXERCISE_BY_ID:
        last_cat = _EXERCISE_BY_ID[exclude_id].category

    candidates = [ex for ex in EXERCISES if ex.id != exclude_id]
    if not candidates:
        return EXERCISES[0]

    weights: list[float] = []
    for ex in candidates:
        w = 1.0
        # Strongly encourage fresh exercises not done recently
        if ex.id in avoid_recent:
            w *= 0.25
        # Encourage switching body regions for balanced blood circulation
        if last_cat and ex.category != last_cat:
            w *= 1.45
        # Give lower-limb circulation a gentle boost since it's key for sedentary blood flow
        if ex.category == "下肢循环":
            w *= 1.2
        # Slightly favor user's starred exercises
        if ex.id in fav_set:
            w *= 1.4
        weights.append(w)

    return random.choices(candidates, weights=weights, k=1)[0]
