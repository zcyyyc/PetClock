<div align="center">
  <img src="docs/images/icon.png" width="112" alt="PetClock Icon" />
  <h1>PetClock</h1>
  <p><strong>把一只会督促你起身、陪你做工位活力操的可爱桌面宠物，养在 Windows 屏幕角落</strong></p>
  <p>Cute Windows Desktop Pet for Sedentary Reminders, 3D Seated Exercises, Memos &amp; Custom AI-Cutout Avatars</p>

  <p>
    <a href="https://github.com/zcyyyc/PetClock/releases/tag/v1.4.0">
      <img src="https://img.shields.io/badge/Release-v1.4.0-FF8A65?style=flat-square&logo=github" alt="Release v1.4.0" />
    </a>
    <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D4?style=flat-square&logo=windows" alt="Windows 10/11" />
    <img src="https://img.shields.io/badge/Built%20with-PyQt6%20%2B%20ModernGL-41CD52?style=flat-square" alt="PyQt6 + ModernGL" />
    <img src="https://img.shields.io/badge/UI-Minimalist%20Luxury%20%C2%B7%2018%20Clay%20Cards-F48FB1?style=flat-square" alt="Minimalist Luxury UI · 18 Clay Cards" />
    <a href="https://github.com/zcyyyc/PetClock/releases/download/v1.4.0/PetClock_Setup_1.4.0.exe">
      <img src="https://img.shields.io/badge/Installer-Standalone%20(.exe)-6C63FF?style=flat-square" alt="Standalone Installer" />
    </a>
    <a href="LICENSE">
      <img src="https://img.shields.io/badge/License-MIT-F59E0B?style=flat-square" alt="MIT License" />
    </a>
  </p>

  <p>
    <a href="https://github.com/zcyyyc/PetClock/releases/download/v1.4.0/PetClock_Setup_1.4.0.exe">
      <img src="https://img.shields.io/badge/%E2%AC%87%EF%B8%8F_%E7%AB%8B%E5%8D%B3%E4%B8%8B%E8%BD%BD_PetClock_v1.4.0_(Windows_%E5%85%8D_Python)-FF6B6B?style=for-the-badge" alt="Download PetClock v1.4.0" />
    </a>
    &nbsp;
    <a href="https://github.com/zcyyyc/PetClock/releases/latest">
      <img src="https://img.shields.io/badge/%E6%9F%A5%E7%9C%8B%E6%9C%80%E6%96%B0_Release-334155?style=for-the-badge&logo=github" alt="Latest Release" />
    </a>
  </p>

  <p>
    <a href="#highlights">✨ 亮点</a> ·
    <a href="#alert-cards">🔔 提醒卡片</a> ·
    <a href="#bespoke-docks">🎨 专属导航栏</a> ·
    <a href="#pet-catalog">🐾 宠物图鉴</a> ·
    <a href="#previews">🖥️ 界面预览</a> ·
    <a href="#download">⬇️ 下载安装</a> ·
    <a href="#development">🛠️ 源码运行</a>
  </p>

  <img src="docs/images/hero_banner.png" alt="PetClock Hero Banner — 7 built-in pets perched above their bespoke docks" width="100%" />
</div>

<br />

<a id="highlights"></a>

## ✨ 核心亮点 / Highlights

- **极简高级感全面改版（`v1.4.0` 新增）**：温润奶白 `#F5F5F3` / 深邃黑曜石 `#0F1116` 克制色板，清除冗长小字说明与套娃线框，采用图标优先控件、极细单色滑块与锐利 **`Segoe UI`** 排版；`工位活力` 页面全部换装 **18 张 3D 软萌黏土盲盒卡片**，告别灰色假人缩略图。
- **一眼看懂的 3D 黏土盲盒提醒卡片（`v1.3.0`）**：为全部 **18 项工位微运动**配备棚拍级 **3D 软萌黏土盲盒插画**（`assets/alert_cards/`），搭配**无边框满幅毛玻璃卡片**、呼吸微光动效与深色夜览柔光遮罩。
- **告别千篇一律（`v1.1.0`）**：为 **8 种桌宠**各自设计了独立手绘矢量悬浮导航栏，支持浅色 / 深色主题、悬停光晕与倒计时模式。
- **开箱即用，纯离线运行**：Windows 安装包自带运行时、46 条中文引导语音、3D 动作模型、18 张高清 3D 黏土插画与 `silueta.onnx` 本地抠图模型，无需安装 Python。

---

<a id="alert-cards"></a>

