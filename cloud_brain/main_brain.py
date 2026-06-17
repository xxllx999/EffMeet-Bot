# -*- coding: utf-8 -*-
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import sounddevice as sd
import numpy as np
import time
import queue
import threading
import wave
import os
import random
import paho.mqtt.client as mqtt
from flask import Flask, jsonify
from faster_whisper import WhisperModel
from core.vad_engine import VADEngine

# ================= 1. 配置区 =================
SAMPLE_RATE    = 16000
CHUNK_DURATION = 0.5
BASE_DB_FLOOR  = 45.0

# MQTT
MQTT_BROKER           = "broker.emqx.io"
MQTT_PORT             = 1883
MQTT_TOPIC_CONTROL    = "esp32s3/control"      # -> 发给机器人
MQTT_TOPIC_STATUS     = "esp32s3/status"       # <- 机器人完成回复
MQTT_TOPIC_CYCLE_DONE = "effmeet/cycle/done"   # -> 一整圈干预完毕通知
SILENCE_TIMEOUT       = 120  # 每 120 秒检查一次是否需要干预

# 干预顺序：逆时针 1(上)->2(左)->3(下)->4(右)，可改数字但保持逆时针
INTERVENTION_ORDER = [1, 2, 3, 4]

# 物理座位绑定表（必须与声音设置里的名字一致）
NODE_HARDWARE_MAP = ["NODE1_MIC", "NODE2_MIC", "NODE3_MIC", "NODE4_MIC"]
# ==============================================

# ================= 2. 全局状态 =================
app = Flask(__name__)
meeting_records = []
speaking_times  = {f"node{i}": 0.0 for i in range(1, 5)}

# 机器人调度状态
_robot_busy      = False
_cycle_index     = 0
_active_targets  = []          # 本轮需要干预的目标列表（动态生成）
_cycle_lock      = threading.Lock()
_mqtt_client_ref      = None
_last_intervened_node = None   # 记录上一轮干预的对象，避免连续干预同一人

# Whisper 模型加载
print("[BOOT] 正在加载 Whisper 模型，请稍候...")
whisper_model = WhisperModel("tiny", device="cpu", compute_type="int8")
print("[BOOT] Whisper 模型加载完毕！")

audio_queues     = {f"node{i}": queue.Queue() for i in range(1, 5)}
transcribe_queue = queue.Queue()

@app.route('/api/get_meeting_data', methods=['GET'])
def get_meeting_data():
    return jsonify({
        "status": "success",
        "current_speaking_times": speaking_times,
        "latest_records": meeting_records[-10:]
    })
# ==============================================

# ================= 3. 工具函数 =================
def get_decibels(audio_bytes):
    arr = np.frombuffer(audio_bytes, dtype=np.int16)
    rms = np.sqrt(np.mean(arr.astype(np.float32)**2))
    return 20 * np.log10(rms + 1e-6)

def save_to_wav(audio_frames, filename):
    with wave.open(filename, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b''.join(audio_frames))

def find_renamed_microphones():
    target_mics = {}
    for i, dev in enumerate(sd.query_devices()):
        dev_name = dev['name'].upper()
        for expected in NODE_HARDWARE_MAP:
            if expected in dev_name and dev['max_input_channels'] > 0:
                hostapi = sd.query_hostapis(dev['hostapi'])['name']
                if "MME" in hostapi or "DirectSound" in hostapi:
                    node_key = expected.split('_')[0].lower()
                    if node_key not in target_mics:
                        target_mics[node_key] = i
    return target_mics
# ==============================================

# ================= 4. 线程 =================

