# ncm (NetEase Cloud Music 加密格式) 解密器
# 用途：把用户自己手机上网易云客户端下载的 .ncm 还原为原始 mp3/flac，供个人 App 离线播放。
# 算法为公开的 ncm 容器格式：XOR 0x64 -> AES-128-ECB(核心密钥) 解出曲目密钥 -> 类 RC4 密钥盒流解密。
import struct
import sys
from pathlib import Path

from Crypto.Cipher import AES

CORE_KEY = b"hzHRAmso5kInbaxW"


def decrypt(path: Path, out_dir: Path) -> Path:
    data = path.read_bytes()
    assert data[:8] == b"CTENFDAM", f"{path.name}: 不是 ncm 文件"

    # 1) 曲目密钥
    key_len = struct.unpack("<I", data[10:14])[0]
    key_data = bytes(b ^ 0x64 for b in data[14:14 + key_len])
    plain = AES.new(CORE_KEY, AES.MODE_ECB).decrypt(key_data)
    pad = plain[-1]
    music_key = plain[17:len(plain) - pad]  # 去 "neteasecloudmusic" 前缀与 PKCS7 填充
    offset = 14 + key_len

    # 1.5) 元数据块（新版格式）：长度(4) + 内容 XOR 0x63 的 JSON，跳过即可
    meta_len = struct.unpack("<I", data[offset:offset + 4])[0]
    offset += 4 + meta_len

    # 2) 密钥盒（类 RC4 KSA，盒长 256）
    box = list(range(256))
    c, last, key_off = 0, 0, 0
    for i in range(256):
        swap = box[i]
        c = (swap + last + music_key[key_off]) & 0xFF
        key_off = (key_off + 1) % len(music_key)
        box[i] = box[c]
        box[c] = swap
        last = c

    # 3) 跳过 CRC(4) + 间隔(5) + 封面图
    offset += 4 + 5
    img_len = struct.unpack("<I", data[offset:offset + 4])[0]
    offset += 4 + img_len

    audio = bytearray(data[offset:])
    for i in range(len(audio)):
        j = (i + 1) & 0xFF
        audio[i] ^= box[(box[j] + box[(box[j] + j) & 0xFF]) & 0xFF]

    # 4) 按魔数判断真实格式
    if audio[:4] == b"fLaC":
        ext = ".flac"
    elif audio[:3] == b"ID3" or audio[0] == 0xFF:
        ext = ".mp3"
    else:
        ext = ".bin"
    out = out_dir / (path.stem + ext)
    out.write_bytes(bytes(audio))
    return out


if __name__ == "__main__":
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    dst.mkdir(parents=True, exist_ok=True)
    files = [src] if src.is_file() else sorted(src.glob("*.ncm"))
    for f in files:
        o = decrypt(f, dst)
        print(f"{f.name} -> {o.name} ({o.stat().st_size} B)")
