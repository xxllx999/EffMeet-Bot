# -*- coding: utf-8 -*-
"""
麦克风改名核对工具：每次只开启一路 NODE*_MIC，其余三路从软件侧关闭、不采集。

现场通常有 4 只同型号麦克风，Windows 里名字一样，只能靠集线器端口前缀区分，
谁对应桌上哪个物理座位全靠猜。改名后，本工具帮你确认"设备名 ↔ 物理座位"是否吻合。

原理（隔离法）：
    - 一次只 open 一个设备的录音流，其余三路完全不采集，杜绝串音干扰；
    - 你依次走到 1/2/3/4 号座位，在每个座位敲一下麦或大声说话约 2 秒；
    - 观察实时分贝：只有"这一路设备真正所在的座位"敲击时数字会明显跳高，
      其余座位敲击几乎没反应。由此确定 NODE1_MIC ~ NODE4_MIC 各自在哪个座位。

用法（在 cloud_brain 目录下）：
    python -m tools.tap_test              # 依次核对 NODE1_MIC → NODE4_MIC
    python -m tools.tap_test --node 2     # 只核对 NODE2_MIC 这一路
    python -m tools.tap_test --node 1-2   # 只核对 NODE1_MIC 与 NODE2_MIC

按键说明（Windows）：
    Enter / 空格   结束当前这一路，进入下一路
    q / Esc        立即退出

不依赖 torch / whisper，可在打包精简环境里直接跑。
"""
import argparse
import ctypes
import io
import sys

import numpy as np
import sounddevice as sd

# 统一控制台编码，避免 GBK 控制台对 emoji/中文报 UnicodeEncodeError。
if sys.platform.startswith("win"):
    try:
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
    except Exception:
        pass
    try:
        import msvcrt

        def _key_hit():
            return msvcrt.kbhit()

        def _read_key():
            return msvcrt.getwch()
    except Exception:
        msvcrt = None
else:
    msvcrt = None

if hasattr(sys.stdout, "buffer") and (sys.stdout.encoding or "").lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True
    )
    sys.stderr = io.TextIOWrapper(
        sys.stderr.buffer, encoding="utf-8", errors="replace", line_buffering=True
    )

# 和 main_brain.py / check_mics.py 保持一致：只会识别为 NODE*_MIC 命名、且 hostapi
# 为 MME 或 DirectSound 的输入设备。
NODE_HARDWARE_MAP = ["NODE1_MIC", "NODE2_MIC", "NODE3_MIC", "NODE4_MIC"]
SAMPLE_RATE = 16000
BLOCK_SECONDS = 0.05          # 每 50ms 读一小块，让实时表和按键响应都足够快
BAR_WIDTH = 40
DB_FLOOR = -60.0              # 分贝表下限；更安静统一按 -60 显示


def _db(audio_int16):
    arr = np.frombuffer(audio_int16, dtype=np.int16)
    rms = float(np.sqrt(np.mean(arr.astype(np.float32) ** 2)))
    return 20.0 * np.log10(rms + 1e-6)


def find_renamed_mics():
    """返回 {node_key: device_index}，只含名称含 NODE*_MIC 且是输入设备、hostapi 匹配的。"""
    target = {}
    for i, dev in enumerate(sd.query_devices()):
        name = dev["name"].upper()
        if dev["max_input_channels"] <= 0:
            continue
        for expected in NODE_HARDWARE_MAP:
            if expected in name:
                hostapi = sd.query_hostapis(dev["hostapi"])["name"]
                if "MME" in hostapi or "DirectSound" in hostapi:
                    key = expected.split("_")[0].lower()
                    if key not in target:
                        target[key] = i
    return target


def _bar(db):
    level = int(np.clip((db - DB_FLOOR) / (-DB_FLOOR), 0.0, 1.0) * BAR_WIDTH)
    return "#" * level + " " * (BAR_WIDTH - level)


