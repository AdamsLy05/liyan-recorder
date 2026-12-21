# -*- coding: utf-8 -*-
"""
理砚 背景音乐合成器。

为什么要自己合成而不是找网上的「免版权音乐」：
  1. 所谓「免版权」站点的授权链条常常不清晰（CC-BY 要署名、CC0 站可能混入
     未授权曲目），一旦打包进 APK 就等于再分发，风险不可控；
  2. 自己合成的音频著作权归属清晰，不存在任何第三方权利；
  3. 完全可控 —— 长度、音量包络、情绪都能精确调，也便于压缩到很小。

音频规格：单声道 / 22050 Hz / 16-bit PCM。
  为什么是 22050 Hz 而不是 44100：这些曲子全是低频正弦与柔和泛音，
  奈奎斯特频率 11 kHz 已足够；体积直接减半，APK 更小。
  为什么单声道：背景氛围音乐不需要声场宽度，立体声无意义地翻倍体积。

作曲思路（「夜晚 · 优雅」）：
  - 音阶用大调五声音阶（去掉半音倾向），天然无刺耳音程；
  - 和声进行走 I - vi - IV - V 类的舒缓循环，每次变化都很慢（8 拍）；
  - 主旋律是「钟」音色：正弦 + 二次泛音，指数衰减包络，起音略慢；
  - 铺底 Pad：几个略微失谐的正弦叠加，产生极慢的拍频，听感像呼吸；
  - 加一层极轻的低八度长音做地基，避免高频簇拥造成的疲劳感。
"""
import math
import os
import struct
import wave

import numpy as np

SR = 22050          # 采样率
BITS = 16           # 位深

# 半音 → 频率。A4 = 440。
def note_freq(semitones_from_a4: float) -> float:
    return 440.0 * (2.0 ** (semitones_from_a4 / 12.0))


# 音名 → 相对 A4 的半音数。C4 = A4 - 9。
_NOTE_BASE = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}


def n(name: str) -> float:
    """把 'C4' / 'F#3' / 'Bb5' 转成频率。"""
    letter = name[0].upper()
    idx = 1
    acc = 0
    while idx < len(name) and name[idx] in "#b":
        acc += 1 if name[idx] == "#" else -1
        idx += 1
    octave = int(name[idx:])
    semis = _NOTE_BASE[letter] + acc + (octave - 4) * 12
    return note_freq(semis)


def env_pluck(length: int, attack: float, decay: float) -> np.ndarray:
    """钟/拨弦类包络：慢起音 + 指数衰减。"""
    t = np.arange(length) / SR
    a = np.clip(t / max(attack, 1e-4), 0.0, 1.0)
    d = np.exp(-t / max(decay, 1e-4))
    return a * d


def env_pad(length: int, fade: float) -> np.ndarray:
    """Pad 包络：两端做正弦淡入淡出，中间保持。"""
    t = np.arange(length) / SR
    total = length / SR
    fade = min(fade, total / 2)
    a = np.clip(t / fade, 0.0, 1.0)
    b = np.clip((total - t) / fade, 0.0, 1.0)
    return np.sin(np.minimum(a, 1.0) * math.pi / 2) * np.sin(np.minimum(b, 1.0) * math.pi / 2)


def bell(freq: float, dur: float, amp: float = 0.5, decay: float = 2.2) -> np.ndarray:
    """柔和钟声：基频 + 2 次 + 3 次泛音，泛音衰减更快。"""
    length = int(dur * SR)
    t = np.arange(length) / SR
    e = env_pluck(length, attack=0.35, decay=decay)
    s = (
        np.sin(2 * math.pi * freq * t)
        + 0.32 * np.sin(2 * math.pi * freq * 2 * t) * np.exp(-t / (decay * 0.45))
        + 0.12 * np.sin(2 * math.pi * freq * 3 * t) * np.exp(-t / (decay * 0.30))
    )
    return amp * e * s


def pad(freq: float, dur: float, amp: float = 0.2) -> np.ndarray:
    """铺底 Pad：三个轻微失谐的正弦，形成缓慢拍频（呼吸感）。"""
    length = int(dur * SR)
    t = np.arange(length) / SR
    e = env_pad(length, fade=max(1.5, dur * 0.25))
    detune = [0.0, 0.35, -0.28]      # 音分级别，越小越融合
    s = np.zeros(length)
    for cents in detune:
        f = freq * (2 ** (cents / 1200.0))
        s += np.sin(2 * math.pi * f * t) / len(detune)
    # 极轻的三角波着色，让 Pad 不那么"电子"
    s += 0.06 * np.sin(2 * math.pi * freq * t * 0.5) / len(detune)
    return amp * e * s


