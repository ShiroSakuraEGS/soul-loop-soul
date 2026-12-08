"""Soul Loop Soul 0.3.2 — 純 Python 零依賴 ISO/IEC 18004 QR Code 編碼器（終端文字版 + 高清投影 SVG）。

支援 Byte Mode（UTF-8 URL 最佳相容）、EC Level M（15% 容錯）與 Version 1–10（可容納高達 213 位元組 URL，
完整涵蓋所有 `https://xxx.trycloudflare.com` 分享連結），確保 Windows `soul.exe`、macOS、Linux、Colab
免裝任何外部套件皆能輸出手機可實掃的標準 QR Code。
"""

from __future__ import annotations

from typing import Final

# GF(256) 查表（多項式 0x11D）
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        nxt = [0] * (len(poly) + 1)
        root = _GF_EXP[i]
        for j, c in enumerate(poly):
            nxt[j] ^= c
            nxt[j + 1] ^= _gf_mul(c, root)
        poly = nxt
    return poly


def _rs_remainder(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_generator(ec_len)
    rem = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = rem[i]
        if coef != 0:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], coef)
    return rem[len(data) :]


# Version 1..10 (EC Level M): (total_data_cw, ec_cw_per_block, group1_blocks, group1_data, group2_blocks, group2_data)
_VERSION_M_SPECS: Final[dict[int, tuple[int, int, int, int, int, int]]] = {
    1: (16, 10, 1, 16, 0, 0),
    2: (28, 16, 1, 28, 0, 0),
    3: (44, 26, 1, 44, 0, 0),
    4: (64, 18, 2, 32, 0, 0),
    5: (86, 24, 2, 43, 0, 0),
    6: (108, 16, 4, 27, 0, 0),
    7: (124, 18, 4, 31, 0, 0),
    8: (154, 22, 2, 38, 2, 39),
    9: (182, 22, 3, 36, 2, 37),
    10: (216, 26, 4, 43, 1, 44),
}

_ALIGNMENT_CENTERS: Final[dict[int, list[int]]] = {
    1: [],
    2: [6, 18],
    3: [6, 22],
    4: [6, 26],
    5: [6, 30],
    6: [6, 34],
    7: [6, 22, 38],
    8: [6, 24, 42],
    9: [6, 26, 46],
    10: [6, 28, 50],
}

# Version >= 7 的 18-bit 版本資訊（BCH(18,6)）
_VERSION_INFO_BITS: Final[dict[int, int]] = {
    7: 0x07C94,
    8: 0x085BC,
    9: 0x09A99,
    10: 0x0A4D3,
}

# EC Level M（格式代碼 00）對應 Mask 0..7 之 15-bit 格式資訊（已含 0x5412 XOR）
_FORMAT_INFO_M: Final[list[int]] = [
    0x5412,
    0x5125,
    0x5E7C,
    0x5B4B,
    0x45F9,
    0x40CE,
    0x4F97,
    0x4AA0,
]


def _select_version(byte_len: int) -> int:
    for ver in range(1, 11):
        total_data = _VERSION_M_SPECS[ver][0]
        count_bits = 8 if ver <= 9 else 16
        # Byte mode indicator (4 bits) + count + data + terminator
        needed_bytes = (4 + count_bits + byte_len * 8 + 7) // 8
        if needed_bytes <= total_data:
            return ver
    raise ValueError("URL 過長，超過內建 QR Code Version 10 容量上限。")


