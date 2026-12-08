import sys
import asyncio
import argparse

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

from config import DEFAULT_DEEPMIND_VOICE, NORMAL_SCROLL_SPEED_PPS, install_silent_subprocess_hook
install_silent_subprocess_hook()

from build_gittrend_reel import build_instant_gittrend_reel


def main():
    parser = argparse.ArgumentParser(description="FondPeaceRepos — Daily GitHub & Website Viral Reel Generator")
    parser.add_argument("--repo", type=str, help="GitHub repository (e.g. 'sherlock-project/sherlock') or Website URL (e.g. 'https://falconspido.com')")
    parser.add_argument("--rank", type=int, default=1, help="Trending rank to generate video for when --repo is omitted (1-5, default: 1)")
    parser.add_argument("--mode", type=str, choices=["repo", "promo"], default="repo", help="Script mode: repo or promo")
    parser.add_argument("--promo-url", type=str, default="falconspido.com", help="Promo CTA destination URL")
    parser.add_argument("--voice", type=str, default=DEFAULT_DEEPMIND_VOICE, help="DeepMind voice (default: Puck)")
    parser.add_argument("--scroll-speed", type=float, default=NORMAL_SCROLL_SPEED_PPS, help="Scroll speed px/s")
    parser.add_argument("--brand-text", type=str, default="falconspido.com", help="Branding badge text")
    parser.add_argument("--brand-style", type=str, default="dark-pill", help="Branding badge design style")
    parser.add_argument("--bg-theme", type=str, default="claude-paper", help="Reel frame surface & Claude background theme")
    parser.add_argument("--caption-style", type=str, default="hormozi-classic", help="Caption highlight style preset")
    parser.add_argument("--visual-engine", type=str, choices=["classic", "carrera3d", "cinema3d_phone", "cabinet_3d", "onetake_map", "editorial", "printfilm", "dramaclaw", "aseprite_retro", "stickman", "carousel3d", "cyber"], default="classic", help="Render engine (default: classic)")
    parser.add_argument("--script-lang", type=str, choices=["english", "hinglish"], default="english", help="Script language for Pro Motion")
    parser.add_argument("--mascot", type=str, default="auto", help="Character mascot preset (auto, sketch, pixel, zeke, bot, classic, none)")
    parser.add_argument("--fx", type=str, default="auto", help="Camera/film FX preset")
    parser.add_argument("--aspect-ratio", type=str, choices=["9:16", "1:1"], default="9:16", help="Export frame ratio (default: 9:16 Shorts)")
    parser.add_argument("--edit-density", type=str, choices=["visual_first", "balanced", "explainer"], default="visual_first", help="Text vs visual density")
    parser.add_argument("--cut-pace", type=str, choices=["rapid", "balanced", "cinema"], default="balanced", help="Scene cut rhythm")
    parser.add_argument("--no-enhance", action="store_true", help="Disable 2x sharpen & cutout isolation")
    parser.add_argument("--no-audio-fx", action="store_true", help="Disable Pro Motion SFX & ducked beat")
    parser.add_argument("--downloads", action="store_true", help="Also copy final MP4 into Windows Downloads folder")
    args = parser.parse_args()

    asyncio.run(build_instant_gittrend_reel(
        repo_target=args.repo,
        rank_target=args.rank,
        voice_name=args.voice,
        scroll_speed=args.scroll_speed,
        brand_text=args.brand_text,
        brand_style=args.brand_style,
        script_mode=args.mode,
        promo_url=args.promo_url,
        bg_theme=args.bg_theme,
        caption_style=args.caption_style,
        visual_engine=args.visual_engine,
        script_lang=args.script_lang,
        audio_fx=not args.no_audio_fx,
        mascot_mode=args.mascot,
        fx_preset=args.fx,
        aspect_ratio=args.aspect_ratio,
        edit_density=args.edit_density,
        cut_pace=args.cut_pace,
        enhance_assets=not args.no_enhance,
        sync_to_downloads=args.downloads,
    ))


if __name__ == "__main__":
    main()
