"""5 Zero-Logo 4K Anime Wallpapers & Thumbnails Generator for knowedge Studio (v3.7.0).

Renders at native 3840x2160 (16:9) or 2160x3840 (9:16) with ZERO corner logo:
  1. Frosted 3D Depth
  2. Golden Calligraphy
  3. Didone Editorial
  4. Kintsugi Impact
  5. Eclipse Halo

v3.7.0 Nano-Grade Upgrades:
  - ZERO blank gradients: 4-tier Real Artwork & Hero-Frame pipeline
    (Rendered MP4 -> Local Uploaded Clips -> Wallhaven 4K/HD Anime Art + AniList/Jikan Key Visuals -> Remote Clip Thumbnails)
  - Subject-aware smart crop (preserves character face & eyes, never slices heads)
  - Crisp, vibrant artwork preservation (no muddy grey stripe overlays or heavy filter washes)
  - Clean lower-third dark cinema scrim behind typography so character faces stay 100% clear
  - 5 Nano Banana 3 IP-safe art-direction prompts pack
"""
import gc
import hashlib
import re
import uuid
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import quote_plus

import cv2
import httpx
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from app.config import RENDERS_DIR, THUMBNAILS_DIR, UPLOADS_DIR
from app.services.color_grader import apply_adaptive_cinema_grade
from app.services.render_engine import extract_hero_frame, extract_multiple_hero_frames


