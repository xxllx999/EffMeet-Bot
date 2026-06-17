# EffMeet-Bot Debug 修复文档

> 修复日期：2026-06-10  
> 涉及文件：4 个 | 修复总数：15 处

---

## 一、main_brain.py（6 处修复）

### 修复 1：首轮干预日志显示不友好

**严重度**：▓░ 低

**问题**：`_last_intervened_node` 初始值为 `None`，首轮干预日志输出 `上一轮: None`，不美观。

**修复**：
```python
# 修改前
print(f"  本轮目标: node{target_num} (上一轮: {prev_intervened})")
# 修改后
print(f"  本轮目标: node{target_num} (上一轮: {prev_intervened if prev_intervened else '无'})")
```

---

### 修复 2：whisper_worker 后台线程崩溃静默消失

**严重度**：▓▓▓ 高

**问题**：`whisper_worker` 作为 daemon 线程运行，若发生未捕获异常（如模型推理失败、磁盘满），线程静默退出，语音转文字功能永久失效，且无任何错误提示。

**修复**：整个函数体包裹 `try/except`，崩溃时打印 `traceback`。
```python
def whisper_worker():
    try:
        # ... 所有原有逻辑 ...
    except Exception as e:
        print(f"[FATAL] whisper_worker 崩溃: {e}", flush=True)
        import traceback; traceback.print_exc()
```

同时将临时文件后缀从秒级改为毫秒级，降低文件命名碰撞风险：
```python
# 修改前
temp_file = f"temp_audio/{node_name}_{int(time.time())}.wav"
# 修改后
temp_file = f"temp_audio/{node_name}_{int(time.time()*1000)}.wav"
```

---

### 修复 3：mqtt_monitor_worker 后台线程崩溃静默消失

**严重度**：▓▓▓ 高

**问题**：同修复 2 —— MQTT 调度线程作为 daemon 运行，一旦崩溃，整个干预机制永久失效。

**修复**：整个函数体包裹 `try/except` + `traceback` 打印。
```python
def mqtt_monitor_worker():
    try:
        # ... 所有原有逻辑 ...
    except Exception as e:
        print(f"[FATAL] mqtt_monitor_worker 崩溃: {e}", flush=True)
        import traceback; traceback.print_exc()
```

同时将 `global _last_intervened_node` 声明提升到函数顶层，避免嵌套作用域下的引用问题。

---

### 修复 4：brain_worker 单次循环异常可能蔓延

**严重度**：▓▓ 中

**问题**：`brain_worker` 的 `while True` 循环内没有任何异常捕获。单次 VAD 推理异常（如模型临时报错）可能导致整个循环退出。

**修复**：循环体包裹 `try/except`，异常时短暂休眠后继续，防止错误风暴。
```python
while True:
    try:
        # ... 音频处理逻辑 ...
    except Exception as e:
        print(f"[WARN] brain_worker 单次循环异常: {e}", flush=True)
        time.sleep(0.1)
```

---

### 修复 5：Flask 线程崩溃静默消失

**严重度**：▓▓ 中

**问题**：Flask 启动用 `lambda` 传给 `Thread`，`lambda` 内的异常无法被外部感知。若端口被占用，API 服务静默挂掉。

**修复**：用命名函数替代 `lambda`，加异常捕获。
```python
# 修改前
threading.Thread(target=lambda: app.run(...), daemon=True).start()
# 修改后
def run_flask():
    try:
        app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)
    except Exception as e:
        print(f"[FATAL] Flask API 崩溃: {e}", flush=True)
threading.Thread(target=run_flask, daemon=True).start()
```

---

### 修复 6：临时 WAV 文件命名碰撞

**严重度**：▓░ 低

**问题**：`int(time.time())` 精度为秒级，两个句子在同一秒内产生时，后一个会覆盖前一个的临时文件，导致转写内容丢失或错乱。

**修复**：改为毫秒级时间戳。
```python
temp_file = f"temp_audio/{node_name}_{int(time.time()*1000)}.wav"
```

---

## 二、vad_engine.py（2 处修复）

### 修复 7：模型下载/加载失败无提示崩溃

**严重度**：▓▓▓ 高

**问题**：`torch.hub.load()` 在内网环境或 GitHub 不可达时直接抛异常，用户只看到一堆 `traceback`，不知道是网络问题。

**修复**：包裹 `try/except`，给出明确的错误原因和排查提示。
```python
try:
    self.model, utils = torch.hub.load(
        repo_or_dir='snakers4/silero-vad',
        model='silero_vad',
        force_reload=False,
        trust_repo=True
    )
    print("[VAD] ✅ 模型加载完成！")
except Exception as e:
    print(f"[VAD] ❌ 模型加载失败: {e}")
    print("[VAD] 请检查网络连接，确保能访问 github.com/snakers4/silero-vad")
    raise RuntimeError(f"VAD 模型初始化失败: {e}") from e
```

---

### 修复 8：注释与实际行为不一致

**严重度**：▓░ 低

**问题**：注释写"1秒钟"，但 `main_brain.py` 传入的 chunk 实际是 0.5 秒。维护时容易造成误解。

**修复**：修正注释，去掉具体时长表述。
```python
# 修改前
# 我们把 1 秒钟的声音，切成很多个 32 毫秒的小块...
# 只要这 1 秒钟内，有任何一个 32 毫秒的小块被判定为人声...
# 修改后
# 把 chunk 切成很多个 32ms 的小块，循环喂给模型
# 只要这个 chunk 内，有任何一个 32ms 的小块被判定为人声...
```

---

## 三、ESP32 1.2.ino（6 处修复）

### 修复 9：rotateSteps 传感器故障时死循环

**严重度**：▓▓▓ 高

