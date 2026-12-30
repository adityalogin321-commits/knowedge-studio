"""knowedge Viral SEO Engine v2.1 — 1-Click Copy Publish Kit & Shorts Add-Sound Sync Card.

Packs:
  - 35–42 logic-engineered related search keywords in the description
  - Tightly packed 460–496 char YouTube Tags Box (strictly <= 500 chars)
  - Automatic Hindi/Hinglish tag boost when lyrics or song title look Hindi/Hinglish
  - Crisp `hashtags_text` 1-click copy block + pre-publish checklist
"""
import re
from typing import List, Optional

from app.services.audio_engine import detect_script_and_language, to_english_script


def _format_mmss(sec: float) -> str:
    sec = max(0, int(round(sec)))
    m, s = divmod(sec, 60)
    return f"{m}:{s:02d}"


def _looks_hindi_or_hinglish(song_title: str, song_lyrics: str) -> bool:
    sample = f"{song_title or ''} {song_lyrics or ''}".strip()
    if not sample:
        return False
    lang = detect_script_and_language(sample)
    return lang in ("hi", "hi-roman")


def _clean_part_badge(badge: Optional[str]) -> str:
    if not badge or not str(badge).strip():
        return ""
    b = re.sub(r"(?i)\s*(?:of|/)\s*\d+", "", str(badge).strip()).strip(" -—·")
    m = re.search(r"(?i)part\s*(\d+)", b)
    return f" — Part {m.group(1)}" if m else f" — {b}"