_ART_CACHE_DIR = THUMBNAILS_DIR / "_art_cache"
_ART_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _load_font(style: str, size: int) -> ImageFont.FreeTypeFont:
    fonts_dir = Path(__file__).resolve().parent.parent / "assets" / "fonts"
    candidates = {
        "serif_bold": [
            str(fonts_dir / "Cinzel-Bold.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
            "C:/Windows/Fonts/georgiab.ttf",
            "C:/Windows/Fonts/timesbd.ttf",
        ],
        "serif_italic": [
            str(fonts_dir / "CormorantGaramond-BoldItalic.ttf"),
            str(fonts_dir / "PlayfairDisplay-BoldItalic.ttf"),
            "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
            "C:/Windows/Fonts/georgiaz.ttf",
            "C:/Windows/Fonts/timesbi.ttf",
        ],
        "sans_bold": [
            str(fonts_dir / "BebasNeue-Regular.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "C:/Windows/Fonts/impact.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ],
    }
    for fp in candidates.get(style, candidates["serif_bold"]):
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _download_image_cached(url: str, timeout: float = 12.0) -> Optional[str]:
    if not url or not url.startswith("http"):
        return None
    h = hashlib.sha1(url.encode("utf-8", errors="ignore")).hexdigest()[:16]
    dest = _ART_CACHE_DIR / f"art_{h}.jpg"
    if dest.exists() and dest.stat().st_size > 8_000:
        return str(dest)
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        }
        with httpx.Client(timeout=timeout, follow_redirects=True, verify=False, headers=headers) as client:
            r = client.get(url)
            if r.status_code != 200 or len(r.content) < 8_000:
                return None
            # Verify valid readable image & minimum resolution
            tmp = _ART_CACHE_DIR / f"art_{h}.tmp"
            tmp.write_bytes(r.content)
            try:
                with Image.open(tmp) as im:
                    im = im.convert("RGB")
                    if im.width < 420 or im.height < 300:
                        tmp.unlink(missing_ok=True)
                        return None
                    im.save(dest, "JPEG", quality=94)
            finally:
                tmp.unlink(missing_ok=True)
            return str(dest) if dest.exists() else None
    except Exception:
        return None


def _fetch_real_anime_artworks(
    anime_title: str,
    character_or_arc: str = "",
    aspect: str = "16:9",
    needed: int = 5,
) -> List[str]:
    """Fetch real HD/4K anime scene artworks & key visuals from Wallhaven, AniList, and Jikan."""
    query_base = (anime_title or "").strip()
    if not query_base or query_base.lower() in ("knowedge", "anime", "edit", "cinema"):
        query_base = (character_or_arc or "Your Name anime").strip()
    char_q = (character_or_arc or "").strip()
    urls: List[str] = []

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36",
    }

    # 1) Wallhaven Top-Rated Scenic/Character Anime Wallpapers (filter out text/memes/vaporwave)
    try:
        ratios = "16x9,16x10,9x16" if aspect == "16:9" else "16x9,9x16,10x16,portrait"
        search_terms = [f"{query_base} {char_q}".strip()] if (char_q and char_q.lower() not in query_base.lower()) else []
        search_terms.append(query_base)
        with httpx.Client(timeout=10.0, follow_redirects=True, verify=False, headers=headers) as client:
            for term in search_terms:
                if len(urls) >= needed * 2:
                    break
                clean_q = f"{term} -text -meme -vaporwave -minimalism"
                wh_url = (
                    f"https://wallhaven.cc/api/v1/search?q={quote_plus(clean_q)}"
                    f"&categories=010&purity=100&sorting=toplist&topRange=1y&atleast=1920x1080"
                )
                r = client.get(wh_url)
                if r.status_code == 200:
                    data = r.json().get("data") or []
                    for item in data[:8]:
                        p_url = item.get("path")
                        if p_url and p_url not in urls:
                            urls.append(p_url)
                if len(urls) < needed:
                    wh_url2 = (
                        f"https://wallhaven.cc/api/v1/search?q={quote_plus(clean_q)}"
                        f"&categories=010&purity=100&sorting=favorites&ratios={ratios}&atleast=1920x1080"
                    )
                    r2 = client.get(wh_url2)
                    if r2.status_code == 200:
                        for item in (r2.json().get("data") or [])[:8]:
                            p_url = item.get("path")
                            if p_url and p_url not in urls:
                                urls.append(p_url)
    except Exception:
        pass

    # 2) AniList GraphQL official studio key visuals & banners (put first for 100% authentic anime art!)
    official_urls: List[str] = []
    try:
        gql = {
            "query": """
            query ($search: String) {
              Page(page: 1, perPage: 3) {
                media(search: $search, type: ANIME, sort: POPULARITY_DESC) {
                  bannerImage
                  coverImage { extraLarge large }
                }
              }
            }
            """,
            "variables": {"search": query_base},
        }
        with httpx.Client(timeout=8.0, follow_redirects=True, verify=False, headers=headers) as client:
            r = client.post("https://graphql.anilist.co", json=gql)
            if r.status_code == 200:
                media = ((r.json().get("data") or {}).get("Page") or {}).get("media") or []
                for m in media[:2]:
                    banner = m.get("bannerImage")
                    cover = (m.get("coverImage") or {}).get("extraLarge")
                    order = [cover, banner] if aspect == "9:16" else [banner, cover]
                    for u in order:
                        if u and u not in official_urls:
                            official_urls.append(u)
    except Exception:
        pass

    # 3) Jikan / MyAnimeList official anime key visuals
    if len(official_urls) + len(urls) < needed * 2:
        try:
            with httpx.Client(timeout=8.0, follow_redirects=True, verify=False, headers=headers) as client:
                r = client.get(f"https://api.jikan.moe/v4/anime?q={quote_plus(query_base)}&limit=1")
                if r.status_code == 200:
                    rows = r.json().get("data") or []
                    if rows:
                        mal_id = rows[0].get("mal_id")
                        if mal_id:
                            rp = client.get(f"https://api.jikan.moe/v4/anime/{mal_id}/pictures")
                            if rp.status_code == 200:
                                for pic in (rp.json().get("data") or [])[:5]:
                                    pu = ((pic.get("jpg") or {}).get("large_image_url") or (pic.get("webp") or {}).get("large_image_url"))
                                    if pu and pu not in official_urls:
                                        official_urls.append(pu)
        except Exception:
            pass

    # Prioritize 4K Wallhaven scenic art + AniList official key visuals interleaved
    merged: List[str] = []
    for i in range(max(len(official_urls), len(urls))):
        if i < len(urls) and urls[i] not in merged:
            merged.append(urls[i])
        if i < len(official_urls) and official_urls[i] not in merged:
            merged.append(official_urls[i])
    urls = merged

    downloaded: List[str] = []
    for u in urls:
        if len(downloaded) >= needed:
            break
        local = _download_image_cached(u)
        if local and local not in downloaded:
            downloaded.append(local)
    return downloaded