def _list_all_inputs():
    print("-- 系统所有输入设备 --")
    for i, dev in enumerate(sd.query_devices()):
        if dev["max_input_channels"] > 0:
            hostapi = sd.query_hostapis(dev["hostapi"])["name"]
            print(f"[{i}] {dev['name']} | in={dev['max_input_channels']} | {hostapi}")
    print("")


def monitor_one(device_index, node_label):
    """只开启这一路，实时打印分贝表；返回 'next' 继续下一路或 'quit' 退出。"""
    print("\n" + "=" * 60)
    print(f"  现在只开启 {node_label}（其余三路已关闭、不采集）")
    print("  请依次走到 1→2→3→4 号座位，在每个座位敲麦或大声说话约 2 秒")
    print(f"  哪个座位敲击时分贝明显跳高，{node_label} 就在哪个座位")
    print("  Enter/空格=下一路   q/Esc=退出")
    print("=" * 60)

    blocksize = int(SAMPLE_RATE * BLOCK_SECONDS)
    peak = DB_FLOOR
    try:
        with sd.InputStream(
            device=device_index,
            channels=1,
            samplerate=SAMPLE_RATE,
            dtype="int16",
            blocksize=blocksize,
        ) as stream:
            while True:
                data, _ = stream.read(blocksize)
                db = _db(data)
                peak = max(peak, db)
                # 用回车覆盖同一行，避免刷屏
                print(
                    f"\r  {node_label}  实时 {db:6.1f} dB  峰值 {peak:6.1f} dB  "
                    f"[{_bar(db)}]",
                    end="",
                    flush=True,
                )
                if msvcrt is not None and _key_hit():
                    key = _read_key()
                    if key in ("q", "Q", "\x1b"):
                        print("\n")
                        return "quit"
                    if key in ("\r", "\n", " "):
                        print("\n")
                        return "next"
    except Exception as exc:
        print(f"\n  ❌ {node_label} 打开录音失败：{exc}")
        return "next"
    return "next"


def parse_nodes(arg_value):
    """把 --node 参数解析成有序的 node key 列表，如 '2' -> ['node2']，'1-3' -> node1..3。"""
    if not arg_value:
        return ["node1", "node2", "node3", "node4"]
    keys = []
    for part in arg_value.replace(" ", "").split(","):
        if "-" in part:
            lo, hi = part.split("-", 1)
            for n in range(int(lo), int(hi) + 1):
                keys.append(f"node{n}")
        else:
            keys.append(f"node{int(part)}")
    # 去重并保持顺序
    seen = set()
    ordered = []
    for k in keys:
        if k not in seen:
            seen.add(k)
            ordered.append(k)
    return ordered


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--node", default=None,
                        help="只核对指定麦克风，如 2 或 1-3 或 1,3（默认全部 1-4）")
    parser.add_argument("--list", action="store_true",
                        help="只列出系统输入设备和识别到的 NODE*_MIC，不采集")
    args = parser.parse_args()

    print("=== 麦克风改名核对（隔离法：每次只开一路）===")
    sys.stdout.flush()

    if args.list:
        _list_all_inputs()
        mics = find_renamed_mics()
        print(f"识别到 {len(mics)}/4 路 NODE*_MIC：{sorted(mics) if mics else '（无）'}")
        return

    mics = find_renamed_mics()
    print(f"识别到 {len(mics)}/4 路 NODE*_MIC：{sorted(mics) if mics else '（无）'}")
    sys.stdout.flush()

    targets = parse_nodes(args.node)
    for key in targets:
        if key not in mics:
            print(f"\n  ❌ {key.upper()}：未识别到（设备没连上，或没改名为 {key.upper()}_MIC）")
            continue
        idx = mics[key]
        result = monitor_one(idx, key.upper())
        if result == "quit":
            break

    print("\n=== 核对小结 ===")
    print("根据每一路的峰值座位，对照下表确认命名是否正确：")
    print("  座位1 <-> NODE1_MIC    座位2 <-> NODE2_MIC")
    print("  座位3 <-> NODE3_MIC    座位4 <-> NODE4_MIC")
    print("若发现某一路的峰值出现在错误座位，请回到 Windows 重新改名后再核对。")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