## 🔔 18 套 3D 黏土盲盒无边框提醒卡片（v1.3.0） / 3D Clay Alert Cards

告别长达 9 行的文字说明和生硬的线条框：`v1.3.0` 将 `SpeechBubbleWidget` 升级为 **248px 宽的无边框满幅画册级卡片**——顶部 `assets/alert_cards/` 的 **3D 软萌黏土盲盒插画**（`744×462` 3× 高清）自然渐融进温润奶白 / 深邃黑曜石底色，辅以轻盈**呼吸微光动效**、毛玻璃浮层角标（`● 30m` · 隐蔽眼标 · `↻` · `×`）与克制的炭灰主按钮「跟练」+ 无框幽灵快捷操作：

<p align="center">
  <img src="docs/images/alert_cards_before_after.png" alt="Evolution showcase: old 9-line wordy chin_tuck card to v1.3.0 3D matte clay Light chin_tuck, Dark hover eye_track, and calm memo/casual/no-rec modes" width="100%" />
</p>

<details open>
  <summary><b>✨ 全部 18 套 3D 黏土提醒卡片总览（浅色 6×3 全集 + 深色夜览精选）</b></summary>
  <br />
  <p align="center">
    <img src="docs/images/alert_cards_all18.png" alt="All 18 studio-lit 3D matte clay alert cards in Light Mode plus 6 Dark Mode highlights" width="100%" />
  </p>
</details>

---

<a id="bespoke-docks"></a>

## 🎨 从单一胶囊到 8 套专属导航栏 / Before &amp; After

此前所有宠物共用同一条冷薄荷色 `132×26` 胶囊栏，放在暖色秋日小熊猫等角色脚下显得格格不入。现在每只宠物都有量身打造的材质、轮廓、配色与小道具：

<p align="center">
  <img src="docs/images/red_panda_before_after.png" alt="Before and after comparison: generic mint pill replaced by warm bamboo-maple dock for Red Panda, plus sibling contrast pairs" width="100%" />
</p>

### 8 套专属宠物导航栏全览（浅色 + 深色模式）

> 图中「自定义星猫」为仓库内置的公开演示合成头像（不包含任何个人写真或数据）。

<p align="center">
  <img src="docs/images/docks_all8_showcase.png" alt="All 8 pets paired above their bespoke docks in Light Mode and Dark Mode" width="100%" />
</p>

<details>
  <summary><b>🔍 点击展开：2× 高清放大细节图（矢量描边、材质纹理、色板与画布尺寸）</b></summary>
  <br />
  <p align="center">
    <img src="docs/images/docks_closeup_2x.png" alt="2x enlarged close-up of all 8 bespoke docks showing hover glow, swatches, and dimensions" width="100%" />
  </p>
</details>

---

<a id="pet-catalog"></a>

## 🐾 8 款宠物与专属互动图鉴 / Pet Catalog

每条导航栏统一提供 5 个快捷入口：**暂停/继续 · 工位微运动 · 重置计时 · 备忘录 · 控制中心**。

| `pet_style` | 宠物名称 | 导航栏设计主题 | 画布尺寸 | 专属彩蛋动作 |
| --- | --- | --- | :---: | --- |
| `juhuali_yise` | **异色菊花梨** · *Hetero Juhuali* | 冰青×青梨双色瓷盘花瓣托盘，配金蕊与小黄蜂彩蛋 | `224×74` | 小黄蜂来授粉 · 抖花冠散花粉 · 藏进泥巴探头 |
| `juhuali_normal` | **原色菊花梨** · *Classic Juhuali* | 陶土花盆台沿配苔藓泥土底边、嫩芽露珠与金橙菊徽章 | `224×76` | 小黄蜂来授粉 · 抖花冠散花粉 · 藏进泥巴探头 |
| `shiba` | **奶黄柴犬** · *Cream Shiba* | 狗骨饼干铭牌配赤陶针织领巾、肉球压印与黄铜铃铛 | `228×76` | 转圈追尾巴 · 刨土挖骨头 · 飞机耳贴贴 · 大饼脸揉揉 |
| `capybara` | **佛系卡皮巴拉** · *Zen Capybara* | 日式桧木温泉木桶托盘，配碧玉涟漪、柚子与袅袅热气 | `224×78` | 温泉泡汤顶橘 · 稳稳叠橘子塔 · 淡定嚼青菜 · 小黄鸟来歇脚 |
| `mink` | **奶油小水貂** · *Cream Mink* | 奶油丝绒拱垫配鼠尾草针织围巾套边、珍珠垂边与水晶星 | `226×72` | 长条拉面伸展 · 雪貂快乐战舞 · 钻进围巾探头 · 藏起闪亮宝贝 |
| `red_panda` | **软萌小熊猫** · *Plush Red Panda* | 蜜色竹木牌配麻绳绑扎、条纹大尾巴与飘摇红橙枫叶 | `228×74` | 经典举手威吓 · 抱住蓬松大尾巴 · 啃脆甜红苹果 · 枫叶打滚撒欢 |
| `lop_bunny` | **糯米垂耳兔** · *Mochi Lop Bunny* | 奶油樱粉蕾丝云朵梳妆盘，配垂耳、丝绒蝴蝶结与珍珠点 | `232×76` | 抱胡萝卜咔嚓啃 · 开心螺旋兔跳 · 洗脸理长耳朵 · 融化成兔兔麻薯 |
| `custom` | **自定义宠物** · *Custom Studio* | 切角拍立得取景框，自动提取头像主色调动态配色 | `224×72` | 2.5D 倾角果冻弹性 + 5 种封装（贴纸/亚克力/抠图/水晶球/拍立得） |

