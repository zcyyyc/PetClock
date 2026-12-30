# PetClock · 桌面宠物与久坐提醒

A cute Windows desktop pet app for sedentary reminders, seated circulation exercises, memos, and custom live avatars — built with **PyQt6**, **ModernGL**, and offline **ONNX Runtime**.

一款面向 Windows 的可爱桌面宠物应用，集**久坐提醒、工位微运动 3D 跟练、备忘定时提醒、自定义写真抠图桌宠**于一体，为每只宠物配备独立定制的矢量悬浮导航栏，支持纯离线语音引导与本地 ONNX 抠图。

---

## 主要功能 / Features

- **8 种桌宠造型（7 款内置 + 1 款自定义）& 独立定制悬浮导航栏**
  每只宠物在 `app/pet_docks/` 下都拥有独立设计的矢量悬浮导航栏（支持图标操作模式与倒计时/时钟模式、悬停/按压/暂停反馈、浅色/深色主题适配），一键触达 **暂停/继续、微运动、重置计时、备忘录、设置面板**：

  | 造型键 (`pet_style`) | 宠物名称 | 渲染方式 | 专属悬浮导航栏风格 |
  | --- | --- | --- | --- |
  | `juhuali_yise` | 异色菊花梨 | 图层骨骼 | 冰青×青梨双色瓷盘花瓣托盘，配金蕊与小黄蜂彩蛋 |
  | `juhuali_normal` | 原色菊花梨 | 图层骨骼 | 陶土花盆台沿配苔藓泥土底边、嫩芽露珠与金橙菊徽章 |
  | `shiba` | 奶黄柴犬 | 序列精灵 | 狗骨饼干铭牌配赤陶针织领巾、肉球压印与黄铜铃铛 |
  | `capybara` | 佛系卡皮巴拉 | 序列精灵 | 日式桧木温泉木桶托盘，配碧玉涟漪、柚子与袅袅热气 |
  | `mink` | 奶油小水貂 | 序列精灵 | 奶油丝绒拱垫配鼠尾草针织围巾套边、珍珠垂边与水晶星 |
  | `red_panda` | 软萌小熊猫 | 序列精灵 | 蜜色竹木牌配麻绳绑扎、条纹大尾巴与飘摇红橙枫叶 |
  | `lop_bunny` | 糯米垂耳兔 | 序列精灵 | 奶油樱粉蕾丝云朵梳妆盘，配垂耳、丝绒蝴蝶结与珍珠点 |
  | `custom` | 自定义宠物 | 2.5D 实时头像 | 切角拍立得取景框，可自动提取自定义头像主色调动态配色 |

  - 自定义宠物工坊（`custom`）：支持导入本地照片/图片，提供 `sticker` / `acrylic` / `cutout` / `crystal_orb` / `polaroid` 五种封装风格、2.5D 倾角与果冻弹性交互
  - 支持自由漫步、互动摸头、专属动作彩蛋、气泡对话、拖拽与透明度/缩放调节
- **智能久坐计时与离席检测**
  - 可配置久坐间隔、休息时长、稍后提醒（Snooze）、休息后自动重新计时
  - 通过 Windows 键鼠空闲与锁屏检测（`app/activity_monitor.py`）自动进入离席休息状态
  - 系统托盘常驻 + 单实例 IPC 唤醒
- **18 项工位微运动 + 3D 跟练窗**
  - 覆盖 5 大类别：**下肢循环、肩颈放松、腰背舒展、手腕上肢、呼吸护眼**
  - 基于 **ModernGL** 与 `assets/models/athlete.glb` 渲染 3D 动作示范
  - 内置 46 条离线中文引导语音（`assets/voice/`）与节拍提示音，支持慢速/标准节奏切换
- **备忘录与多模式定时提醒**
  - 支持定点（`once`）、每日/仅工作日（`daily`）、循环间隔（`interval`）、倒计时（`countdown`）和普通备忘（`note`）
  - 自动统计每日起身次数、休息时长、已完成备忘、微运动次数与活力值
- **音效与外观**
  - 3 种本地合成提醒音效：`kawaii_bubble`（软萌泡泡）、`music_box`（八音盒）、`marimba_pop`（糖果木琴）
  - 支持浅色 / 深色主题切换

---

## 快速开始 / Quick Start

环境要求：**Windows**，**Python 3.10+**（当前开发环境为 Python 3.14.7）。

```powershell
# 1. 克隆仓库
git clone https://github.com/zcyyyc/PetClock.git
cd PetClock

# 2. 创建并激活虚拟环境
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. 安装依赖
pip install -r requirements.txt

# 4. 启动应用
python main.py
```