def add(buf: np.ndarray, sig: np.ndarray, at_sec: float, gain: float = 1.0):
    """把 sig 叠加进 buf 的指定时间点。"""
    start = int(at_sec * SR)
    if start >= len(buf):
        return
    end = min(len(buf), start + len(sig))
    buf[start:end] += sig[: end - start] * gain


def soft_clip(x: np.ndarray, drive: float = 1.0) -> np.ndarray:
    """tanh 软削波，防止峰值溢出，听感也更温暖。"""
    return np.tanh(x * drive)


def fade_edges(x: np.ndarray, sec: float = 0.02) -> np.ndarray:
    """整体首尾淡入淡出，消除点击声。"""
    k = int(sec * SR)
    if k * 2 >= len(x):
        return x
    ramp = np.linspace(0, 1, k)
    x[:k] *= ramp
    x[-k:] *= ramp[::-1]
    return x


def write_wav(path: str, x: np.ndarray, peak_dbfs: float = -3.0):
    """归一化到目标峰值，写 16-bit PCM WAV。"""
    x = normalize(x, peak_dbfs)
    data = (np.clip(x, -1.0, 1.0) * 32767.0).astype("<i2")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    return os.path.getsize(path)


def normalize(x: np.ndarray, peak_dbfs: float = -3.0) -> np.ndarray:
    m = float(np.max(np.abs(x))) or 1.0
    target = 10 ** (peak_dbfs / 20.0)
    return x / m * target


def write_ogg(path: str, x: np.ndarray, quality: float = 0.35):
    """
    写 OGG Vorbis。

    为什么最终交付用 OGG 而不是 WAV：
      - WAV 三首合计 ~5.4 MB，APK 会明显变大；
      - Vorbis 在 ~64 kbps 下对这种「慢速正弦 + 长混响尾巴」的信号几乎无损感，
        体积能压到 WAV 的 1/10，且 Android 原生支持（MediaPlayer / ExoPlayer 均可）。

    ⚠️ 必须「分块流式写」，不能一次性 sf.write 整个长信号：
    本机环境下对 90 万采样点的数组调用一次性 Vorbis 编码会让进程直接
    硬崩（exit 127，无任何 Python traceback，是 native 层的内存访问错误）。
    改成 SoundFile 上下文 + 4096 帧分块写就完全稳定。
    """
    import soundfile as sf
    x = normalize(x, -3.0).astype(np.float32)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with sf.SoundFile(path, "w", samplerate=SR, channels=1,
                      format="OGG", subtype="VORBIS") as f:
        block = 4096
        for i in range(0, len(x), block):
            f.write(x[i:i + block])
    return os.path.getsize(path)


# ---------------------------------------------------------------------------
# 曲目 1：夜巡 Nocturne
#   最"正统"的夜晚气质。C 大调五声，8 拍换一次和声，钟声稀疏。
# ---------------------------------------------------------------------------
def nocturne() -> np.ndarray:
    bpm = 52
    beat = 60.0 / bpm
    bars = 8
    total = beat * 4 * bars + 4.0
    buf = np.zeros(int(total * SR))

    # 和声进行（每小节一个），走 C - Am - F - G - C - Am - F - G
    prog = [
        ("C3", ["C4", "E4", "G4"]),
        ("A2", ["A3", "C4", "E4"]),
        ("F2", ["F3", "A3", "C4"]),
        ("G2", ["G3", "B3", "D4"]),
        ("C3", ["C4", "E4", "G4"]),
        ("A2", ["A3", "C4", "E4"]),
        ("F2", ["F3", "A3", "C4"]),
        ("G2", ["G3", "B3", "D4"]),
    ]

    for i, (bass, chord) in enumerate(prog):
        at = i * 4 * beat
        # 低音地基
        add(buf, pad(n(bass), 4 * beat, amp=0.26), at)
        # 和声 Pad（整小节持续）
        for c in chord:
            add(buf, pad(n(c), 4 * beat, amp=0.13), at)
        # 稀疏钟声：在每小节第 1 与第 3 拍落一两颗
        top = chord[2] if i % 2 == 0 else chord[1]
        add(buf, bell(n(top), 3.2, amp=0.30), at + 0.02)
        if i % 2 == 1:
            add(buf, bell(n(chord[0]) * 2, 2.6, amp=0.20), at + 2 * beat)

    # 一条极慢的高音旋律线，跨小节
    mel = [
        (4 * beat * 0, "E5", 3.0),
        (4 * beat * 1, "D5", 3.0),
        (4 * beat * 2.5, "C5", 3.4),
        (4 * beat * 4, "G5", 3.2),
        (4 * beat * 5, "E5", 3.0),
        (4 * beat * 6.5, "A5", 3.6),
        (4 * beat * 7, "G5", 3.0),
    ]
    for at, name, dur in mel:
        add(buf, bell(n(name), dur, amp=0.17, decay=2.8), at)

    return fade_edges(soft_clip(buf, 0.9))