---

<a id="previews"></a>

## 🖥️ 交互状态、控制面板与 3D 跟练预览 / Previews

### 交互状态、时钟模式与气泡提醒卡片

支持 Idle / Hover / Press / Paused / Countdown Clock 完整状态切换，并与深浅色气泡提醒卡片自然衔接：

<p align="center">
  <img src="docs/images/docks_states_and_clock.png" alt="Dock interaction state matrix and real rendered SpeechBubbleWidget reminder cards" width="100%" />
</p>

### 控制中心（v1.4.0 极简高级感全面改版）

采用温润奶白 `#F5F5F3` / 深邃黑曜石 `#0F1116` 双主题设计，去除了多余小字说明（全部收进悬停提示），配以极细发丝分割线、图标优先控制栏、无框计时/设置行与利落的 `Segoe UI` 数字排版（以下为演示数据渲染图）：

<p align="center">
  <img src="docs/images/control_panel_preview.png" alt="PetClock v1.4.0 minimalist luxury ControlPanelWindow showing Light dashboard, Dark timer, and Light settings" width="100%" />
</p>

### 工位活力页（v1.4.0 换装 18 张 3D 黏土盲盒卡片）

彻底替换原有灰色人偶缩略图，顶部巨幅 3D 黏土卡片搭配实时招手伴练宠与 6 套组合套餐，下方 18 项动作以柔和浅色 / 深色双主题黏土画册呈现：

<p align="center">
  <img src="docs/images/studio_clay_grid.png" alt="PetClock v1.4.0 Exercise Studio featuring 3D clay hero card, live companion, combos, 18-card clay grid, and Dark Mode strip" width="100%" />
</p>

### 18 项工位微运动 · 3D PBR 跟练 + Q版伴练

覆盖**下肢循环、肩颈放松、腰背舒展、手腕上肢、呼吸护眼** 5 大类，支持慢速/标准节奏切换、节拍音效与 46 条离线中文引导语音：

<p align="center">
  <img src="docs/images/exercise_preview.png" alt="3D PBR ModernGL exercise coach demonstrations paired with 2D chibi companions" width="100%" />
</p>

### 更多贴心功能

- **智能久坐提醒 & 离席检测**：支持自定义久坐间隔、休息时长、稍后提醒（Snooze）；通过 Windows 键鼠空闲与锁屏检测自动进入离席休息。
- **自定义宠物工坊**：导入本地照片即可使用离线 `silueta.onnx` / `u2netp.onnx` / OpenCV `GrabCut` 智能抠图并生成 2.5D 弹性桌宠。
- **备忘与多模式定时提醒**：支持定点（`once`）、每日/仅工作日（`daily`）、循环间隔（`interval`）、倒计时（`countdown`）及普通备忘（`note`）。
- **音效、托盘与外观**：内置 3 种本地合成提醒音效（软萌泡泡 / 八音盒 / 糖果木琴），系统托盘常驻，支持开机自启动、浅色 / 深色主题与单实例唤醒。

---

<a id="download"></a>

## ⬇️ 普通用户一键安装（免 Python）