def _encode_data_codewords(payload: bytes, ver: int) -> list[int]:
    total_data, ec_per_blk, g1_blks, g1_len, g2_blks, g2_len = _VERSION_M_SPECS[ver]
    bits: list[int] = []

    def _push(val: int, width: int) -> None:
        for shift in range(width - 1, -1, -1):
            bits.append((val >> shift) & 1)

    _push(0b0100, 4)  # Byte mode
    _push(len(payload), 8 if ver <= 9 else 16)
    for b in payload:
        _push(b, 8)

    # Terminator（最多 4 bits）
    cap_bits = total_data * 8
    term = min(4, cap_bits - len(bits))
    _push(0, term)
    while len(bits) % 8 != 0:
        bits.append(0)

    data_cw: list[int] = []
    for i in range(0, len(bits), 8):
        byte_val = 0
        for b in bits[i : i + 8]:
            byte_val = (byte_val << 1) | b
        data_cw.append(byte_val)

    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(data_cw) < total_data:
        data_cw.append(pad_bytes[pad_idx % 2])
        pad_idx += 1

    # 切分區塊並計算 Reed-Solomon 糾錯碼
    data_blocks: list[list[int]] = []
    ec_blocks: list[list[int]] = []
    offset = 0
    for _ in range(g1_blks):
        blk = data_cw[offset : offset + g1_len]
        offset += g1_len
        data_blocks.append(blk)
        ec_blocks.append(_rs_remainder(blk, ec_per_blk))
    for _ in range(g2_blks):
        blk = data_cw[offset : offset + g2_len]
        offset += g2_len
        data_blocks.append(blk)
        ec_blocks.append(_rs_remainder(blk, ec_per_blk))

    # 交錯排列資料與糾錯碼
    interleaved: list[int] = []
    max_data_len = max(len(b) for b in data_blocks)
    for i in range(max_data_len):
        for blk in data_blocks:
            if i < len(blk):
                interleaved.append(blk[i])
    for i in range(ec_per_blk):
        for ec in ec_blocks:
            interleaved.append(ec[i])
    return interleaved


