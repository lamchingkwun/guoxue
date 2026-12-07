# DESIGN.md — 国学命理智能体（Neo-Chinese Celestial Observatory）

> Following the `awesome-design-md` 9-section architecture, `impeccable` craft discipline, and `gsap-skills` motion performance contract.

---

## 1. Visual Theme & Atmosphere

- **World Identity**: **东方天文观测殿堂（Neo-Chinese Celestial Observatory）** — a serene, high-craft synthesis of traditional Chinese celadon jade, gilt lacquer, xuan paper, and modern astronomical precision instruments.
- **Dual-Light Philosophy**:
  - **玄夜墨玉（Default Dark Mode）**: Deep emerald-obsidian cosmos with restrained teal/gold aurora waves, twinkling starlight, and cut obsidian frosted glass (`inset 0 1px 0` crystal top rim).
  - **宣纸青玉（Daylight Mode）**: Warm mineral xuan-paper canvas with flowing jade-silk & liquid-gold mist and elevated crisp paper-glass cards.
- **Surface Mode Stratification (`impeccable` Modes)**:
  - **Experience Mode** (`今日运势`、`灵感占卜`): High theatrical presence — 3D Three.js Armillary Sphere, imperial seal crack, 24K gold-foil scratch card, shaking bamboo lot cylinder, magnetic tarot arc flight.
  - **Operate Mode** (`三盘对照`、`大运行运`、`双人合盘`、`黄历择日`、`管理后台`): Precision instrument ergonomics — vernier scrubbers, fluid toggles, clear focus states, zero decorative interference with inputs or forms.
  - **Read Mode** (`全景深度报告`、`50 篇典籍知识库`、`AI 对话长文`): Generous editorial typography, structured scannability, verifiable `[1]` classic citations, and restrained motion that never disrupts reading flow.

---

## 2. Color Palette & Semantic Roles

| Token | Light Mode (`宣纸青玉`) | Dark Mode (`玄夜墨玉`) | Semantic Role |
| :--- | :--- | :--- | :--- |
| `--bg-surface` | `rgba(255, 255, 255, 0.80)` | `rgba(20, 30, 28, 0.76)` | Primary L2 glass cards & panels |
| `--bg-canvas` | `rgba(247, 246, 242, 0.62)` | `rgba(14, 21, 20, 0.62)` | Recessed L1 sub-containers & inputs |
| `--bg-sidebar` | `rgba(242, 240, 233, 0.76)` | `rgba(11, 17, 16, 0.76)` | Frosted navigation rail |
| `--jade-950` | `#0f3834` | `#e7f3f0` | Primary serif headings & emphasis |
| `--jade-900` | `#144944` | `#28867c` | Primary CTA fill & active authority |
| `--jade-700` | `#1b635c` | `#3bb0a4` | Interactive accents, links, focus ring |
| `--amber-700` / Gilt | `#936621` / `#cfa962` | `#e2b462` / `#e8d094` | Gilt metal trim, rarity badges, starlight |
| `--ink-900` | `#1c221f` | `#eceae2` | Body primary copy (`>= 7:1` contrast) |
| `--ink-700` | `#3d4743` | `#c3c8c2` | Secondary copy (`>= 4.5:1` contrast) |
| `--ink-500` | `#636e69` | `#8e9892` | Captions, metadata, timestamps |

- **Mineral Pigment Five Elements (`Wu Xing`)**: Wood `#1f7a5a / #6cd4a8`, Fire `#c44933 / #f08e7c`, Earth `#a87628 / #e6ba6b`, Metal `#786b59 / #cfc5b4`, Water `#24628f / #77bae8`.

---

## 3. Typography Rules

- **Display / Classical Serif**: `--font-serif` (`"Songti SC", "Noto Serif SC", "STSong", Georgia, serif`) — reserved for Sanctuary headlines (`28–36px`), archetypes, hexagrams, pillars, and seals.
- **UI / Reading Sans**: `--font-sans` (`"PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans SC", system-ui`) — body `14.5px`, line-height `1.65`, tabular numerals (`font-variant-numeric: tabular-nums`) on all scores, dates, degrees, and percentages.
- **Tracking**: Serif titles `0.02em–0.05em`; never compress tracking tighter than `-0.03em`.

---

## 4. Component Stylings & Interactive States