def build_power_seo_kit(
    subject_title: str,
    character_or_arc: str,
    song_title: str,
    artist_name: str = "",
    mood: str = "emotional",
    is_shorts: bool = True,
    mode: str = "long_story_flow",
    duration_sec: float = 28.0,
    audio_start_sec: float = 0.0,
    drop_time_sec: Optional[float] = None,
    song_lyrics: str = "",
    related_long_title: str = "",
    part_badge: Optional[str] = None,
) -> dict:
    part_badge = _clean_part_badge(part_badge) or None
    subj = (subject_title or "Anime").strip()
    arc = (character_or_arc or subj).strip()
    song = (song_title or "Soundtrack").strip()
    artist = (artist_name or "").strip()
    song_disp = f"{song} - {artist}" if artist else song
    subj_slug = "".join(ch for ch in subj.lower() if ch.isalnum()) or "anime"
    song_slug = "".join(ch for ch in song.lower() if ch.isalnum()) or "edit"
    arc_slug = "".join(ch for ch in arc.lower() if ch.isalnum()) or subj_slug
    part_suffix = _clean_part_badge(part_badge)
    is_hindi = _looks_hindi_or_hinglish(song, song_lyrics)

    import hashlib as _hl
    seed_int = int(_hl.sha256(f"{subj}|{arc}|{song}|{mood}|{mode}".encode("utf-8")).hexdigest()[:8], 16)
    mood_cap = (mood or "emotional").strip().title()

    if is_shorts:
        short_pools = [
            f"{arc} × {song}{part_suffix} | {subj} [4K 60FPS] #shorts",
            f"The Moment {arc} Changed Everything... | {subj} × {song}{part_suffix} #shorts",
            f"{subj} — {song}{part_suffix} [{mood_cap} 4K 60FPS Edit] #anime #shorts",
            f"POV: You Witness {arc} at Peak Cinema | {song}{part_suffix} [4K 60FPS]",
            f"{arc} Didn't Hold Back — {subj} × {song}{part_suffix} [4K Twixtor] #shorts",
            f"{subj} — {song} [4K 60FPS Twixtor Edit]{part_suffix} #shorts",
            f"{arc} × {song} | {subj}{part_suffix} #shorts",
            f"{subj} × {song} [AMV] ✨{part_suffix} #shorts",
            f"Why {subj} Hits Harder With {song}{part_suffix} [4K 60FPS] #shorts",
        ]
        rot = seed_int % len(short_pools)
        titles = [short_pools[(rot + k) % len(short_pools)] for k in range(5)]
        hashtags = [
            "#shorts", "#4k60fps", "#animeedit", f"#{subj_slug}", f"#{song_slug}",
            "#amv", "#twixtor", "#aftereffects", "#viral", "#knowedge", "#anime", "#4kedit",
        ]
        if is_hindi:
            hashtags[8] = "#hindianimeedit"
        upload_window = "India Peak: 6:00 PM – 9:00 PM IST (overlaps US morning browse traffic)"
    else:
        long_pools = [
            f"The Beauty of {subj} | {song}" + (f" ({artist})" if artist else "") + f" [4K UHD 60FPS AMV]{part_suffix}",
            f"{subj} × {song} [4K 60FPS AMV]{part_suffix}",
            f"The Tragedy & Beauty of {arc} | {subj} × {song}{part_suffix} [4K 60FPS]",
            f"{arc} — {song} | {subj} {mood_cap} Story-Flow Edit [4K UHD 60FPS]",
            f"When {song} Matches {subj} Frame-for-Frame{part_suffix} [4K 60FPS AMV]",
            f"{subj} | {song}{part_suffix} — Theatrical 4K 60FPS Tribute",
            f"Inside the World of {arc} × {song}{part_suffix} [4K 60FPS Cinema]",
        ]
        rot = seed_int % len(long_pools)
        titles = [long_pools[(rot + k) % len(long_pools)] for k in range(5)]
        hashtags = [
            "#4k60fps", "#amv", "#animeedit", f"#{subj_slug}", f"#{song_slug}",
            "#animeamv", "#4kuhd", "#cinematicedit", "#aftereffects", "#knowedge", "#anime", "#storyflow",
        ]
        if is_hindi:
            hashtags[8] = "#hindianimeedit"
        upload_window = "India + Global Peak: 6:30 PM – 8:30 PM IST (Fri–Sun highest Long-Form browse)"

    hashtags_out = hashtags[:12]
    hashtags_text = " ".join(hashtags_out)

    # Build chronological chapters
    if not is_shorts:
        d = max(25.0, float(duration_sec or 120.0))
        drop_t = float(drop_time_sec) if drop_time_sec and 5.0 < drop_time_sec < d - 8.0 else d * 0.36
        chapters = [
            f"0:00 Cold Open Hook — {arc}",
            f"{_format_mmss(min(8, d * 0.08))} Atmosphere & Wound",
            f"{_format_mmss(max(12, drop_t * 0.55))} Rising Tension & Dialogue Bridge",
            f"{_format_mmss(drop_t)} Beat Drop Climax",
            f"{_format_mmss(max(drop_t + 8, d * 0.82))} Haunting Echo & Outro",
        ]
    else:
        chapters = [
            "0:00 Instant Face Hook",
            f"{_format_mmss(duration_sec * 0.35)} Tension Build",
            f"{_format_mmss(drop_time_sec or duration_sec * 0.45)} Velocity Drop Climax",
        ]
    chapters_text = "\n".join(chapters)

    lang_label = "Hindi / Hinglish" if is_hindi else "English / Global"
    pacing_note = (
        "rapid velocity-drop cuts synced tightly to every beat"
        if "velocity" in mode or "high_impact" in mode
        else (
            "unbroken theatrical dialogue cuts with -13dB ducked emotional score"
            if "dialogue" in mode
            else "silky story-flow transitions paced to breathe with the melody"
        )
    )
    hook_variants = [
        f"Step into the {mood} journey of {arc} in {subj}, cut frame-by-frame to {song_disp} ({lang_label}) — mastered in True 4K 60FPS with {pacing_note}.",
        f"A theatrical 4K 60FPS tribute to {arc} ({subj}) set to {song_disp}, engineered with {pacing_note} for maximum emotional impact.",
        f"{subj} meets {song_disp} in a native 4K UHD 60FPS cinema edit — capturing the {mood} arc of {arc} through {pacing_note}.",
        f"Built from scratch around the beat drop of {song_disp}: relive {arc}'s most unforgettable {subj} moments in 4K 60FPS with {pacing_note}.",
    ]
    story_variants = [
        f"Every transition in this {subj} × {song} piece follows a 3-Act emotional curve — opening softly on {arc}, accelerating into the beat drop, and closing on a lingering final frame.",
        f"Designed for headphones and full-screen viewing: pure untouched audio from {song_disp} paired with beat-locked {subj} cuts and crisp 60FPS motion.",
        f"From the first visual hook to the final frame of {arc}, every scene was timed to let {song_disp} breathe without over-editing or muddying the original animation.",
    ]
    hook_desc = hook_variants[seed_int % len(hook_variants)]
    story_summary = story_variants[(seed_int // 3) % len(story_variants)]
    related_line = (
        f"\nWatch the Full 4K 60FPS Video on knowedge: {related_long_title} — tap the linked Related Video below!\n"
        if (is_shorts and related_long_title) else ""
    )
    lyrics_clean = (song_lyrics or "").strip()
    if lyrics_clean:
        excerpt_lines = [to_english_script(ln.strip()) for ln in lyrics_clean.splitlines() if ln.strip()]
        excerpt_lines = [ln for ln in excerpt_lines if ln][:6]
        lyrics_block = (f"\nLYRICS — {song_disp}\n" + "\n".join(excerpt_lines) + "\n") if excerpt_lines else ""
    else:
        lyrics_block = ""

    # 35–42 logic-engineered description search tags
    desc_keywords: List[str] = [
        f"{subj} edit", f"{subj} 4k edit", f"{subj} 4k 60fps", f"{subj} amv", f"{subj} {song}",
        f"{subj} {song} edit", f"{subj} {song} amv", f"{subj} {song} 4k",
        f"{arc} edit", f"{arc} 4k edit", f"{arc} {song}", f"{arc} tribute",
        f"{song} anime edit", f"{song} amv", f"{song} 4k edit", f"{song} lyrics edit",
        f"{song_disp} edit" if artist else f"{song} aesthetic edit",
        f"{mood} anime edit", f"{mood} amv 4k", f"{mood} anime scenes",
        "4k 60fps anime edit", "4k 60fps amv", "true 4k anime edit", "ultra hd anime edit",
        "after effects anime edit", "twixtor 4k anime edit", "cinematic anime edit",
        "story flow amv", "best anime edit 2026", "viral anime edit",
        "anime aesthetic 4k", "makoto shinkai style edit", "smooth 60fps anime",
        "anime shorts 4k" if is_shorts else "emotional anime amv 4k 60fps",
        "anime status 4k" if is_shorts else "4k anime music video",
        "whatsapp status 4k anime" if is_shorts else "best amv 4k 60fps",
        "anime typography edit", "color graded anime 4k",
        "knowedge", "knowedge edits", "knowedge 4k",
    ]
    if is_hindi:
        desc_keywords = [
            f"{subj} hindi edit", f"{song} hindi anime edit", "hinglish anime edit",
            "hindi song anime amv", "bollywood anime edit 4k", "hindi whatsapp status anime",
        ] + desc_keywords

    seen, clean_dk = set(), []
    for kw in desc_keywords:
        kl = kw.strip().lower()
        if kl and kl not in seen:
            seen.add(kl)
            clean_dk.append(kw.strip())
    clean_dk = clean_dk[:42]

    description = (
        f"{hook_desc}\n"
        f"{related_line}"
        f"\n{story_summary}\n"
        + (f"\nCHAPTERS\n{chapters_text}\n" if not is_shorts else "")
        + f"{lyrics_block}\n"
        f"────────────────────\n"
        f"Anime / Scene: {subj}" + (f" ({arc})" if arc.lower() != subj.lower() else "") + "\n"
        f"Music: {song_disp}\n"
        f"Master: True 4K 60FPS · Pure Untouched Audio\n"
        f"Channel: knowedge — https://www.youtube.com/@weknowedge\n"
        f"────────────────────\n\n"
        f"Tags & Keywords:\n{', '.join(clean_dk)}\n\n"
        f"Fair Use Notice: Transformative edit crafted under Section 107 of the Copyright Act 1976 for artistic storytelling. All original media rights belong to their respective creators.\n\n"
        f"{hashtags_text}"
    ).strip()

    # Tightly packed YouTube Tags Box (460–496 chars, strictly <= 500 chars)
    raw_tags = [
        f"{subj.lower()} edit", f"{subj.lower()} 4k 60fps", f"{subj.lower()} {song.lower()}",
        f"{subj.lower()} amv", f"{arc.lower()} edit", f"{song.lower()} anime edit",
        f"{song.lower()} amv", f"{song.lower()} 4k edit",
        f"{artist.lower()} {song.lower()}" if artist else f"{subj.lower()} aesthetic",
        "4k 60fps anime edit", "anime amv 4k", "after effects anime edit",
        "twixtor 4k anime edit", f"{mood.lower()} anime edit", "cinematic anime edit 4k",
        "anime shorts 4k" if is_shorts else "story flow amv 4k",
        "viral anime shorts" if is_shorts else "emotional amv 4k 60fps",
        "4k anime status" if is_shorts else "ultra hd anime amv",
        "best anime edit 2026", "smooth 60fps anime", "makoto shinkai style edit",
        "knowedge", "knowedge edits", "knowedge 4k",
        f"{subj_slug}4k", f"{arc_slug}edit", f"{song_slug}amv",
    ]
    if is_hindi:
        raw_tags = [
            "hindi anime edit", "hinglish anime edit", f"{subj.lower()} hindi edit",
            f"{song.lower()} hindi edit", "hindi song amv 4k", "bollywood anime edit",
        ] + raw_tags

    tags_out: List[str] = []
    char_len = 0
    for tg in raw_tags:
        tg = tg.strip()
        if tg and tg not in tags_out:
            add_len = len(tg) if not tags_out else len(tg) + 2
            if char_len + add_len <= 496:
                tags_out.append(tg)
                char_len += add_len
    tags_csv = ", ".join(tags_out)

    if is_shorts and related_long_title:
        pinned_comment = (
            f"Watch the full 4K 60FPS '{related_long_title}' video on knowedge via the Related Video link below! "
            f"Which scene from {subj} gave you goosebumps the most?"
        )
    elif part_badge:
        pinned_comment = (
            f"{part_badge.strip('— ')} — Follow @weknowedge so you don't miss the next part! "
            f"Which line hit you the hardest?"
        )
    else:
        pinned_comment = (
            f"Which scene from {subj} hit you the hardest? "
            f"Drop the next Anime + Song combo you want in True 4K 60FPS!"
        )

    sync_card = (
        f"YouTube Shorts 'Add Sound' Sync Card\n"
        f"• Song: {song_disp}\n"
        f"• Exact Start Timestamp: {_format_mmss(audio_start_sec)}\n"
        f"• Clip Duration: {duration_sec:.1f}s (hard-capped < 58.5s for Shorts Audio Library)\n"
        f"• Beat-Drop Alignment Cue: {_format_mmss(drop_time_sec or duration_sec * 0.42)}\n"
        f"• Recommended Volume Mix: Original sound 100% · Added sound 80%"
    )

    entire_kit = "\n\n".join([
        f"=== TITLE #1 ===\n{titles[0]}",
        f"=== TITLE #2 ===\n{titles[1]}",
        f"=== TITLE #3 ===\n{titles[2]}",
        f"=== DESCRIPTION ===\n{description}",
        f"=== CHAPTERS ===\n{chapters_text}",
        f"=== TAGS ({len(tags_csv)}/500) ===\n{tags_csv}",
        f"=== HASHTAGS ===\n{hashtags_text}",
        f"=== PINNED COMMENT ===\n{pinned_comment}",
        f"=== SHORTS ADD-SOUND SYNC ===\n{sync_card}",
    ])

    return {
        "titles": titles,
        "recommended_title": titles[0],
        "description": description,
        "chapters": chapters_text,
        "tags_csv": tags_csv,
        "tags_char_count": len(tags_csv),
        "tags_limit": 500,
        "hashtags": hashtags_out,
        "hashtags_text": hashtags_text,
        "hindi_tag_boost": is_hindi,
        "description_keyword_count": len(clean_dk),
        "pinned_comment": pinned_comment,
        "shorts_sync_card": sync_card,
        "best_upload_window": upload_window,
        "entire_kit": entire_kit,
        "pre_publish_checklist": [
            "Upload as Unlisted first for 24–48h to verify Content ID status before switching Public.",
            "Attach the Related Video link in YouTube Studio (Shorts -> Full Long-Form 4K video)." if is_shorts else "Add End Screen + Info Cards at 35% and final 15s.",
            "Upload your favorite Calm Filmic Zero-Logo 4K Wallpaper/Thumbnail (<2MB YouTube-ready JPEG).",
            "Post the Pinned Comment within 2 minutes of publishing to trigger comment velocity.",
        ],
    }