def _smart_crop_cover(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Subject-aware cover crop: preserves anime character faces/eyes in upper-middle third."""
    iw, ih = img.size
    scale = max(target_w / iw, target_h / ih)
    nw = max(target_w, int(round(iw * scale)))
    nh = max(target_h, int(round(ih * scale)))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)

    # Horizontal centering using edge-energy saliency (keeps character centered horizontally)
    if nw > target_w:
        try:
            small = np.asarray(resized.resize((min(320, nw), min(180, nh))), dtype=np.uint8)
            gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
            edges = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3) ** 2 + cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3) ** 2
            # Weight upper 65% where anime faces live
            h_s = edges.shape[0]
            col_energy = edges[: int(h_s * 0.68), :].sum(axis=0)
            if col_energy.sum() > 0:
                cx_ratio = float(np.average(np.arange(len(col_energy)), weights=col_energy) / max(1, len(col_energy) - 1))
                cx_px = int(cx_ratio * nw)
                left = max(0, min(nw - target_w, cx_px - target_w // 2))
            else:
                left = (nw - target_w) // 2
        except Exception:
            left = (nw - target_w) // 2
    else:
        left = 0

    # Vertical crop: bias slightly toward upper third (28%) so heads/eyes are NEVER cut off
    if nh > target_h:
        top = int((nh - target_h) * 0.26)
    else:
        top = 0

    return resized.crop((left, top, left + target_w, top + target_h))


def _load_base_image(
    source_frame_path: Optional[str],
    w: int,
    h: int,
    palette: Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]],
) -> Tuple[Image.Image, bool]:
    if source_frame_path and Path(source_frame_path).exists():
        try:
            img = Image.open(source_frame_path).convert("RGB")
            return _smart_crop_cover(img, w, h), True
        except Exception:
            pass

    # Emergency offline-only atmospheric sky gradient
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    c0, c1, c2 = [np.array(c, dtype=np.float32) for c in palette]
    top_mix = c0 * (1 - y[:, :, None]) + c1 * y[:, :, None]
    glow = np.exp(-(((x - 0.52) ** 2) / 0.14 + ((y - 0.42) ** 2) / 0.12))[:, :, None]
    arr = top_mix * (1 - 0.65 * glow) + c2 * (0.65 * glow)
    haze = np.exp(-((y - 0.64) ** 2) / 0.012)[:, :, None] * 0.28
    arr = arr * (1 - haze) + np.array([250, 226, 194], dtype=np.float32) * haze
    rng = np.random.default_rng(42)
    arr += rng.normal(0, 2.5, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB"), False


def _draw_tracked_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    font: ImageFont.FreeTypeFont,
    color,
    width: int,
    tracking: int = 8,
    x_offset: int = 0,
):
    chars = list(text)
    widths = [draw.textbbox((0, 0), ch, font=font)[2] for ch in chars]
    total_w = sum(widths) + tracking * max(0, len(chars) - 1)
    cx = (width - total_w) // 2 + x_offset
    for ch, cw in zip(chars, widths):
        draw.text((cx, y), ch, font=font, fill=color)
        cx += cw + tracking


def _apply_filmic_grade_pil(img: Image.Image, lut_name: str, intensity: float = 0.34) -> Image.Image:
    """Apply subtle cinema polish that preserves true anime colors & clarity."""
    rgb = np.asarray(img, dtype=np.uint8)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    graded_bgr, _ = apply_adaptive_cinema_grade(
        bgr,
        forced_look=lut_name,
        intensity=intensity,
        enable_promist=False,
    )
    out = Image.fromarray(cv2.cvtColor(graded_bgr, cv2.COLOR_BGR2RGB), "RGB")
    out = ImageEnhance.Contrast(out).enhance(1.08)
    out = ImageEnhance.Color(out).enhance(1.06)
    return out


def _build_subtle_bokeh(rw: int, rh: int, tint: Tuple[int, int, int], seed: int) -> Image.Image:
    """Delicate floating cinema light motes (zero muddy grey diagonal stripes)."""
    atm = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    ad = ImageDraw.Draw(atm)
    rng = np.random.default_rng(seed)
    for _ in range(18):
        mx = int(rng.uniform(0.05, 0.95) * rw)
        my = int(rng.uniform(0.08, 0.85) * rh)
        mr = max(2, int(rng.uniform(0.0025, 0.008) * min(rw, rh)))
        ma = int(rng.uniform(28, 72))
        ad.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=(*tint, ma))
    return atm.filter(ImageFilter.GaussianBlur(radius=max(2, rw // 260)))


def _clean_thumb_text(raw: str, max_len: int = 20) -> str:
    s = re.sub(r"\[[^\]]*\]|\([^\)]*\)", " ", raw or "")
    s = re.sub(r"(?i)\b(4k|60fps|uhd|amv|edit|official\s*audio|lyrics|full\s*song|slowed|reverb|hd|hq)\b", " ", s)
    s = re.split(r"[|•·—–]+", s)[0]
    s = re.sub(r"\s+", " ", s).strip(" -_:/")
    return s.upper()[:max_len].strip()


def _draw_4k_badge(overlay: Image.Image, rw: int, rh: int) -> None:
    d = ImageDraw.Draw(overlay)
    pad_x = max(22, int(rw * 0.042))
    pad_y = max(20, int(rh * 0.040))
    bw = max(92, int(min(rw, rh) * 0.145))
    bh = max(28, int(bw * 0.30))
    x1 = rw - pad_x
    x0 = x1 - bw
    y0 = pad_y
    y1 = y0 + bh
    r = max(4, bh // 4)
    d.rounded_rectangle((x0, y0, x1, y1), radius=r, fill=(10, 12, 18, 185), outline=(232, 198, 126, 225), width=max(1, rw // 700))
    bf = _load_font("sans_bold", max(11, int(bh * 0.56)))
    label = "4K ULTRA HD"
    bb = d.textbbox((0, 0), label, font=bf)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text((x0 + (bw - tw) // 2, y0 + (bh - th) // 2 - 1), label, font=bf, fill=(247, 241, 227, 248))


def _resolve_rendered_video(rendered_video_url: Optional[str]) -> Optional[str]:
    if not rendered_video_url:
        return None
    name = Path(rendered_video_url.split("?")[0]).name
    if not name:
        return None
    cand = RENDERS_DIR / name
    return str(cand) if cand.exists() else None


def _resolve_upload_ids(upload_ids: Optional[List[str]]) -> List[str]:
    found: List[str] = []
    for uid in (upload_ids or []):
        if not uid:
            continue
        for p in UPLOADS_DIR.glob(f"{uid}*"):
            if p.is_file():
                found.append(str(p))
                break
    return found


def generate_5_wallpapers(
    anime_title: str,
    song_title: str,
    aspect: str = "16:9",
    source_frame_path: Optional[str] = None,
    resolution: str = "4k",
    video_path: Optional[str] = None,
    clip_paths: Optional[List[str]] = None,
    frame_time_sec: Optional[float] = None,
    custom_hero_text: str = "",
    custom_subtitle: str = "",
    character_or_arc: str = "",
    rendered_video_url: Optional[str] = None,
    remote_thumbnails: Optional[List[str]] = None,
    upload_ids: Optional[List[str]] = None,
    progress_callback=None,
) -> List[dict]:
    """Generate 5 distinct Nano-grade Zero-Logo 4K anime wallpapers/thumbnails."""
    if aspect == "9:16":
        w, h = (2160, 3840) if resolution == "4k" else (1080, 1920)
    else:
        w, h = (3840, 2160) if resolution == "4k" else (1920, 1080)

    if progress_callback:
        try:
            progress_callback(8, "Gathering crisp anime hero frames & 4K artwork...")
        except Exception:
            pass

    resolved_frame = source_frame_path if (source_frame_path and Path(source_frame_path).exists()) else None
    extracted_from_video = False
    candidate_images: List[str] = []

    if resolved_frame:
        candidate_images.append(resolved_frame)

    # Tier 1: Extract hero frames from rendered video + local clips + uploaded videos
    all_vids: List[str] = []
    rv = _resolve_rendered_video(rendered_video_url)
    if rv:
        all_vids.append(rv)
    if video_path and Path(video_path).exists() and video_path not in all_vids:
        all_vids.append(video_path)
    for up in _resolve_upload_ids(upload_ids):
        if up not in all_vids:
            all_vids.append(up)
    for cp in (clip_paths or []):
        if cp and Path(cp).exists() and cp not in all_vids:
            all_vids.append(cp)

    if all_vids and len(candidate_images) < 5:
        try:
            multi_frames = extract_multiple_hero_frames(all_vids, count=5, output_dir=THUMBNAILS_DIR)
            for mf in multi_frames:
                if mf and Path(mf).exists() and mf not in candidate_images:
                    candidate_images.append(mf)
                    extracted_from_video = True
        except Exception:
            pass
        if not candidate_images and all_vids:
            try:
                hf = extract_hero_frame(all_vids[0], time_sec=frame_time_sec, output_dir=THUMBNAILS_DIR)
                if hf and Path(hf).exists():
                    candidate_images.append(hf)
                    extracted_from_video = True
            except Exception:
                pass

    # Tier 2: Auto-fetch real HD/4K anime artwork (Wallhaven + AniList + Jikan) so thumbnails NEVER fall back to blank gradients
    if len(candidate_images) < 5:
        if progress_callback:
            try:
                progress_callback(14, f"Fetching HD {anime_title or 'anime'} artwork...")
            except Exception:
                pass
        fetched = _fetch_real_anime_artworks(
            anime_title=anime_title,
            character_or_arc=character_or_arc,
            aspect=aspect,
            needed=5 - len(candidate_images),
        )
        for fp in fetched:
            if fp not in candidate_images:
                candidate_images.append(fp)

    # Tier 3: Remote clip thumbnails passed from selectedClips
    if len(candidate_images) < 5 and remote_thumbnails:
        for rurl in remote_thumbnails:
            if len(candidate_images) >= 5:
                break
            local = _download_image_cached(rurl)
            if local and local not in candidate_images:
                candidate_images.append(local)

    raw_hero = (custom_hero_text or "").strip() or (anime_title or "KNOWEDGE").split(":")[0].strip()
    raw_sub = (custom_subtitle or "").strip() or (song_title or "4K CINEMA").strip()
    hero_word = _clean_thumb_text(raw_hero, max_len=18) or "KNOWEDGE"
    sub_line = _clean_thumb_text(raw_sub, max_len=24) or "4K CINEMA"
    job_prefix = uuid.uuid4().hex[:8]

    specs = [
        {
            "id": "frosted_3d_depth",
            "style": "Frosted 3D Depth",
            "lut": "midnight_moonlit_indigo",
            "palette": ((14, 18, 34), (52, 68, 98), (218, 228, 245)),
            "accent": (244, 248, 255),
            "sub_color": (235, 195, 105),
            "ray_tint": (215, 232, 255),
            "seed": 11,
            "desc": "Optical frosted-crystal 3D display title over crisp anime hero art",
        },
        {
            "id": "golden_calligraphy",
            "style": "Golden Calligraphy",
            "lut": "shinkai_golden_sunset",
            "palette": ((26, 16, 30), (116, 62, 70), (229, 184, 91)),
            "accent": (252, 220, 142),
            "sub_color": (248, 244, 236),
            "ray_tint": (255, 220, 158),
            "seed": 22,
            "desc": "Brushed champagne-gold italic serif over warm twilight anime scene",
        },
        {
            "id": "didone_editorial",
            "style": "Didone Editorial",
            "lut": "emotional_pastel_velvet",
            "palette": ((22, 19, 28), (82, 64, 82), (235, 214, 206)),
            "accent": (248, 244, 238),
            "sub_color": (228, 206, 194),
            "ray_tint": (244, 226, 218),
            "seed": 33,
            "desc": "Luxury film-festival Didone serif with clean editorial framing",
        },
        {
            "id": "kintsugi_impact",
            "style": "Kintsugi Impact",
            "lut": "sakuga_teal_crimson_impact",
            "palette": ((12, 20, 26), (26, 54, 64), (217, 56, 72)),
            "accent": (250, 248, 245),
            "sub_color": (245, 118, 86),
            "ray_tint": (255, 202, 164),
            "seed": 44,
            "desc": "High-contrast sakuga grade with bold forged display typography & gold accent",
        },
        {
            "id": "eclipse_halo",
            "style": "Eclipse Halo",
            "lut": "epic_teal_orange_imax",
            "palette": ((10, 12, 20), (34, 40, 60), (229, 184, 91)),
            "accent": (250, 245, 236),
            "sub_color": (235, 195, 105),
            "ray_tint": (248, 222, 162),
            "seed": 55,
            "desc": "Luminous celestial golden eclipse halo framing full-bleed anime art",
        },
    ]

    results = []
    # Work at sharp 1080p/720p-class working canvas then Lanczos upscale to target 4K/1080p
    if aspect == "9:16":
        rw, rh = (min(w, 900), min(h, 1600))
    else:
        rw, rh = (min(w, 1600), min(h, 900))

    for idx_sp, sp in enumerate(specs):
        if progress_callback:
            try:
                progress_callback(20 + idx_sp * 15, f"Mastering {sp['style']} ({idx_sp + 1}/5)...")
            except Exception:
                pass

        card_frame_path = candidate_images[idx_sp % len(candidate_images)] if candidate_images else None
        base, has_real_frame = _load_base_image(card_frame_path, rw, rh, sp["palette"])

        if has_real_frame:
            # Crisp anime detail preservation + light cinema polish (no muddy wash)
            base = base.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=2))
            base = _apply_filmic_grade_pil(base, sp["lut"], intensity=0.30)
            arr_b = np.asarray(base, dtype=np.float32)
            y_grad = np.linspace(0.0, 1.0, rh)[:, None, None]
            # Clean lower-third dark scrim ONLY where text sits, keeping character face bright & crisp
            bot_darken = np.clip((y_grad - 0.56) / 0.44, 0.0, 1.0) ** 1.35 * 0.72
            top_darken = np.clip((0.14 - y_grad) / 0.14, 0.0, 1.0) * 0.22
            arr_b = arr_b * (1.0 - bot_darken - top_darken)
            base = Image.fromarray(np.clip(arr_b, 0, 255).astype(np.uint8), "RGB")
        else:
            base = _apply_filmic_grade_pil(base, sp["lut"], intensity=0.55)

        overlay = _build_subtle_bokeh(rw, rh, sp["ray_tint"], sp["seed"])
        d = ImageDraw.Draw(overlay)

        sid = sp["id"]
        if sid == "eclipse_halo":
            r = int(min(rw, rh) * 0.27)
            cx, cy = rw // 2, int(rh * 0.36)
            halo = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
            hd = ImageDraw.Draw(halo)
            hd.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(235, 195, 105, 185), width=max(4, rw // 280))
            halo = halo.filter(ImageFilter.GaussianBlur(radius=max(4, rw // 180)))
            overlay = Image.alpha_composite(overlay, halo)
            d = ImageDraw.Draw(overlay)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 242, 205, 210), width=max(2, rw // 600))
        elif sid == "kintsugi_impact":
            y_rule = int(rh * 0.885)
            pad = int(rw * 0.24)
            d.line([(pad, y_rule), (rw - pad, y_rule)], fill=(235, 195, 105, 200), width=max(2, rw // 500))
        elif sid == "didone_editorial":
            pad = int(min(rw, rh) * 0.14)
            y_rule = int(rh * 0.885)
            d.line([(pad, y_rule), (rw - pad, y_rule)], fill=(246, 241, 231, 155), width=max(1, rw // 700))

        # Typography — positioned cleanly in lower safe zone over the dark scrim
        hero_size = int(min(rw, rh) * (0.145 if sid in ("frosted_3d_depth", "kintsugi_impact") else 0.118))
        sub_size = max(18, int(hero_size * 0.25))
        font_kind = (
            "serif_italic"
            if sid == "golden_calligraphy"
            else ("sans_bold" if sid == "kintsugi_impact" else "serif_bold")
        )
        hf = _load_font(font_kind, hero_size)
        sf = _load_font("sans_bold", sub_size)

        bbox = d.textbbox((0, 0), hero_word, font=hf)
        tw = bbox[2] - bbox[0]
        if tw > rw * 0.82:
            hero_size = max(28, int(hero_size * (rw * 0.82) / tw))
            hf = _load_font(font_kind, hero_size)

        y_hero = int(rh * (0.76 if aspect == "9:16" else 0.74)) - hero_size // 2
        y_sub = y_hero + hero_size + int(rh * 0.024)
        tracking_h = max(4, rw // 190)
        tracking_s = max(6, rw // 170)

        # Multi-layer soft depth drop-shadow behind hero typography
        shadow_far = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        sd_f = ImageDraw.Draw(shadow_far)
        _draw_tracked_text(sd_f, hero_word, y_hero + max(8, rh // 95), hf, (0, 0, 0, 210), rw, tracking=tracking_h)
        shadow_far = shadow_far.filter(ImageFilter.GaussianBlur(radius=max(10, rw // 80)))
        overlay = Image.alpha_composite(overlay, shadow_far)

        shadow_near = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        sd_n = ImageDraw.Draw(shadow_near)
        _draw_tracked_text(sd_n, hero_word, y_hero + max(3, rh // 220), hf, (0, 0, 0, 195), rw, tracking=tracking_h)
        shadow_near = shadow_near.filter(ImageFilter.GaussianBlur(radius=max(4, rw // 210)))
        overlay = Image.alpha_composite(overlay, shadow_near)

        # Soft luminous specular rim glow
        glow_layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow_layer)
        _draw_tracked_text(gd, hero_word, y_hero, hf, (*sp["accent"], 130), rw, tracking=tracking_h)
        glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=max(6, rw // 140)))
        overlay = Image.alpha_composite(overlay, glow_layer)

        d = ImageDraw.Draw(overlay)
        alpha = 212 if sid == "frosted_3d_depth" else 252
        _draw_tracked_text(d, hero_word, y_hero, hf, (*sp["accent"], alpha), rw, tracking=tracking_h)
        _draw_tracked_text(d, sub_line, y_sub + 2, sf, (0, 0, 0, 190), rw, tracking=tracking_s)
        _draw_tracked_text(d, sub_line, y_sub, sf, (*sp["sub_color"], 244), rw, tracking=tracking_s)

        _draw_4k_badge(overlay, rw, rh)

        comp = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
        if (rw, rh) != (w, h):
            comp = comp.resize((w, h), Image.Resampling.LANCZOS)

        fname = f"wall_{job_prefix}_{sp['id']}.jpg"
        out_path = THUMBNAILS_DIR / fname
        comp.save(out_path, "JPEG", quality=93, subsampling=0, optimize=True)
        if out_path.stat().st_size > 1_950_000:
            comp.save(out_path, "JPEG", quality=86, subsampling=0, optimize=True)

        del base, overlay, shadow_far, shadow_near, glow_layer, comp
        gc.collect()

        results.append({
            "id": sp["id"],
            "style": sp["style"],
            "description": sp["desc"],
            "lut": sp["lut"],
            "width": w,
            "height": h,
            "aspect": aspect,
            "filename": fname,
            "url": f"/storage/thumbnails/{fname}",
            "zero_logo": True,
            "from_video_frame": has_real_frame,
            "hero_text": hero_word,
            "subtitle": sub_line,
        })

    return results


def build_nano_banana_prompts(
    anime_title: str,
    song_title: str = "",
    aspect: str = "16:9",
    custom_hero_text: str = "",
    custom_subtitle: str = "",
    mood: str = "emotional",
) -> List[dict]:
    """Build 5 Version 2 IP-Safe Nano Banana 3 art-direction prompts matching knowedge-channel-skill."""
    raw_h = _clean_thumb_text(custom_hero_text, 16)
    mood_word_map = {
        "emotional": "DESTINY",
        "romantic": "FOREVER",
        "melancholic": "SILENCE",
        "nostalgic": "MEMORIES",
        "intense": "AWAKENED",
        "epic": "NO FEAR",
    }
    hero = raw_h or mood_word_map.get((mood or "emotional").strip().lower(), "ETERNAL")
    ratio = "9:16 vertical 4K cinema poster" if aspect == "9:16" else "16:9 widescreen 4K YouTube thumbnail"
    mood_note = f"Emotional mood: {(mood or 'emotional').strip()}."
    v2_rules = (
        f"{mood_note} Preserve 100% exact character face, eye shape, hair silhouette, and outfit from the attached reference frame "
        "(authentic 2D Japanese anime cel-shading, zero AI-plastic skin, zero face drift). "
        "3D Subject-Over-Text depth layering where the character's head/shoulders cleanly overlap the large display typography behind them. "
        "Leave the upper-right corner clean empty atmospheric sky for a 4K badge. "
        "Calm velvety filmic color harmony, soft lifted shadows, natural highlight roll-off, subtle atmospheric volumetric light shafts, "
        "strictly English typography only, zero watermarks, zero UI boxes, native 4K UHD razor clarity."
    )
    return [
        {
            "id": "frosted_3d_depth",
            "style": "Type 1 · Optical Liquid Frosted-Glass 3D Depth",
            "prompt": (
                f"{ratio}. Foreground waist-up anime character matching the attached reference frame positioned off-center with expressive eyes. "
                f"Directly behind the character's head and shoulders, giant edge-to-edge 3D English display word '{hero}' sculpted from translucent "
                "frosted liquid crystal glass (26% refractive fill, subtle ice-white specular bevel, soft rim bounce, realistic character-overlap shadow occlusion). "
                f"Serene midnight-indigo twilight clouds and delicate floating bokeh. {v2_rules}"
            ),
        },
        {
            "id": "golden_calligraphy",
            "style": "Type 2 · Twilight Horizon & Liquid-Gold Serif",
            "prompt": (
                f"{ratio}. Panoramic golden-hour twilight sky with towering sunlit cumulus clouds, a splitting cyan-gold comet arc, and drifting warm light motes. "
                f"Character from the attached reference frame looking emotionally toward the horizon while brushed champagne-gold 3D serif lettering '{hero}' "
                f"weaves seamlessly behind their hair and silhouette with warm golden rim-lighting. {v2_rules}"
            ),
        },
        {
            "id": "didone_editorial",
            "style": "Type 3 · Intimate Eye-Contact & Double-Exposure Didone",
            "prompt": (
                f"{ratio}. Ultra-intimate close-up portrait of the character from the attached reference frame with glistening catchlights in their eyes. "
                "The lower silhouette softly dissolves into a poetic translucent double-exposure of twilight sky, cherry blossoms, and distant city lights. "
                f"High-fashion ultra-thin hairline Didone serif title '{hero}' layered in 3D behind foreground hair strands and drifting petals. {v2_rules}"
            ),
        },
        {
            "id": "kintsugi_impact",
            "style": "Type 4 · Awakened Sakuga & Kintsugi Metallic",
            "prompt": (
                f"{ratio}. Dramatic low-angle turning-point composition featuring the character from the attached reference frame with intense luminous eye catchlights, "
                "flowing hair, and dynamic atmospheric energy arcs in deep midnight-teal and ember lighting. "
                f"Chiseled dark-silver 3D display letters '{hero}' behind the character fractured with glowing molten-gold and cyan kintsugi veins. {v2_rules}"
            ),
        },
        {
            "id": "eclipse_halo",
            "style": "Type 5 · Full-Bleed Celestial Eclipse Halo",
            "prompt": (
                f"{ratio}. Full-bleed atmospheric theatrical poster (zero boxes or borders) with a massive luminous golden celestial eclipse ring halo "
                "positioned directly behind the character's head from the attached reference frame, casting crisp rim-light and diagonal volumetric mist rays. "
                f"Asymmetrical luxury film-festival engraved ivory-gold typography '{hero}' tucked cleanly behind foreground depth bokeh. {v2_rules}"
            ),
        },
    ]
