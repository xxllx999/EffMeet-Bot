# VINCI 2026 投稿策略与包装指南：EffMeet-Bot

本指南旨在帮助您优化 **EffMeet-Bot** 项目的学术与艺术表达，以便顺利投递 **VINCI 2026 (国际视觉信息传播与交互研讨会)**。

根据会议的官方征稿要求，您的项目非常适合投递至 **Art Gallery Track (艺术画廊通道)** 或 **Media Gallery Track (媒体画廊通道)**。以下是为您量身定制的定位、命名、摘要草稿和学术包装策略。

---

## 1. 通道选择与定位

根据您希望强调的是**“艺术批判”**还是**“技术原型”**，可以将项目投递至不同的通道：

### 选项 A：Art Gallery Track (艺术画廊通道 - AI 共生艺术)
* **主题契合度**：人机共生（AI Symbiosis）、XR/物理反叙事（XR/physical counter-narratives）以及对信息传播的批判性参与。
* **艺术概念包装**：将机器人定义为一个**“批判性设计装置”（Critical Design Installation）**。它旨在批判现代企业官僚主义、会议中的发言霸权（Conversational Hegemony）以及“高效会议”背后的虚无感。机器人作为一种代表会议“良知”或“对话治理”的外部物理媒介，通过物理空间移动来打破人际权力结构。
* **侧重点**：人类对话、发言强势与 AI 物理代理（Agency）之间的张力。

### 选项 B：Media Gallery Track (媒体画廊通道 - AI 协同设计工具)
* **主题契合度**：连接艺术、技术和可用性的实用型、实验性工具，旨在促进更具包容性、合乎伦理的信息共享。
* **技术概念包装**：将项目定义为一个**“有形用户界面”（TUI, Tangible User Interface）**和物理信息协同工具。它将实时的声学数据（发言时间方差、VAD 检测）转化为物理空间运动（机器人路径规划），以此解决团队协作中“被边缘化的沉默”这一伦理与可用性问题。
* **侧重点**：交互设计、系统集成（ESP32-S3 + VAD + Whisper + MQTT）以及对话公平性。

> [!TIP]
> **推荐建议**：如果您的项目外观设计精美、拥有高质量的视频记录，且您想探讨“终结冗余会议”这一哲学与社会学概念，请选择 **Art Gallery Track**；如果您想重点展示技术实现、边缘计算、多麦克风阵列 VAD/Whisper 转写以及有形交互的可用性，请选择 **Media Gallery Track**。

---

## 2. 学术化与艺术化重命名建议

项目目前的名称 `EffMeet-Bot` 适合作为代码仓库名，但对于学术会议投递，建议使用更符合学术或艺术调性的名称：

### 艺术画廊通道 (Art Gallery) 命名建议：
* **命名 1**：*The Whispering Sentinel: A Spatial Critique of Conversational Hegemony in Collaborative Environments*  
  （耳语哨兵：协同环境中发言霸权的空间批判）
* **命名 2**：*Echo-Chamber Disruptor: AI-Mediated Physical Intervention in Human Dialogue*  
  （回音室打断者：AI 介导的人类对话物理干预）
* **命名 3**：*Quietism & Kinematics: Shifting Spatial Power Dynamics in Group Meetings*  
  （静默与运动：群体会议中空间话语权动态的转换）

### 媒体画廊通道 (Media Gallery) 命名建议：
* **命名 1**：*EffMeet: A Tangible Robotic Interface for Facilitating Conversational Equity in Group Collaborations*  
  （EffMeet：一种促进小组协作中发言公平的有形机器人界面）
* **命名 2**：*A Multi-Channel Voiceprint-Driven Robotic System for Real-time Dialogue Balance and Transcription*  
  （基于多通道声纹驱动的实时对话平衡与转写机器人系统）
* **命名 3**：*Balancing Voices: Real-time Conversational Variance Mapping via Tangible Robotic Agents*  
  （声音的平衡：通过有形机器人代理进行实时对话偏差映射）

---

## 3. 核心概念包装（如何撰写项目描述）

在论文中，您需要将具体的工程开发用词，翻译成学术界和艺术界更偏好的“行话”（Academic Vocabulary）：

```mermaid
graph TD
    A[声学数据: 语音与沉默] -->|VAD 与 Whisper 实时分析| B[计算状态: 发言时间偏差值]
    B -->|MQTT 映射与调度| C[空间行为: 机器人的物理移动]
    C -->|物理实体干预| D[人类社交状态: 促进发言公平性]
    D -->|新一轮语音输入| A
```

### 学术化用词对照表：
| 现有工程用语 | 学术/艺术化包装用语 |
| :--- | :--- |
| **4路麦克风与分贝PK** | 空间声学分区（Acoustic Spatial Partitioning） / 实时对话能量拓扑映射（Real-time Conversational Mapping） |
| **Silero VAD & Whisper 转写** | 对话状态跟踪（Dialogic State Tracking） / 语义流提取（Semantic Stream Extraction） |
| **MQTT 通信** | 分布式信息物理同步（Distributed Cyber-Physical Sync） / 实时物联网协同（IoT Coordination） |
| **ESP32 循迹与舵机摆动** | 有形反馈环路（Tangible Feedback Loop） / 运动空间干预（Kinematic Spatial Intervention） / 非侵入式身体微干预（Non-intrusive Nudging） |
| **开会时小车开向最安静的人** | 缓解对话霸权（Mitigating Dialogue Hegemony） / 促进发言公平性（Enhancing Conversational Equity） / 伦理信息共建（Ethical Information Co-design） |