1. 前往 [**PetClock v1.4.0 Release**](https://github.com/zcyyyc/PetClock/releases/tag/v1.4.0) 或直接点击下方下载：
   - **安装包**：[`PetClock_Setup_1.4.0.exe`](https://github.com/zcyyyc/PetClock/releases/download/v1.4.0/PetClock_Setup_1.4.0.exe)（Windows x64，约 **158.20 MB** / `165,882,746` 字节）
   - **已内置离线资源**：46 条中文语音、`athlete.glb` 3D 模型、18 张 3D 黏土盲盒插画、全部宠物素材与 **`silueta.onnx` 离线抠图模型**
2. 双击安装即可使用（默认无需管理员权限，可选桌面快捷方式与开机自启动）。
3. **升级提示**：已安装 `v1.0.0` – `v1.3.0` 的用户可直接运行 `v1.4.0` 安装包无缝覆盖升级（`AppId` 保持一致）。

> **Windows SmartScreen 提示**：由于本程序为个人开源项目、安装包未购买商业代码签名证书，首次运行时 Windows Defender SmartScreen 可能会弹出蓝色提示框。确认文件来源为本仓库 Releases 并核对下方 SHA-256 无误后，点击 **「更多信息」→「仍要运行」** 即可。

```text
SHA-256 (PetClock_Setup_1.4.0.exe):
4D4BD17D1906D7F9C46E1F18EAD7C3EB958C7C2AD18078546B41E02C01F88CC6
```

可在 PowerShell 中核对哈希：

```powershell
Get-FileHash .\PetClock_Setup_1.4.0.exe -Algorithm SHA256
```

---

<a id="development"></a>

<details>
  <summary><b>🛠️ 开发者源码运行、目录结构与打包指南（点击展开）</b></summary>

### 本地源码运行

环境要求：**Windows**，**Python 3.10+**（当前开发/打包环境为 Python 3.14.7）。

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

### 关于 `silueta.onnx`（未纳入 Git，安装包已内置）

- `data/models/silueta.onnx`（约 42 MB）因体积较大已被 `.gitignore` 忽略，**未提交到 Git 仓库**。
- 源码运行自定义宠物工坊时，`app/avatar_matting.py` 会在首次使用神经网络抠图时自动从内置多镜像地址下载 `silueta.onnx`（43 MB）或轻量版 `u2netp.onnx`（4.7 MB）至 `data/models/`；也可选择免模型的 OpenCV `GrabCut` 或 `none`。
- 若需运行 `python main.py --self-test report.json` 或执行 PyInstaller 打包，请先确保 `data/models/silueta.onnx` 已就绪。

### 启动自检 / Self-Test

```powershell
python main.py --self-test report.json
```

自检依次验证资源文件、全部内置宠物的图层/精灵、`athlete.glb` 3D 渲染、离线语音、本地 `silueta.onnx` 推理、WAV 音效合成及状态文件读写。

### 自行打包 Windows 安装包

```powershell
# 1. 使用 PyInstaller 生成 onedir 目录（dist/PetClock/）
python -m PyInstaller --noconfirm --clean packaging/PetClock.spec

# 2. 使用 Inno Setup 6 编译安装程序（release/PetClock_Setup_1.4.0.exe）
iscc packaging\PetClock.iss
```

### 目录结构 / Project Structure

```text
PetClock/
├── main.py                      # 应用入口、单实例 IPC 与 --self-test 自检
├── requirements.txt             # Python 依赖
├── docs/images/                 # README 展示图与应用图标（公开安全演示图）
├── app/
│   ├── models.py                # 状态/配置/备忘数据模型与 JSON 持久化
│   ├── scheduler.py             # 久坐与备忘调度器
│   ├── activity_monitor.py      # Windows 空闲与锁屏检测
│   ├── pet_widget.py            # 桌宠主窗口、无边框满幅提醒卡片与悬浮导航栏接线
│   ├── alert_cards/             # 18 套 3D 黏土提醒卡片渲染器与呼吸微光动效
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
│   ├── alert_cards/             # 18 张 3D 软萌黏土盲盒微运动插画（744×462）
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

</details>

---

## 开源协议 / License

- **源代码**：本项目源代码基于 [**MIT License**](LICENSE) 开源（Copyright © 2026 zcyyyc）。
- **3D 模型资产**：`assets/models/athlete.glb` 来自 [Ilyomix/lift](https://github.com/Ilyomix/lift)（基于 MakeHuman 绑定人体模型），遵循 **CC0 1.0 Universal** 公共领域协议（详见 [`assets/models/LICENSE.txt`](assets/models/LICENSE.txt)）。
- **内置美术与语音资产**：`assets/pets/`、`assets/juhuali/`、`assets/alert_cards/` 与 `assets/voice/` 独立于 MIT 源代码授权，仅限个人与非商业演示用途（除非另行获得授权）；开发者或二次分发者可随时替换为自有素材。