def _build_base_matrix(ver: int) -> tuple[list[list[bool]], list[list[bool]]]:
    size = ver * 4 + 17
    mat = [[False] * size for _ in range(size)]
    func = [[False] * size for _ in range(size)]

    def _set(r: int, c: int, dark: bool) -> None:
        if 0 <= r < size and 0 <= c < size:
            mat[r][c] = dark
            func[r][c] = True

    # 3 個定位圖形 + 隔離邊框
    for fr, fc in ((0, 0), (0, size - 7), (size - 7, 0)):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = fr + dr, fc + dc
                if 0 <= r < size and 0 <= c < size:
                    in_outer = 0 <= dr <= 6 and 0 <= dc <= 6
                    dark = in_outer and (
                        dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                    _set(r, c, dark)

    # 時序線（Timing Patterns）
    for i in range(8, size - 8):
        _set(6, i, i % 2 == 0)
        _set(i, 6, i % 2 == 0)

    # 對齊圖形（Alignment Patterns）
    centers = _ALIGNMENT_CENTERS[ver]
    for r0 in centers:
        for c0 in centers:
            if func[r0][c0]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    _set(r0 + dr, c0 + dc, dark)

    # 保留格式資訊區與暗模組
    for i in range(9):
        if i != 6:
            func[8][i] = True
            func[i][8] = True
    for i in range(8):
        func[8][size - 1 - i] = True
        func[size - 1 - i][8] = True
    _set(4 * ver + 9, 8, True)

    # Version >= 7 版本資訊區
    if ver in _VERSION_INFO_BITS:
        vbits = _VERSION_INFO_BITS[ver]
        for i in range(18):
            bit = bool((vbits >> i) & 1)
            r = i // 3
            c = size - 11 + (i % 3)
            _set(r, c, bit)
            _set(c, r, bit)

    return mat, func


def _apply_format_bits(mat: list[list[bool]], mask_id: int) -> None:
    size = len(mat)
    bits = _FORMAT_INFO_M[mask_id]
    coords_a = [
        (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
        (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8),
    ]
    coords_b = [
        (size - 1, 8), (size - 2, 8), (size - 3, 8), (size - 4, 8),
        (size - 5, 8), (size - 6, 8), (size - 7, 8),
        (8, size - 8), (8, size - 7), (8, size - 6), (8, size - 5),
        (8, size - 4), (8, size - 3), (8, size - 2), (8, size - 1),
    ]
    for i in range(15):
        dark = bool((bits >> (14 - i)) & 1)
        ra, ca = coords_a[i]
        rb, cb = coords_b[i]
        mat[ra][ca] = dark
        mat[rb][cb] = dark


def _mask_cond(mask_id: int, r: int, c: int) -> bool:
    if mask_id == 0:
        return (r + c) % 2 == 0
    if mask_id == 1:
        return r % 2 == 0
    if mask_id == 2:
        return c % 3 == 0
    if mask_id == 3:
        return (r + c) % 3 == 0
    if mask_id == 4:
        return (r // 2 + c // 3) % 2 == 0
    if mask_id == 5:
        return ((r * c) % 2 + (r * c) % 3) == 0
    if mask_id == 6:
        return (((r * c) % 2 + (r * c) % 3) % 2) == 0
    return (((r + c) % 2 + (r * c) % 3) % 2) == 0


def _penalty_score(mat: list[list[bool]]) -> int:
    size = len(mat)
    score = 0
    # 連續同色行列懲罰
    for r in range(size):
        run = 1
        for c in range(1, size):
            if mat[r][c] == mat[r][c - 1]:
                run += 1
            else:
                if run >= 5:
                    score += 3 + (run - 5)
                run = 1
        if run >= 5:
            score += 3 + (run - 5)
    for c in range(size):
        run = 1
        for r in range(1, size):
            if mat[r][c] == mat[r - 1][c]:
                run += 1
            else:
                if run >= 5:
                    score += 3 + (run - 5)
                run = 1
        if run >= 5:
            score += 3 + (run - 5)
    # 2x2 同色方塊懲罰
    for r in range(size - 1):
        for c in range(size - 1):
            v = mat[r][c]
            if v == mat[r][c + 1] == mat[r + 1][c] == mat[r + 1][c + 1]:
                score += 3
    # 黑白比例平衡
    dark = sum(1 for row in mat for cell in row if cell)
    ratio = abs(dark * 100 // (size * size) - 50)
    score += (ratio // 5) * 10
    return score


def generate_qr_matrix(text: str) -> list[list[bool]]:
    """將輸入字串編碼為標準 QR Code 二維布林矩陣（`True` = 黑格）。"""
    payload = text.encode("utf-8")
    ver = _select_version(len(payload))
    codewords = _encode_data_codewords(payload, ver)
    bitstream: list[bool] = []
    for cw in codewords:
        for shift in range(7, -1, -1):
            bitstream.append(bool((cw >> shift) & 1))

    base_mat, func = _build_base_matrix(ver)
    size = len(base_mat)

    # 依標準蛇形路徑填入資料位元
    bit_idx = 0
    col = size - 1
    going_up = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if going_up else range(size)
        for row in rows:
            for dc in (0, -1):
                c = col + dc
                if not func[row][c]:
                    base_mat[row][c] = bitstream[bit_idx] if bit_idx < len(bitstream) else False
                    bit_idx += 1
        col -= 2
        going_up = not going_up

    # 測試 8 種 Mask 選出視覺懲罰最低之矩陣
    best_mat: list[list[bool]] | None = None
    best_score = 10**9
    for mask_id in range(8):
        cand = [row[:] for row in base_mat]
        for r in range(size):
            for c in range(size):
                if not func[r][c] and _mask_cond(mask_id, r, c):
                    cand[r][c] = not cand[r][c]
        _apply_format_bits(cand, mask_id)
        sc = _penalty_score(cand)
        if sc < best_score:
            best_score = sc
            best_mat = cand

    return best_mat or base_mat


def render_qr_terminal(text: str, *, border: int = 2) -> str:
    """以 Unicode 上下半格方塊（▀▄█）渲染緊湊、終端機可直接手機掃描的文字版 QR Code。"""
    mat = generate_qr_matrix(text)
    size = len(mat)
    full = size + border * 2
    padded = [[False] * full for _ in range(full)]
    for r in range(size):
        for c in range(size):
            padded[r + border][c + border] = mat[r][c]

    lines: list[str] = []
    for r in range(0, full, 2):
        row_chars: list[str] = []
        for c in range(full):
            top = padded[r][c]
            bot = padded[r + 1][c] if r + 1 < full else False
            if top and bot:
                row_chars.append("█")
            elif top and not bot:
                row_chars.append("▀")
            elif not top and bot:
                row_chars.append("▄")
            else:
                row_chars.append(" ")
        lines.append("".join(row_chars))
    return "\n".join(lines)


def render_qr_svg(text: str, *, module_px: int = 8, border: int = 4) -> str:
    """產出適合教室大螢幕投影的高清純向量白底純黑 SVG QR Code。"""
    mat = generate_qr_matrix(text)
    size = len(mat)
    full = (size + border * 2) * module_px
    rects: list[str] = [f'<rect width="{full}" height="{full}" fill="#FFFFFF"/>']
    for r in range(size):
        for c in range(size):
            if mat[r][c]:
                x = (c + border) * module_px
                y = (r + border) * module_px
                rects.append(f'<rect x="{x}" y="{y}" width="{module_px}" height="{module_px}" fill="#0A0D14"/>')
    body = "".join(rects)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {full} {full}" '
        f'width="{full}" height="{full}" shape-rendering="crispEdges">{body}</svg>'
    )