# ---------------------------------------------------------------------------
# 曲目 2：雨夜 Rainwake
#   更"流动"一点：音符密度略高，像窗外细雨，情绪偏温柔。
# ---------------------------------------------------------------------------
def rainwake() -> np.ndarray:
    bpm = 60
    beat = 60.0 / bpm
    bars = 8
    total = beat * 4 * bars + 4.0
    buf = np.zeros(int(total * SR))

    # A 小调五声（A C D E G），比大调更内敛
    prog = [
        ("A2", ["A3", "C4", "E4"]),
        ("F2", ["F3", "A3", "C4"]),
        ("C3", ["C4", "E4", "G4"]),
        ("G2", ["G3", "B3", "D4"]),
        ("A2", ["A3", "C4", "E4"]),
        ("D3", ["D4", "F4", "A4"]),
        ("F2", ["F3", "A3", "C4"]),
        ("G2", ["G3", "B3", "D4"]),
    ]

    for i, (bass, chord) in enumerate(prog):
        at = i * 4 * beat
        add(buf, pad(n(bass), 4 * beat, amp=0.24), at)
        for c in chord:
            add(buf, pad(n(c), 4 * beat, amp=0.12), at)
        # 「雨滴」：每拍一颗轻钟，音量随机起伏，模拟疏密不均
        for b in range(4):
            rng = 0.13 + 0.10 * ((i * 7 + b * 3) % 5) / 4.0
            deg = chord[(i + b) % len(chord)]
            add(buf, bell(n(deg) * 2, 2.4, amp=rng, decay=1.9), at + b * beat + (b * 0.07))

    return fade_edges(soft_clip(buf, 0.9))


# ---------------------------------------------------------------------------
# 曲目 3：长夜 Longnight
#   最安静的一首。几乎没有旋律，只有缓慢移动的和声块，适合边写边听。
# ---------------------------------------------------------------------------
def longnight() -> np.ndarray:
    bpm = 44
    beat = 60.0 / bpm
    bars = 8
    total = beat * 4 * bars + 5.0
    buf = np.zeros(int(total * SR))

    prog = [
        ("D2", ["D3", "F3", "A3"]),
        ("A2", ["A3", "C4", "E4"]),
        ("B2", ["B3", "D4", "F4"]),
        ("G2", ["G3", "B3", "D4"]),
        ("D2", ["D3", "F3", "A3"]),
        ("F2", ["F3", "A3", "C4"]),
        ("C3", ["C4", "E4", "G4"]),
        ("G2", ["G3", "B3", "D4"]),
    ]

    for i, (bass, chord) in enumerate(prog):
        at = i * 4 * beat
        add(buf, pad(n(bass), 4 * beat + 1.0, amp=0.30), at)
        for j, c in enumerate(chord):
            # 声部错开进入，形成缓慢的层叠
            add(buf, pad(n(c), 4 * beat + 0.8 - j * 0.15, amp=0.115), at + j * 0.18)
        # 每两小节一次极远的钟，留白为主
        if i % 2 == 0:
            add(buf, bell(n(chord[2]) * 2, 4.0, amp=0.14, decay=3.4), at + 0.4)

    return fade_edges(soft_clip(buf, 0.9))


TRACKS = [
    ("bgm_nocturne", nocturne),
    ("bgm_rainwake", rainwake),
    ("bgm_longnight", longnight),
]

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.abspath(os.path.join(here, "..", "app", "src", "main", "res", "raw"))
    preview_dir = os.path.abspath(os.path.join(here, "..", "bgm-preview"))
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)
    total = 0
    for name, fn in TRACKS:
        sig = fn()
        dur = len(sig) / SR
        ogg = os.path.join(out_dir, name + ".ogg")
        size = write_ogg(ogg, sig)
        total += size
        # 同时留一份 WAV 预览在项目外，方便在电脑上直接试听
        write_wav(os.path.join(preview_dir, name + ".wav"), sig)
        print(f"{name:16s} 时长 {dur:5.1f}s  OGG {size/1024:7.1f} KB  -> {ogg}")
    print(f"\nAPK 内音频总计 {total/1024:.1f} KB")