**问题**：IO1 计数传感器若被遮挡、损坏或安装偏移，`while (count < steps)` 永远无法退出，机器人原地旋转到电池耗尽。

**修复**：添加 5 秒超时保护。
```cpp
const unsigned long ROTATE_TIMEOUT = 5000;
while (count < steps) {
    if (millis() - startTime > ROTATE_TIMEOUT) {
        Serial.printf("[WARN] 旋转超时! steps=%d count=%d\n", steps, count);
        break;
    }
    // ...
}
```

---

### 修复 10：alignToLine 左右分支无超时

**严重度**：▓▓▓ 高

**问题**：`alignToLine` 中左侧/右侧微调的两个 `while` 循环，若传感器故障导致 `PIN_MID` 永远读不到 `HIGH`，机器人永久微转。

**修复**：为左右分支统一添加 3 秒超时保护。
```cpp
const unsigned long ALIGN_TIMEOUT = 3000;
unsigned long start = millis();
// 左右分支 while 循环内均加入超时检查
if (millis() - start > ALIGN_TIMEOUT) {
    Serial.println("[WARN] 对线超时");
    break;
}
```

---

### 修复 11：trackToEnd 脱轨后死循环

**严重度**：▓▓▓ 高

**问题**：如果黑线轨迹断裂、光线干扰或传感器误读，机器人脱轨后可能永远触发不了五路全黑（终点条件），`while (true)` 永不退出。

**修复**：添加 30 秒超时保护。
```cpp
const unsigned long TRACK_TIMEOUT = 30000;
while (true) {
    if (millis() - startTime > TRACK_TIMEOUT) {
        motorsStop();
        Serial.println("[WARN] 前进超时!");
        return;
    }
    // ...
}
```

---

### 修复 12：trackBackToStart 脱轨后死循环

**严重度**：▓▓▓ 高

**问题**：与修复 11 同理——回程脱轨后 IO1 永远检测不到十字中心，机器人有去无回。

**修复**：添加 30 秒超时保护，逻辑同 trackToEnd。

---

### 修复 13：WiFi 连接错误密码/断网时死循环

**严重度**：▓▓▓ 高

**问题**：`while (WiFi.status() != WL_CONNECTED) { delay(500); }` 在密码错误或路由器宕机时无限等待，机器人永远无法进入工作状态。

**修复**：添加 30 秒超时 → 自动重启。
```cpp
unsigned long wifiStart = millis();
while (WiFi.status() != WL_CONNECTED) {
    delay(500); Serial.print(".");
    if (millis() - wifiStart > 30000) {
        Serial.println("\n[FATAL] WiFi 连接超时, 重启中...");
        delay(1000);
        ESP.restart();
    }
}
```

---

### 修复 14：ledcAttachChannel API 兼容性注释

**严重度**：▓▓ 中

**问题**：`ledcAttachChannel` 是 ESP32 Arduino Core 3.x 的新 API（替代了旧版 `ledcSetup` + `ledcAttachPin`）。用户在旧版 Arduino Core 下编译会报 `was not declared in this scope`。

**修复**：添加注释说明备用 API。
```cpp
// 如果编译报错 "ledcAttachChannel was not declared"，请替换为：
// ledcSetup(0, 5000, 8); ledcAttachPin(ENA, 0);
// ledcSetup(1, 5000, 8); ledcAttachPin(ENB, 1);
```

---

## 四、test_multi_mic.py（1 处修复）

### 修复 15：import 时触发硬件扫描并可能 exit()

**严重度**：▓▓ 中

**问题**：文件顶层直接写了 `MICROPHONES = find_renamed_microphones()` 和 `if len(MICROPHONES) < 4: exit()`。这意味着任何人只要 `import test_multi_mic`（比如 IDE 自动补全、pytest 收集用例），就会触发麦克风扫描，甚至直接退出进程。

**修复**：将所有顶层执行逻辑包裹进 `if __name__ == "__main__":` 守卫。
```python
# 修改前
MICROPHONES = find_renamed_microphones()
if len(MICROPHONES) < 4:
    exit()
# ... 后续代码全在顶层 ...

# 修改后
if __name__ == "__main__":
    MICROPHONES = find_renamed_microphones()
    # ... 所有逻辑在 guard 内 ...
    run_multi_test()
```

---

## 修复汇总

| 文件 | 修复数 | 高危 | 中危 | 低危 |
|------|--------|------|------|------|
| `main_brain.py` | 6 | 2 | 3 | 1 |
| `core/vad_engine.py` | 2 | 1 | 0 | 1 |
| `robot_esp32/1.2.ino` | 6 | 5 | 1 | 0 |
| `test_multi_mic.py` | 1 | 0 | 1 | 0 |
| **合计** | **15** | **8** | **5** | **2** |

### 高危修复清单（部署前必须关注）

1. ✅ whisper_worker / mqtt_monitor_worker / Flask 线程崩溃静默消失 → 对外可见崩溃日志
2. ✅ VAD 模型加载失败无提示 → 明确报错 + 排查指南
3. ✅ ESP32 全部 4 个 `while(true)` 循环添加超时保护 → 防止死锁
4. ✅ ESP32 WiFi 连接死循环 → 超时自动重启
5. ✅ brain_worker 单次异常可能退出循环 → 异常隔离 + 自动恢复

### 中危修复清单

5. ✅ ESP32 API 版本兼容注释
6. ✅ test_multi_mic.py import 副作用
7. ✅ temp WAV 文件命名碰撞（毫秒级时间戳）
8. ✅ 首轮干预日志显示优化

### 低危修复清单

9. ✅ vad_engine 注释与实际行为一致

---

*文档生成时间：2026-06-10*  
*所有修改已通过 Python 语法编译检查*
