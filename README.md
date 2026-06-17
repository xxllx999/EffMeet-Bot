# 🤖 EffMeet-Bot — AI 会议干预机器人

> **让沉默者发声，让会议更公平。**  
> 一个基于多路麦克风阵列、Whisper 语音识别、VAD 人声检测和 ESP32 实体机器人的智能会议干预系统。

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![ESP32](https://img.shields.io/badge/ESP32--S3-Arduino-green.svg)](https://www.espressif.com/)
[![MQTT](https://img.shields.io/badge/MQTT-broker.emqx.io-orange.svg)](https://www.emqx.io/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📖 目录

- [项目简介](#项目简介)
- [系统架构](#系统架构)
- [硬件需求](#硬件需求)
- [软件依赖](#软件依赖)
- [快速开始](#快速开始)
- [项目结构](#项目结构)
- [工作原理](#工作原理)
- [API 接口](#api-接口)
- [配置参数](#配置参数)
- [常见问题](#常见问题)
- [学术投稿](#学术投稿)
- [许可证](#许可证)

---

## 项目简介

在多人会议中，总有一些人滔滔不绝，而另一些人因性格内向或缺乏机会难以发言。**EffMeet-Bot** 通过 AI 分析会议发言数据，驱动一辆智能循迹小车物理移动到发言最少的人面前，以非侵入式的舵机摆动提醒 TA 参与讨论——用**空间干预**打破对话霸权。

### 核心特性

- 🎤 **4 路麦克风并发采集** — 每路 16kHz/16bit，实时音频流处理
- 🧠 **Silero VAD 人声检测** — 基于深度学习的语音活动检测，精确过滤环境噪音
- 📝 **Faster-Whisper 语音转文字** — 实时会议记录，tiny 模型 CPU 友好
- 📊 **发言时长追踪** — 分贝 PK + 人声判定，精确到 0.5s 粒度
- 🚗 **物理机器人干预** — ESP32 循迹小车，自动导航 + 舵机提醒
- 🌐 **MQTT 物联网通信** — 云端中枢与机器人之间实时指令同步
- 🔌 **Flask REST API** — 对外开放会议数据查询接口

---

## 系统架构

```
┌──────────────────────────────────┐          MQTT           ┌──────────────────────┐
│         PC 云端中枢               │  ◄──────────────────►  │   ESP32 干预机器人    │
│      (main_brain.py)             │   broker.emqx.io:1883   │    (1.2.ino)         │
│                                  │                        │                      │
│  ┌─ 4路麦克风流 ──┐              │  esp32s3/control (Pub)  │  循迹小车 + 舵机     │
│  │ node1~node4    │              │  esp32s3/status  (Sub)  │  逆时针4方向布局     │
│  └────────────────┘              │  effmeet/cycle/done     │                      │
│  ┌─ brain_worker ──┐             │                        │                      │
│  │ 分贝PK + VAD    │             │                        │                      │
│  └────────────────┘              │                        │                      │
│  ┌─ whisper_worker ─┐            │                        │                      │
│  │ 语音→文字        │            │                        │                      │
│  └────────────────┘              │                        │                      │
│  ┌─ mqtt_monitor_worker ─┐       │                        │                      │
│  │ 每120s选目标派车   │           │                        │                      │
│  └──────────────────────┘        │                        │                      │
│  ┌─ Flask API :5000 ──┐          │                        │                      │
│  │ 对外提供会议数据    │          │                        │                      │
│  └────────────────────┘          │                        │                      │
└──────────────────────────────────┘                        └──────────────────────┘
```

### 数据流

```
NODE1~4_MIC → audio_queues → brain_worker (VAD + 分贝PK)
                                   │
                    ┌──────────────┴──────────────┐
                    ↓                              ↓
            speaking_times                  transcribe_queue
           (发言时长统计)                          │
                    │                     whisper_worker
                    │                       (语音→文字)
                    │                              │
                    │                     meeting_records
                    │
          mqtt_monitor_worker (每120s)
                    │
                    ↓
           esp32s3/control → 小车寻迹 → 舵机提醒 → 返回 → done
```

---

## 硬件需求

### PC 端
| 组件 | 要求 |
|------|------|
| 操作系统 | Windows 10/11（MME/DirectSound 音频驱动） |
| CPU | x86_64，支持 AVX 指令集 |
| 内存 | ≥ 4GB RAM |
| 麦克风 | 4 个 USB 麦克风（需在 Windows 声音设置中重命名） |

### 机器人端
| 组件 | 型号/规格 |
|------|-----------|
| 主控 | ESP32-S3 开发板 |
| 电机驱动 | L298N 双路 H 桥 |
| 电机 | 直流减速电机 × 2 |
| 舵机 | SG90 / MG90S |
| 循迹传感器 | 5 路红外循迹模块 |
| 计数传感器 | 红外对射 / 霍尔传感器 |
| 电源 | 7.4V / 12V 锂电池组 |
| 底盘 | 两轮差速小车底盘 |

> ⚠️ **麦克风重命名**：在 Windows「声音设置 → 录制 → 属性」中将 4 个麦克风分别重命名为 `NODE1_MIC`、`NODE2_MIC`、`NODE3_MIC`、`NODE4_MIC`。

---

## 软件依赖

### Python 环境

```bash
pip install -r cloud_brain/requirements.txt
```

| 包名 | 版本 | 用途 |
|------|------|------|
| `sounddevice` | latest | 多路麦克风并发采集 |
| `numpy` | ≥1.21.0 | 音频数据处理 |
| `faster-whisper` | latest | 语音转文字 |
| `paho-mqtt` | 1.6.1 | MQTT 通信 |
| `flask` | latest | REST API 服务 |
| `torch` | latest | VAD 模型推理 |
| `pydub` | 0.25.1 | 音频格式转换 |

### ESP32 环境

- [Arduino IDE](https://www.arduino.cc/) 或 [PlatformIO](https://platformio.org/)
- ESP32 开发板支持包
- 库：`WiFi.h`、`PubSubClient.h`（MQTT）、`ESP32Servo.h`

---

## 快速开始

### 第 1 步：烧录 ESP32 机器人固件

1. 用 Arduino IDE 打开 `robot_esp32/1.2.ino`
2. 修改 WiFi 配置：
   ```cpp
   #define WIFI_SSID     "你的WiFi名"
   #define WIFI_PASSWORD "你的WiFi密码"
   ```
3. 选择开发板 `ESP32-S3 Dev Module`，烧录
4. ESP32 上电 → 自动连 WiFi + MQTT，等待指令

### 第 2 步：配置麦克风

在 Windows「声音设置 → 录制」中，将 4 个 USB 麦克风分别重命名：
- `NODE1_MIC`（座位 1 — 上方）
- `NODE2_MIC`（座位 2 — 右侧）
- `NODE3_MIC`（座位 3 — 下方）
- `NODE4_MIC`（座位 4 — 左侧）

### 第 3 步：启动 PC 云端中枢

```bash
cd cloud_brain
python main_brain.py
```

启动流程：
```
[BOOT] 正在加载 Whisper 模型...
[BOOT] Whisper 模型加载完毕！
[BOOT] 检测到麦克风: ['node1', 'node2', 'node3', 'node4']
[MIC] node1 麦克风启动 (device=1)
[MIC] node2 麦克风启动 (device=2)
[MIC] node3 麦克风启动 (device=3)
[MIC] node4 麦克风启动 (device=4)
[MQTT] 机器人调度系统上线！
[READY] 系统全部就绪！等待发言数据...
```

### 第 4 步：开始会议

系统自动工作：
1. 实时追踪 4 人发言时长
2. Whisper 转写会议内容
3. 每 120 秒选出发言最少的人（跳过上一轮干预过的）
4. 派小车循迹前往 → 舵机摇摆提醒 → 掉头返回

按 `Ctrl+C` 优雅退出。

---

## 项目结构

```
EffMeet-Bot/
├── README.md                          ← 本文件
├── 项目运行逻辑文档.md                  ← 详细技术逻辑文档
├── Debug修复文档.md                    ← 调试记录与修复方案
├── VINCI_2026投稿包装指南_中文版.md     ← 学术投稿包装指南
├── .gitignore
│
├── cloud_brain/                       ← 🧠 云端中枢 (PC端)
│   ├── main_brain.py                  ← 主程序入口 (唯一启动文件)
│   ├── core/
│   │   ├── vad_engine.py              ← Silero VAD 人声检测引擎
│   │   └── speaker_id.py              ← 声纹识别模块 (预留)
│   ├── test_multi_mic.py              ← 4路麦克风并发测试工具
│   ├── list_mics.py                   ← 列出系统所有音频设备
│   ├── check_status.py                ← MQTT 连接状态诊断
│   └── requirements.txt               ← Python 依赖清单
│
└── robot_esp32/                       ← 🤖 干预机器人 (ESP32端)
    ├── 1.2.ino                        ← ESP32 主固件
    └── 会议干预机器人_v1.2_流程文档.md  ← 机器人流程说明
```

---

## 工作原理

### 1. 发言检测（brain_worker）

```
4路麦克风 (0.5s/块) → 分贝计算 → 选出最大声源
                              ↓
                    ┌─ 门控1: > 45dB?
                    │   否 → 丢弃
                    └─ 门控2: VAD 检测人声?
                        否 → 静音计数+1
                        是 → 累加发言时长 → 推入转写队列
```

- **断句规则**：说话人切换 或 连续 2 秒无人声
- **VAD 模型**：Silero VAD，32ms 窗口滑窗检测，任一窗口 >0.5 概率即判定为人声

### 2. 语音转文字（whisper_worker）

```
transcribe_queue → 保存临时 WAV → Faster-Whisper tiny 转写 → 追加到 meeting_records
```

### 3. 干预调度（mqtt_monitor_worker）

```
每 120 秒:
  ├─ 按发言时长从少到多排序 4 人
  ├─ 选发言最少的人（跳过上一轮干预过的）
  ├─ MQTT 发布 esp32s3/control → 目标编号
  └─ 等待机器人完成 → 发布 cycle_done
```

### 4. 机器人执行（ESP32 1.2.ino）

```
收到指令
  ├─ 逆时针旋转对准目标方向
  ├─ 5路红外循迹前进 (分级PID)
  ├─ 舵机摇摆提醒 (~8s)
  ├─ 180° 掉头
  ├─ 循迹返回起点
  └─ MQTT 回复 "done|dir=X"
```

### 5. MQTT 通信协议

| 主题 | 方向 | 载荷示例 | 说明 |
|------|------|----------|------|
| `esp32s3/control` | PC → 机器人 | `"1"` | 目标方向 (1~4) |
| `esp32s3/status` | 机器人 → PC | `"done\|dir=3"` | 完成 + 当前朝向 |
| `effmeet/cycle/done` | PC → 监听者 | `"cycle_done"` | 本轮干预结束 |

---

## API 接口

### 获取会议数据

```
GET http://<PC_IP>:5000/api/get_meeting_data
```

**返回示例：**
```json
{
  "status": "success",
  "current_speaking_times": {
    "node1": 20.0,
    "node2": 12.5,
    "node3": 5.0,
    "node4": 28.0
  },
  "latest_records": [
    {
      "node": "node1",
      "time": "14:30:25",
      "text": "今天的议题是关于产品迭代的讨论",
      "decibel": 67.3
    }
  ]
}
```

---

## 配置参数

### PC 端 (main_brain.py)

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `SAMPLE_RATE` | 16000 | 音频采样率 (Hz) |
| `CHUNK_DURATION` | 0.5 | 每次处理音频块时长 (s) |
| `BASE_DB_FLOOR` | 45.0 | 环境噪音分贝门限 |
| `SILENCE_TIMEOUT` | 120 | 干预检查间隔 (s) |
| `MQTT_BROKER` | broker.emqx.io | MQTT 服务器地址 |
| `MQTT_PORT` | 1883 | MQTT 端口 |
| Whisper 模型 | tiny, cpu, int8 | 语音识别模型配置 |

### ESP32 端 (1.2.ino)

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `TRACK_SPEED` | 230 | 循迹前进 PWM |
| `ROTATE_SPEED` | 150 | 原地旋转 PWM |
| `SERVO_ANGLE` | 90° | 舵机摆动幅度 |
| `SERVO_STEP_MS` | 15ms | 舵机步进延时 |
| `TURN180_TIME` | 900ms | 掉头持续时间 |
| 传感器逻辑 | 黑线=HIGH, 白线=LOW | 循迹判定 |

---

## 常见问题

<details>
<summary><b>Q: 启动时提示麦克风不足 4 个？</b></summary>

- 检查 4 个 USB 麦克风是否全部插入
- 在 Windows「声音设置 → 录制」中确认 4 个设备已重命名为 `NODE1_MIC` ~ `NODE4_MIC`
- 运行 `python list_mics.py` 查看系统识别到的所有音频设备
</details>

<details>
<summary><b>Q: VAD 模型加载失败？</b></summary>

- 确认网络可访问 `github.com/snakers4/silero-vad`
- 模型将缓存至 `C:/torch_cache`（纯英文路径，避免中文编码问题）
- 如遇代理问题，可预先下载模型至本地
</details>

<details>
<summary><b>Q: MQTT 无法连接？</b></summary>

- 确认网络可访问 `broker.emqx.io`（公共免费 MQTT Broker）
- 运行 `python check_status.py` 诊断连接状态
- 公司网络可能封禁 1883 端口，尝试切换网络或自建 MQTT Broker
</details>

<details>
<summary><b>Q: ESP32 小车不走直线？</b></summary>

- 校准 5 路红外传感器的灵敏度电位器
- 调整 `TRACK_SPEED` 和 `ROTATE_SPEED` 参数
- 检查左右电机接线是否正确
</details>

---

## 学术投稿

本项目拟投稿 **VINCI 2026** (国际视觉信息传播与交互研讨会)：

| 通道 | 定位 | 侧重点 |
|------|------|--------|
| **Art Gallery Track** | 批判性设计装置 | 对话霸权批判、人机共生、物理反叙事 |
| **Media Gallery Track** | 有形用户界面 (TUI) | 交互设计、系统集成、对话公平性 |

详细投稿包装策略见 [VINCI_2026投稿包装指南_中文版.md](./VINCI_2026投稿包装指南_中文版.md)。

---

## 许可证

本项目采用 MIT 许可证。详见 [LICENSE](LICENSE) 文件。

---

<p align="center">
  <b>EffMeet-Bot</b> — 让每一份声音都被听见 🎯<br>
  <sub>Built with ❤️ for more equitable meetings</sub>
</p>