def whisper_worker():
    """把音频帧转成文字"""
    try:
        if not os.path.exists("temp_audio"):
            os.makedirs("temp_audio")
        while True:
            node_name, frames, max_db = transcribe_queue.get()
            temp_file = f"temp_audio/{node_name}_{int(time.time()*1000)}.wav"
            save_to_wav(frames, temp_file)
            segments, info = whisper_model.transcribe(temp_file, beam_size=5)
            text = "".join([seg.text for seg in segments]).strip()
            if text:
                print(f"[TRANSCRIBE] {node_name}: {text}")
                meeting_records.append({
                    "node": node_name,
                    "time": time.strftime("%H:%M:%S"),
                    "text": text,
                    "decibel": round(max_db, 1)
                })
            try: os.remove(temp_file)
            except: pass
    except Exception as e:
        print(f"[FATAL] whisper_worker 崩溃: {e}", flush=True)
        import traceback; traceback.print_exc()


def _send_next_intervention(client):
    """发送当前序列里的干预目标给机器人"""
    target = _active_targets[_cycle_index]
    client.publish(MQTT_TOPIC_CONTROL, str(target))
    print(f"[SEND] -> esp32s3/control : '{target}'  ({_cycle_index + 1}/{len(_active_targets)})")
    sys.stdout.flush()


def _on_robot_done(client, msg_payload):
    """收到机器人 done 消息后推进序列"""
    global _robot_busy, _cycle_index
    print(f"[RECV] <- esp32s3/status : '{msg_payload}'")
    with _cycle_lock:
        _cycle_index += 1
        if _cycle_index >= len(_active_targets):
            _cycle_index = 0
            _robot_busy  = False
            client.publish(MQTT_TOPIC_CYCLE_DONE, "cycle_done")
            print("[DONE] 本轮干预结束！已发布 effmeet/cycle/done : 'cycle_done'")
        else:
            print(f"[NEXT] 收到完成，发送下一个...")
            _send_next_intervention(client)
    sys.stdout.flush()


def mqtt_monitor_worker():
    """机器人调度线程：顺序发 1->2->3->4，每次等 done 再发下一个"""
    try:
        global _robot_busy, _cycle_index, _mqtt_client_ref, _last_intervened_node

        client_id = "EffMeet_Brain_" + str(random.randint(0, 9999))
        client = mqtt.Client(client_id=client_id)
        _mqtt_client_ref = client

        def on_connect(c, userdata, flags, rc):
            if rc == 0:
                c.subscribe(MQTT_TOPIC_STATUS)
                print(f"[MQTT] 已连接，订阅: {MQTT_TOPIC_STATUS}")
            else:
                print(f"[MQTT] 连接失败 rc={rc}")
            sys.stdout.flush()

        def on_message(c, userdata, msg):
            payload = msg.payload.decode("utf-8", errors="ignore").strip()
            if payload.startswith("done"):
                _on_robot_done(c, payload)

        client.on_connect = on_connect
        client.on_message = on_message

        try:
            client.connect(MQTT_BROKER, MQTT_PORT, 60)
            client.loop_start()
            print("[MQTT] 机器人调度系统上线！")
        except Exception as e:
            print(f"[MQTT] 连接失败: {e}")
            return

        while True:
            time.sleep(SILENCE_TIMEOUT)
            with _cycle_lock:
                if _robot_busy:
                    print("[SCHED] 机器人忙碌中，等待...")
                    continue

                # 按发言时长从少到多排序
                sorted_nodes = sorted(speaking_times.keys(),
                                      key=lambda n: speaking_times[n])

                # 选发言最少的人，但跳过上一轮刚干预过的
                target_node = None
                for node in sorted_nodes:
                    if node != _last_intervened_node:
                        target_node = node
                        break
                # 如果所有人都被跳过了，回退选发言最少的
                if target_node is None:
                    target_node = sorted_nodes[0]

                prev_intervened = _last_intervened_node
                _last_intervened_node = target_node
                target_num = int(target_node.replace("node", ""))

                _active_targets[:] = [target_num]
                _cycle_index = 0
                _robot_busy = True

                print(f"[TRIGGER] 每120s定时干预")
                print(f"  发言时长: { {k: f'{v:.1f}s' for k, v in speaking_times.items()} }")
                print(f"  本轮目标: node{target_num} (上一轮: {prev_intervened if prev_intervened else '无'})")
                _send_next_intervention(client)

            sys.stdout.flush()
    except Exception as e:
        print(f"[FATAL] mqtt_monitor_worker 崩溃: {e}", flush=True)
        import traceback; traceback.print_exc()


