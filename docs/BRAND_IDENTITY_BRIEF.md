# AI Race Engineer — Identity & Brand Brief (FEAT-010)

**User-approved direction:** strict but friendly, professional/premium, **no significant departure** from deployed dark Race Control. **Option B — Precision Monogram** selected by user for FEAT-010; implementation pending, concept imagery is not yet production asset.

## Goals
- Distinctive icon recognizable at Windows 16–32 px, and full name legible in Launcher, Race Control and release graphics.
- Original mark associated with racing technology/telemetry (not an official F1/team/game logo).
- Serious engineering credibility, friendly interaction, calm rather than casino/neon/arcade.

## Selected concept — Option B / Precision Monogram

**User choice confirmed 12 December 2026:** geometric ARE monogram. ARE simultaneously abbreviates **AI Race Engineer** and reads as the English word “are”, which the user specifically liked. Use large clean white/silver angular letterforms, restrained icy-blue line accent, navy/graphite foundations; paired full wordmark “AI Race Engineer”. Aim for crisp legibility at Windows 16/32 px; small icon is standalone ARE without tiny subtitle. This is the design direction, not approval of imperfect raster concept details. No unofficial F1 team marks.

**Illustrative UI mockups are not feature commitments**: speculative radio, strategy prediction or telemetry values in concept renders must not ship merely because present in imagery. Preserve actual Race Control workflow; this selection is visual identity only.

## Rejected alternatives (archive references, not final artwork)
1. **Racing apex / telemetry trace:** abstract apex turn combined with a single clean data trace; geometry simple enough for ICO.
2. **Precision monogram ARE:** modular stylized A/R/E in a compact mechanical silhouette; zero text inside 16 px mark.
3. **Engineering marker:** minimal track/circuit reference merged with measured signal/pit-wall instrument motif, without using any copyrighted circuit map.

Do not use the words/marks of official Formula 1/F1 logo, team insignia, motorsport sponsors or copied commercial fonts as icon elements. No font files distributed.

## Visual palette chosen for prototyping (final values subject to measured accessibility and rendering)
- Primary canvas: current deep navy UI, with light surfaces and restrained blue accent already present in `app/ui/theme.py`.
- Semantic states: muted for waiting, reserved amber for warnings, red only for actual errors, green for validated success.
- Use readable Segoe UI fallback where available; define typography scale rather than dozens of inconsistent sizes.
- White-on-navy, navy-on-white and monochrome logo variants.
- Test accessibility under Windows light/dark taskbars and scaling.

## Production deliverables and gates
- Logo master as vector source, separate text wordmark, compact mark.
- SVG exports + transparent PNG previews + Windows `.ico` multi-resolution 16, 24, 32, 48, 64, 128, 256 px.
- PyInstaller resource integration for **both** Race Control and Launcher frozen EXEs, UI window icon, Desktop .lnk; ensure path survives updater.
- Copyright/licensing check, no font redistribution, stable source asset names and CI asset validation.
- Side-by-side before/after GUI screenshots; explicitly approve a direction before release.
- Test Windows Explorer, taskbar, Start and DPI scale; no invisible/white icon on dark taskbar.
- If signed frozen binary update (FEAT-001) is incomplete, the installer-less packaging strategy for new icons must be explicit, not disguised as source-only update.

Related: [FEAT-010 #30](https://github.com/OldDubcev/AI-Race-Engineer/issues/30), [FEAT-009 #29](https://github.com/OldDubcev/AI-Race-Engineer/issues/29), [FEAT-001 #23](https://github.com/OldDubcev/AI-Race-Engineer/issues/23).

**Status:** Option B approved as direction; vector master, ICO and packaged app assets not yet created, integrated or Windows-tested.