运行时数据默认保存在 `data/state.json`（源码模式）或 `%LOCALAPPDATA%\PetClock\state.json`（打包后），可通过环境变量 `PETCLOCK_DATA_DIR` 覆盖。

### 关于抠图模型 `silueta.onnx`（未纳入 Git）

- `data/models/silueta.onnx`（约 42 MB）因体积较大已被 `.gitignore` 忽略，**未提交到仓库**。
- 使用自定义宠物工坊的神经网络抠图功能时，`app/avatar_matting.py` 会在首次需要时自动从内置多镜像地址下载 `silueta.onnx`（43 MB）或轻量版 `u2netp.onnx`（4.7 MB）到 `data/models/`（打包版为 `%LOCALAPPDATA%\PetClock\models\`）；也可选择 OpenCV `GrabCut` 或 `none`（免模型）。
- 若要运行 `python main.py --self-test` 或执行 PyInstaller 打包，请先确保 `data/models/silueta.onnx` 已就绪。

### 启动自检 / Self-Test

```powershell
python main.py --self-test report.json
```

自检会依次验证资源文件、全部内置宠物的图层/精灵、`athlete.glb` 3D 渲染、离线语音、本地 `silueta.onnx` 推理、WAV 音效合成及状态文件读写。

---

## 目录结构 / Project Structure

```text
PetClock/
├── main.py                      # 应用入口、单实例 IPC 与 --self-test 自检
├── requirements.txt             # Python 依赖
├── app/
│   ├── models.py                # 状态/配置/备忘数据模型与 JSON 持久化
│   ├── scheduler.py             # 久坐与备忘调度器
│   ├── activity_monitor.py      # Windows 空闲与锁屏检测
│   ├── pet_widget.py            # 桌宠主窗口、气泡与悬浮导航栏接线
│   ├── pet_docks/               # 8 种桌宠专属矢量悬浮导航栏渲染器
│   ├── pets/                    # 宠物图鉴、物种配置与动画骨骼
│   ├── chibi_renderer.py        # 菊花梨渲染与微运动编排
│   ├── live25d_engine.py        # 自定义头像 2.5D 渲染引擎
│   ├── avatar_matting.py        # 本地 ONNX 抠图（Silueta / U2NetP）与封装
│   ├── custom_avatar_dialog.py  # 自定义宠物工坊对话框
│   ├── control_panel.py         # 控制中心（计时、活力操、备忘、设置）
│   ├── exercise_studio.py       # 工位活力操选单页
│   ├── exercise_coach_window.py # 3D 跟练窗
│   ├── exercises.py             # 18 项微运动定义与编排逻辑
│   ├── studio3d/                # GLB 加载、姿态插值与 ModernGL 渲染
│   ├── sound.py / voice_coach.py# 本地 WAV 音效合成与离线语音播报
│   ├── tray_manager.py          # 系统托盘管理
│   └── icons.py / theme.py      # 矢量图标与浅/深色主题
├── assets/
│   ├── juhuali/                 # 菊花梨图层骨骼素材
│   ├── pets/                    # 5 款动物精灵序列帧
│   ├── models/                  # athlete.glb 3D 人体模型（CC0 1.0）
│   ├── voice/                   # 46 条离线中文引导语音
│   └── pet_icon.ico             # 应用图标
└── packaging/
    ├── PetClock.spec            # PyInstaller onedir 打包配置
    ├── PetClock.iss             # Inno Setup 6 安装包脚本
    └── version_info.txt         # Windows PE 版本信息
```

---

## 打包发布 / Packaging (Windows)

本地构建的 Windows 安装包（如 `release/PetClock_Setup_1.0.0.exe`，约 157 MB）因超过 GitHub 单文件限制未纳入 Git 仓库，可自行按以下步骤构建（或通过 GitHub Releases 单独分发）：

```powershell
# 1. 使用 PyInstaller 生成 onedir 目录（dist/PetClock/）
pyinstaller packaging\PetClock.spec

# 2. 使用 Inno Setup 6 编译安装程序（release/PetClock_Setup_1.0.0.exe）
iscc packaging\PetClock.iss
```

> 打包前请确保已下载 `data/models/silueta.onnx`，`packaging/PetClock.spec` 会将其一并打入 `assets/models/`。

---

## 资源致谢 / Credits

- `assets/models/athlete.glb`：来自 [Ilyomix/lift](https://github.com/Ilyomix/lift)，基于 MakeHuman 绑定人体模型，采用 **CC0 1.0 Universal** 公共领域协议（详见 [`assets/models/LICENSE.txt`](assets/models/LICENSE.txt)）。