def brain_worker():
    """实时监听、断句、算分贝"""
    try:
        vad_engine = VADEngine(sample_rate=SAMPLE_RATE)
    except Exception as e:
        print(f"[FATAL] VAD 引擎初始化失败: {e}", flush=True)
        import traceback; traceback.print_exc()
        return

    current_speaker    = None
    audio_buffer       = []
    silence_ticks      = 0
    max_db_in_sentence = 0

    print("[BRAIN] 监听与录音系统启动...")
    while True:
        try:
            if all(not q.empty() for q in audio_queues.values()):
                chunks   = {n: q.get() for n, q in audio_queues.items()}
                db_values = {n: get_decibels(chunks[n]) for n in audio_queues}
                winner_node = max(db_values, key=db_values.get)
                max_db      = db_values[winner_node]

                is_speaking = False
                if max_db > BASE_DB_FLOOR and vad_engine.is_speech(chunks[winner_node]):
                    is_speaking = True
                    speaking_times[winner_node] += CHUNK_DURATION

                if is_speaking:
                    if current_speaker != winner_node:
                        if current_speaker and len(audio_buffer) > 1:
                            transcribe_queue.put((current_speaker, audio_buffer, max_db_in_sentence))
                        current_speaker    = winner_node
                        audio_buffer       = [chunks[winner_node]]
                        max_db_in_sentence = max_db
                    else:
                        audio_buffer.append(chunks[winner_node])
                        max_db_in_sentence = max(max_db_in_sentence, max_db)
                    silence_ticks = 0
                else:
                    silence_ticks += 1
                    if silence_ticks > 3 and current_speaker is not None:
                        if len(audio_buffer) > 1:
                            transcribe_queue.put((current_speaker, audio_buffer, max_db_in_sentence))
                        current_speaker = None
                        audio_buffer    = []
            else:
                time.sleep(0.01)
        except Exception as e:
            print(f"[WARN] brain_worker 单次循环异常: {e}", flush=True)
            time.sleep(0.1)  # 短暂休眠后继续，避免错误风暴

# ================= 5. 主程序 =================
def main():
    MICROPHONES = find_renamed_microphones()
    print(f"[BOOT] 检测到麦克风: {list(MICROPHONES.keys())}")
    if len(MICROPHONES) < 4:
        print(f"[ERROR] 只找到 {len(MICROPHONES)} 个麦克风，需要 4 个，退出。")
        print("        请在 Windows 声音设置里把 4 个麦克风分别改名为：")
        print("        NODE1_MIC / NODE2_MIC / NODE3_MIC / NODE4_MIC")
        return

    def run_flask():
        try:
            app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)
        except Exception as e:
            print(f"[FATAL] Flask API 崩溃: {e}", flush=True)
    threading.Thread(target=run_flask, daemon=True).start()
    threading.Thread(target=whisper_worker,    daemon=True).start()
    threading.Thread(target=mqtt_monitor_worker, daemon=True).start()
    threading.Thread(target=brain_worker,      daemon=True).start()

    streams = []
    for n, i in MICROPHONES.items():
        def cb(indata, frames, time_info, status, name=n):
            audio_queues[name].put(indata.copy().tobytes())
        s = sd.InputStream(device=i, channels=1, samplerate=SAMPLE_RATE,
                           dtype='int16', blocksize=int(SAMPLE_RATE*CHUNK_DURATION), callback=cb)
        s.start()
        streams.append(s)
        print(f"[MIC] {n} 麦克风启动 (device={i})")

    print("\n[READY] 系统全部就绪！等待发言数据...")
    print(f"        干预触发：每 {SILENCE_TIMEOUT}s 自动派车一次，跳过上一轮干预过的人")
    print("        按 Ctrl+C 退出\n")
    sys.stdout.flush()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        for s in streams:
            s.stop(); s.close()
        print("\n[EXIT] 退出系统")

if __name__ == "__main__":
    main()