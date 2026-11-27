import re
from typing import Dict

import yt_dlp

from spotidown.logger import get_logger

logger = get_logger(__name__)

class SmartAudioMatcher:
    """
    Intelligent audio candidate matching engine:
    1. Scans multiple search candidates (YouTube and YouTube Music).
    2. Performs strict duration delta matching against Spotify metadata.
    3. Rewards official Topic channels, Vevo, and official audio releases.
    4. Strongly penalizes unofficial covers, remixes, live recordings, slowed, and sped-up videos.
    """
    
    BAD_KEYWORDS = [
        "remix", "live", "concert", "cover", "karaoke", "instrumental",
        "acoustic", "slowed", "sped up", "nightcore", "reverb",
        "8d", "bass boosted", "reaction", "tutorial", "mashup",
        "parody", "teaser", "trailer", "preview", "1 hour", "10 hour", "loop"
    ]

    def score_candidate(self, entry: Dict, metadata: Dict) -> int:
        title = (entry.get("title") or "").lower()
        uploader = (entry.get("uploader") or "").lower()
        channel = (entry.get("channel") or "").lower()
        duration = entry.get("duration") or 0
        
        target_name = (metadata.get("name") or "").lower()
        artists = [a.lower() for a in metadata.get("artists", []) if a]
        target_duration_sec = (metadata.get("duration_ms") or 0) / 1000.0
        
        score = 50  # Base starting score
        
        # 1. YouTube Music Topic Channel (Original lossless master)
        if " - topic" in uploader or " - topic" in channel:
            if any(a in uploader or a in channel for a in artists):
                score += 120
            else:
                score += 40
                
        # 2. Official audio tags in title
        if "official audio" in title or "(audio)" in title or "[audio]" in title:
            score += 30
        elif "official music video" in title or "official video" in title:
            score += 15
            
        # 3. Artist presence check
        if any(a in uploader or a in title or a in channel for a in artists):
            score += 35
        else:
            score -= 60
            
        # 4. Duration delta matching
        if target_duration_sec > 0 and duration > 0:
            diff = abs(target_duration_sec - duration)
            if diff <= 3:
                score += 55
            elif diff <= 8:
                score += 35
            elif diff <= 15:
                score += 10
            elif diff <= 30:
                score -= 20
            elif diff <= 60:
                score -= 60
            else:
                score -= 250  # Gross mismatch (e.g. podcast or loop)
                
        # 5. Bad keywords penalty (if not explicitly in Spotify track title)
        for bad in self.BAD_KEYWORDS:
            if bad in title and bad not in target_name:
                score -= 90

        return score

    def find_best_youtube_url(self, metadata: Dict) -> str:
        artists_str = ", ".join(metadata.get("artists", []))
        song_name = metadata.get("name", "")
        
        # Primary search query
        queries = [
            f"{artists_str} - {song_name} Audio",
            f"{artists_str} - {song_name}"
        ]
        
        ydl_opts = {
            "extract_flat": True,
            "quiet": True,
            "no_warnings": True,
        }
        
        all_candidates = []
        seen_ids = set()
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            for q in queries:
                try:
                    info = ydl.extract_info(f"ytsearch5:{q}", download=False)
                    if info and "entries" in info:
                        for entry in info["entries"]:
                            v_id = entry.get("id")
                            if v_id and v_id not in seen_ids:
                                seen_ids.add(v_id)
                                all_candidates.append(entry)
                except Exception as exc:
                    logger.warning("YouTube search failed for '%s': %s", q, exc)
                if len(all_candidates) >= 5:
                    break

        if not all_candidates:
            # Fallback to direct search query if no candidates extracted
            return f"ytsearch1:{artists_str} - {song_name} Audio"

        # Score and rank all candidates
        scored_candidates = []
        for candidate in all_candidates:
            score = self.score_candidate(candidate, metadata)
            scored_candidates.append((score, candidate))

        scored_candidates.sort(key=lambda x: x[0], reverse=True)
        best_score, best_candidate = scored_candidates[0]
        
        best_id = best_candidate.get("id")
        if best_id:
            return f"https://www.youtube.com/watch?v={best_id}"

        return f"ytsearch1:{artists_str} - {song_name} Audio"