- **Magnetic & Morphing Primary CTAs (`MagneticActionBtn`)**: Layered pointer magnetic pull (outer `<= 4px`, inner label `<= 7px`), subtle curved optical bezel highlight, tactile press (`scale 0.96`), and smooth `idle -> loading -> success` morphing feedback.
- **Precision Controls (`VernierScrubber`, `FluidToggle`)**: Spring-damped motion, rubber overscroll resistance, and zero native unstyled checkboxes in primary studio controls.
- **Card Containers**: Outer radii `14–20px`; interactive buttons placed strictly outside 3D tilt/flip planes (`preserve-3d`) so hit-testing never fails.
- **Hover & Focus**: Every interactive control provides visible `:hover` feedback and `:focus-visible` `2px solid var(--jade-700)` ring; `cursor: pointer` on interactive triggers only.

---

## 5. Layout Principles

- **Above-the-Fold Hero First**: Onboarding tutorials collapse into compact topbar triggers by default; primary focal artifacts (3D Armillary Sphere + Daily Sanctuary) occupy the top viewport cleanly.
- **Flex Safety Rule**: Direct children of `display: flex; flex-direction: column` scrolling pages MUST set `flex-shrink: 0` when using `overflow: hidden` so forms and headers never collapse vertically.
- **Consistent Rhythm**: Studio padding `16–24px` desktop, `12–14px` mobile; section gaps `14–18px`.

---

## 6. Depth & Elevation System

- **L0 — Living Cosmos**: Fixed WebGL2 aurora & starfield (`z-index: 0`), pointer-events none.
- **L1 — Frosted Workspace**: Sidebar (`blur(18px)`), topbar (`blur(16px)`), content canvas (`z-index: 1`).
- **L2 — Elevated Artifact Cards**: Frosted glass (`blur(15px)`) with soft offset shadow (`--shadow-float`) + `inset 0 1px 0 rgba(255,248,224,0.11)` rim in Dark Mode. `<BorderBeam>` mounts on outer container overlay slots only (never inset inside padding).
- **L3 — Floating Modals & Command Palette (`⌘K`)**: Deep blur (`blur(22px)`), `--shadow-modal`, scrim `z-index: 95–130`.

---

## 7. Do's and Don'ts (Guardrails)

- **DO** wrap GSAP animations in `gsap.context()` and call `ctx.revert()` on `onBeforeUnmount`.
- **DO** attach `ScrollTrigger` to timelines/sections using GPU-composited properties (`transform`, `opacity`).
- **DO** release WebGL contexts (`WEBGL_lose_context`) on component unmount and keep active WebGL contexts `<= 2`.
- **DO** honor `motionLevel` (`rich / balanced / minimal`) and `prefers-reduced-motion: reduce`.
- **DON'T** place clickable buttons inside `Atropos` `preserve-3d` tilt layers or use Vue `:global([data-theme='dark']) .child` inside `<style scoped>`.
- **DON'T** render permanent foggy cursor blobs over readable text or rigid firework bursts inside inputs/canvases.
- **DON'T** manufacture fatalistic anxiety copy — reframe challenging astrological/bazi indicators into empowering CBT tactical stances + 3-minute micro-actions.

---

## 8. Responsive Behavior

- **Desktop (`>= 1024px`)**: Collapsible `248px` frosted sidebar + full-width studios + `⌘K` Command Palette.
- **Tablet (`769px–1023px`)**: Adaptive 1–2 column bento grids; right chat panel collapses cleanly.
- **Mobile (`<= 768px`, verified at `390×844`)**: Zero horizontal overflow (`scrollWidth <= viewport`), floating pill glass bottom dock (`border-radius: 999px`), `16px` input font floor (prevents iOS auto-zoom), single-line `white-space: nowrap` badges.

---

## 9. Agent Prompt Guide

When adding or modifying any surface in `frontend/src/`:
1. Classify the surface mode (`Experience`, `Operate`, or `Read`) before choosing visual intensity.
2. Reuse shared primitives (`MagneticActionBtn`, `FluidToggle`, `VernierScrubber`, `BlurText`, `MagicBentoGroup`, `SpotlightCard` with `#overlay`, `BorderBeam`, `NumberFlow`) instead of hand-coding duplicate inline styles.
3. Verify both Dark (`玄夜`) and Light (`宣纸青玉`) contrast plus Mobile `390×844` overflow before shipping.
