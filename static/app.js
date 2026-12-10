// FondPeace Studio — Interactive Engine v3
let currentRepo = null;
let currentTrendingList = [];
let currentTrendingSource = 'github';
let currentScriptMode = 'repo';
let activeScriptAbortController = null;
let activeScriptRequestId = 0;
let activeLookupAbortController = null;
let activeLookupRequestId = 0;
let scriptUserDirty = false;
let captionUserDirty = false;
let progressPollInterval = null;
let batchPollInterval = null;
let activeRenderOwnerTab = 'classic';
let newsPollInterval = null;
let prefsInitialized = false;
const STUDIO_PREFS_KEY = 'falconspido_studio_prefs_v1';
const DEFAULT_BRAND_CONFIG = {
  enabled: true,
  type: 'text',
  text: 'falconspido.com',
  imageUrl: '',
  x: 260, // in 720x1280 video space
  y: 6,
  scale: 1.2,
  opacity: 0.95,
  style: 'dark-pill',
  font: 'sans',
  color: '',
  preset: 'top-center'
};
let brandConfig = { ...DEFAULT_BRAND_CONFIG };
let batchQueue = []; // Array of { key, name, source_type }

const BRAND_FONT_SPECS = {
  sans: ["-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif", 800, 0.4, 'none'],
  mono: ["'Cascadia Mono', Consolas, 'Courier New', monospace", 700, 0.3, 'none'],
  caps: ["-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif", 900, 1.15, 'uppercase'],
  serif: ["Georgia, 'Times New Roman', serif", 700, 0.35, 'none']
};

const BRAND_STYLE_SPECS = {
  'dark-pill': { label: 'Classic Dark (Default)', short: 'Classic Dark', bg: 'rgba(13, 17, 23, 0.95)', border: 'rgba(255, 255, 255, 0.22)', color: '#ffffff', shadow: '0 8px 24px rgba(0,0,0,0.6)', blur: 'blur(8px)', radiusMult: 20, icon: 'dot', iconColor: '#58a6ff' },
  'verified-tick': { label: 'Verified Blue Tick', short: 'Verified ✓', bg: 'rgba(15, 23, 42, 0.96)', border: 'rgba(56, 189, 248, 0.48)', color: '#f8fafc', shadow: '0 8px 24px rgba(14,165,233,0.28)', blur: 'blur(10px)', radiusMult: 20, icon: 'verified', iconColor: '#38bdf8' },
  'web-globe': { label: 'Web Globe', short: 'Web Globe', bg: 'rgba(8, 25, 38, 0.95)', border: 'rgba(45, 212, 191, 0.48)', color: '#ecfeff', shadow: '0 8px 24px rgba(20,184,166,0.28)', blur: 'blur(10px)', radiusMult: 20, icon: 'globe', iconColor: '#2dd4bf' },
  'gold-vip': { label: 'Gold VIP Luxury', short: 'Gold VIP', bg: 'linear-gradient(135deg, rgba(28, 22, 12, 0.96), rgba(45, 34, 14, 0.96))', border: 'rgba(251, 191, 36, 0.68)', color: '#fde68a', shadow: '0 8px 24px rgba(245,158,11,0.3)', blur: 'blur(10px)', radiusMult: 20, icon: 'sparkle', iconColor: '#fbbf24' },
  'cyber-neon': { label: 'Cyber Neon Frame', short: 'Cyber Neon', bg: 'rgba(7, 10, 20, 0.96)', border: 'rgba(34, 211, 238, 0.85)', color: '#e0f2fe', shadow: '0 0 18px rgba(34,211,238,0.45), 0 0 28px rgba(168,85,247,0.35), 0 8px 20px rgba(0,0,0,0.6)', blur: 'blur(8px)', radiusMult: 8, icon: 'bar', iconColor: '#22d3ee' },
  'terminal-dev': { label: 'Terminal Dev Tag', short: 'Terminal >_', bg: 'rgba(13, 17, 23, 0.97)', border: 'rgba(34, 197, 94, 0.58)', color: '#dcfce7', shadow: '0 8px 22px rgba(22,163,74,0.25)', blur: 'blur(6px)', radiusMult: 6, icon: 'prompt', iconColor: '#4ade80' },
  'live-creator': { label: 'Live Creator', short: 'Live Creator', bg: 'rgba(20, 12, 18, 0.96)', border: 'rgba(244, 63, 94, 0.68)', color: '#ffffff', shadow: '0 8px 24px rgba(244,63,94,0.3)', blur: 'blur(8px)', radiusMult: 20, icon: 'dot', iconColor: '#f43f5e' },
  'frosted-glass': { label: 'Frosted Apple Glass', short: 'Frosted Glass', bg: 'rgba(255, 255, 255, 0.9)', border: 'rgba(255, 255, 255, 0.95)', color: '#0f172a', shadow: '0 8px 24px rgba(0,0,0,0.35)', blur: 'blur(14px)', radiusMult: 20, icon: 'dot', iconColor: '#4f46e5' },
  'gradient-pill': { label: 'Indigo Gradient', short: 'Indigo Neon', bg: 'linear-gradient(135deg, rgba(79, 70, 229, 0.96), rgba(168, 85, 247, 0.96))', border: 'rgba(255, 255, 255, 0.36)', color: '#ffffff', shadow: '0 8px 24px rgba(79,70,229,0.5)', blur: 'blur(8px)', radiusMult: 20, icon: 'dot', iconColor: '#38bdf8' },
  'minimal-text': { label: 'Minimal Watermark', short: 'Minimal', bg: 'transparent', border: 'transparent', color: '#ffffff', shadow: 'none', blur: 'none', radiusMult: 4, icon: 'none', iconColor: '#ffffff', textShadow: '0 2px 12px rgba(0,0,0,0.9), 0 0 4px rgba(0,0,0,0.95)' }
};

// DOM Elements
const trendingContainer = document.getElementById('trending-list-container');
const btnRefreshTrending = document.getElementById('btn-refresh-trending');
const customRepoInput = document.getElementById('custom-repo-input');
const btnLoadCustom = document.getElementById('btn-load-custom');

// Preview Elements
const previewTabName = document.getElementById('preview-tab-name');
const previewAddressUrl = document.getElementById('preview-address-url');
const previewRepoTitle = document.getElementById('preview-repo-title');
const previewBrandElement = document.getElementById('preview-brand-element');
const previewBrandText = document.getElementById('preview-brand-text');
const draggableBranding = document.getElementById('draggable-branding');
const posReadout = document.getElementById('pos-readout');
const canvasStage = document.getElementById('canvas-stage');

// Settings Elements
const selectVoice = document.getElementById('select-voice');
const selectEmotion = document.getElementById('select-emotion');
const scrollSlider = document.getElementById('scroll-slider');
const scrollVal = document.getElementById('scroll-val');
const brandEnabledCheck = document.getElementById('brand-enabled-check');
const brandTextInput = document.getElementById('brand-text-input');
const logoFileInput = document.getElementById('logo-file-input');
const brandScaleSlider = document.getElementById('brand-scale-slider');
const brandScaleVal = document.getElementById('brand-scale-val');
const brandOpacitySlider = document.getElementById('brand-opacity-slider');
const brandOpacityVal = document.getElementById('brand-opacity-val');
const brandDesignGallery = document.getElementById('brand-design-gallery');
const brandActiveDesignLabel = document.getElementById('brand-active-design-label');
const brandFontSelect = document.getElementById('brand-font-select');
const brandColorPicker = document.getElementById('brand-color-picker');
const logoModeRow = document.getElementById('logo-mode-row');
const btnLogoOnly = document.getElementById('btn-logo-only');
const btnLogoText = document.getElementById('btn-logo-text');
const btnClearLogo = document.getElementById('btn-clear-logo');
const canvasCenterGuide = document.getElementById('canvas-center-guide');

// Script Mode & Caption
const modeBtnRepo = document.getElementById('mode-btn-repo');
const modeBtnPromo = document.getElementById('mode-btn-promo');
const promoUrlRow = document.getElementById('promo-url-row');
const promoUrlInput = document.getElementById('promo-url-input');
const btnRegenScript = document.getElementById('btn-regen-script');
const scriptTextarea = document.getElementById('script-textarea');
const captionTextarea = document.getElementById('caption-textarea');
const scriptWordCount = document.getElementById('script-word-count');
const btnCopyCaption = document.getElementById('btn-copy-caption');

// Render & Progress
const btnRender = document.getElementById('btn-render-reel');
const progressCard = document.getElementById('render-progress-card');
const progressBarFill = document.getElementById('progress-bar-fill');
const progressPctText = document.getElementById('progress-pct-text');
const progressDetailText = document.getElementById('progress-detail-text');
const progressStepText = document.getElementById('progress-step-text');
const videoOutputBox = document.getElementById('video-output-box');
const finalVideoPlayer = document.getElementById('final-video-player');
const btnDownloadVideo = document.getElementById('btn-download-video');
const syncDownloadsCheck = document.getElementById('sync-downloads-check');
const btnResetBrandDefaults = document.getElementById('btn-reset-brand-defaults');
const batchQueueCount = document.getElementById('batch-queue-count');
const batchStatusList = document.getElementById('batch-status-list');
const btnBatchTop3 = document.getElementById('btn-batch-top3');
const btnBatchClear = document.getElementById('btn-batch-clear');
const btnBatchRender = document.getElementById('btn-batch-render');
const btnBatchCancel = document.getElementById('btn-batch-cancel');
const selectBgTheme = document.getElementById('select-bg-theme');
const selectCaptionStyle = document.getElementById('select-caption-style');
const captionDesignGallery = document.getElementById('caption-design-gallery');
const captionActiveDesignLabel = document.getElementById('caption-active-design-label');
const btnResetCaptionDefault = document.getElementById('btn-reset-caption-default');
const previewCaptionBox = document.getElementById('preview-caption-box');
const previewCaptionHl = document.getElementById('preview-caption-hl');
const btnBatchPasteToggle = document.getElementById('btn-batch-paste-toggle');
const batchPasteBox = document.getElementById('batch-paste-box');
const batchPasteInput = document.getElementById('batch-paste-input');
const btnBatchPasteAdd = document.getElementById('btn-batch-paste-add');
// [PRO_MOTION_HOOK]
const selectVisualEngine = document.getElementById('select-visual-engine');
const selectScriptLang = document.getElementById('select-script-lang');
const audioFxCheck = document.getElementById('audio-fx-check');
const selectMascotMode = document.getElementById('select-mascot-mode');
const selectFxPreset = document.getElementById('select-fx-preset');

const STAGE_BG_SPECS = {
  'claude-paper': 'radial-gradient(circle at 50% 24%, #FFFDF8 0%, #F5F0E5 58%, #EAE1CF 100%)',
  'studio-walnut': 'radial-gradient(circle at 50% 30%, #4A3020 0%, #2C1A10 56%, #140B06 100%)',
  'pastel-aurora': 'linear-gradient(135deg, #a1c4fd 0%, #c2e9fb 25%, #fbc2eb 70%, #fad0c4 100%)',
  'midnight-oled': 'radial-gradient(circle at 30% 20%, #1e293b 0%, #090d16 55%, #020617 100%)',
  'cyber-purple': 'linear-gradient(135deg, #0f172a 0%, #312e81 45%, #581c87 80%, #0f172a 100%)',
  'sunset-fire': 'linear-gradient(135deg, #f97316 0%, #ef4444 45%, #ec4899 85%, #8b5cf6 100%)',
  'emerald-tech': 'linear-gradient(135deg, #064e3b 0%, #0f766e 45%, #0284c7 85%, #0f172a 100%)'
};

const CAPTION_PREVIEW_SPECS = {
  'hormozi-classic': {
    label: 'Hormozi Classic (Default)',
    short: 'Hormozi Yellow',
    bg: 'rgba(15, 15, 15, 0.94)',
    border: '1px solid rgba(255, 255, 255, 0.15)',
    borderRadius: '6px',
    padding: '4px 11px',
    shadow: '0 6px 18px rgba(0, 0, 0, 0.65)',
    backdropFilter: 'none',
    fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
    fontSize: '13px',
    fontWeight: '900',
    fontStyle: 'normal',
    letterSpacing: '0.5px',
    textTransform: 'uppercase',
    color: '#ffffff',
    textShadow: 'none',
    hlColor: '#ffe600',
    hlStyle: 'color: #ffe600; background: transparent; padding: 0; border-radius: 0; border-bottom: none; box-shadow: none; text-shadow: none;',
    miniHlStyle: 'color: #ffe600;'
  },
  'capcut-yellow-block': {
    label: 'CapCut Yellow Block',
    short: 'CapCut Highlighter',
    bg: 'transparent',
    border: 'none',
    borderRadius: '0px',
    padding: '4px 8px',
    shadow: 'none',
    backdropFilter: 'none',
    fontFamily: "'Arial Black', 'Segoe UI Black', Impact, sans-serif",
    fontSize: '13.5px',
    fontWeight: '900',
    fontStyle: 'normal',
    letterSpacing: '0.45px',
    textTransform: 'uppercase',
    color: '#ffffff',
    textShadow: '0 2px 5px rgba(0,0,0,0.98), -1px -1px 0 #000, 1px -1px 0 #000, -1px 1px 0 #000, 1px 1px 0 #000',
    hlColor: '#090d16',
    hlStyle: 'color: #090d16; background: #ffe600; border-radius: 4px; padding: 1px 5px; text-shadow: none; box-shadow: 0 2px 8px rgba(255,230,0,0.5); border-bottom: none;',
    miniHlStyle: 'color: #090d16; background: #ffe600; border-radius: 3px; padding: 0 4px; text-shadow: none;'
  },
  'capcut-green-slam': {
    label: 'Iman Green Slam',
    short: 'Green Slam',
    bg: 'rgba(9, 13, 22, 0.92)',
    border: '1px solid rgba(52, 211, 153, 0.55)',
    borderRadius: '7px',
    padding: '4px 11px',
    shadow: '0 6px 16px rgba(0, 0, 0, 0.72), 0 0 10px rgba(16, 185, 129, 0.25)',
    backdropFilter: 'none',
    fontFamily: "'Bahnschrift', 'Arial Black', 'Segoe UI', sans-serif",
    fontSize: '13.5px',
    fontWeight: '900',
    fontStyle: 'normal',
    letterSpacing: '0.6px',
    textTransform: 'uppercase',
    color: '#f8fafc',
    textShadow: '0 1px 4px rgba(0,0,0,0.9)',
    hlColor: '#22ff88',
    hlStyle: 'color: #22ff88; background: transparent; padding: 0; border-radius: 0; border-bottom: none; box-shadow: none; text-shadow: 0 0 10px rgba(34,255,136,0.6), 0 1px 2px rgba(0,0,0,0.95);',
    miniHlStyle: 'color: #22ff88; text-shadow: 0 0 8px rgba(34,255,136,0.55);'
  },
  'neon-cyan': {
    label: 'Neon Cyan Glow',
    short: 'Neon Cyan',
    bg: 'rgba(7, 12, 24, 0.94)',
    border: '1px solid rgba(56, 189, 248, 0.55)',
    borderRadius: '6px',
    padding: '4px 11px',
    shadow: '0 0 14px rgba(56, 189, 248, 0.35), 0 8px 20px rgba(0, 0, 0, 0.7)',
    backdropFilter: 'none',
    fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
    fontSize: '13px',
    fontWeight: '900',
    fontStyle: 'normal',
    letterSpacing: '0.5px',
    textTransform: 'uppercase',
    color: '#f8fafc',
    textShadow: 'none',
    hlColor: '#38bdf8',
    hlStyle: 'color: #38bdf8; background: transparent; padding: 0; border-radius: 0; border-bottom: none; box-shadow: none; text-shadow: 0 0 8px rgba(56,189,248,0.65);',
    miniHlStyle: 'color: #38bdf8;'
  },
  'minimal-stroke': {
    label: 'CapCut Clean Stroke',
    short: 'Clean Stroke',
    bg: 'transparent',
    border: 'none',
    borderRadius: '0px',
    padding: '3px 7px',
    shadow: 'none',
    backdropFilter: 'none',
    fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
    fontSize: '14px',
    fontWeight: '900',
    fontStyle: 'normal',
    letterSpacing: '0.55px',
    textTransform: 'uppercase',
    color: '#ffffff',
    textShadow: '0 2px 6px rgba(0,0,0,0.98), -1px -1px 0 #000, 1px -1px 0 #000, -1px 1px 0 #000, 1px 1px 0 #000',
    hlColor: '#ffe600',
    hlStyle: 'color: #ffe600; background: transparent; padding: 0; border-radius: 0; border-bottom: none; box-shadow: none; text-shadow: 0 2px 6px rgba(0,0,0,0.98), -1px -1px 0 #000, 1px -1px 0 #000, -1px 1px 0 #000, 1px 1px 0 #000;',
    miniHlStyle: 'color: #ffe600;'
  },
  'clean-white': {
    label: 'Apple Clean Pill',
    short: 'Clean White Pill',
    bg: 'rgba(255, 255, 255, 0.96)',
    border: '1px solid rgba(15, 23, 42, 0.15)',
    borderRadius: '6px',
    padding: '4px 11px',
    shadow: '0 6px 18px rgba(0, 0, 0, 0.45)',
    backdropFilter: 'none',
    fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
    fontSize: '13px',
    fontWeight: '900',
    fontStyle: 'normal',
    letterSpacing: '0.5px',
    textTransform: 'uppercase',
    color: '#0f172a',
    textShadow: 'none',
    hlColor: '#4f46e5',
    hlStyle: 'color: #4f46e5; background: transparent; padding: 0; border-radius: 0; border-bottom: none; box-shadow: none; text-shadow: none;',
    miniHlStyle: 'color: #4f46e5;'
  },
  'capcut-bold-italic': {
    label: 'Velocity Bold Italic',
    short: 'Bold Italic',
    bg: 'transparent',
    border: 'none',
    borderRadius: '0px',
    padding: '4px 8px',
    shadow: 'none',
    backdropFilter: 'none',
    fontFamily: "'Segoe UI Black Italic', 'Arial Black', Impact, sans-serif",
    fontSize: '14px',
    fontWeight: '900',
    fontStyle: 'italic',
    letterSpacing: '0.4px',
    textTransform: 'uppercase',
    color: '#ffffff',
    textShadow: '2px 2px 0 #000, -1px -1px 0 #000, 1px -1px 0 #000, -1px 1px 0 #000, 0 3px 8px rgba(0,0,0,0.95)',
    hlColor: '#ffbe0b',
    hlStyle: 'color: #ffbe0b; background: transparent; padding: 0; border-radius: 0; border-bottom: none; box-shadow: none; text-shadow: 2px 2px 0 #000, 0 0 8px rgba(255,190,11,0.5);',
    miniHlStyle: 'color: #ffbe0b;'
  },
  'capcut-comic-pop': {
    label: 'Comic Pop 3D',
    short: 'Comic 3D',
    bg: '#18181b',
    border: '1.5px solid #facc15',
    borderRadius: '7px',
    padding: '4px 11px',
    shadow: '0 3px 0 #000000, 0 6px 14px rgba(0,0,0,0.65)',
    backdropFilter: 'none',
    fontFamily: "'Comic Sans MS', 'Bahnschrift', 'Arial Black', sans-serif",
    fontSize: '12.5px',
    fontWeight: '900',
    fontStyle: 'normal',
    letterSpacing: '0.4px',
    textTransform: 'uppercase',
    color: '#fafafa',
    textShadow: '0 1px 0 #000000',
    hlColor: '#ff4d8d',
    hlStyle: 'color: #ff4d8d; background: transparent; padding: 0; border-radius: 0; border-bottom: none; box-shadow: none; text-shadow: 0 1px 0 #000, 0 0 8px rgba(255,77,141,0.45);',
    miniHlStyle: 'color: #ff4d8d;'
  },
  'capcut-pastel-glass': {
    label: 'Pastel Frosted Glass',
    short: 'Frosted Glass',
    bg: 'rgba(15, 23, 42, 0.62)',
    border: '1px solid rgba(255, 255, 255, 0.28)',
    borderRadius: '9px',
    padding: '4px 12px',
    shadow: '0 5px 15px rgba(0, 0, 0, 0.45)',
    backdropFilter: 'blur(10px)',
    fontFamily: "'Bahnschrift', 'Segoe UI', Roboto, sans-serif",
    fontSize: '12.5px',
    fontWeight: '800',
    fontStyle: 'normal',
    letterSpacing: '0.3px',
    textTransform: 'none',
    color: '#f1f5f9',
    textShadow: 'none',
    hlColor: '#5eead4',
    hlStyle: 'color: #5eead4; background: transparent; padding: 0; border-radius: 0; border-bottom: none; box-shadow: none; text-shadow: 0 0 8px rgba(94,234,212,0.5);',
    miniHlStyle: 'color: #5eead4;'
  },
  'capcut-cyber-terminal': {
    label: 'Cyberpunk Terminal',
    short: 'Cyber Terminal',
    bg: 'rgba(5, 11, 16, 0.94)',
    border: '1px solid rgba(34, 197, 94, 0.72)',
    borderRadius: '5px',
    padding: '4px 10px',
    shadow: '0 0 12px rgba(34, 197, 94, 0.28), 0 6px 16px rgba(0, 0, 0, 0.78)',
    backdropFilter: 'none',
    fontFamily: "'Cascadia Mono', Consolas, 'Courier New', monospace",
    fontSize: '12px',
    fontWeight: '800',
    fontStyle: 'normal',
    letterSpacing: '0.35px',
    textTransform: 'uppercase',
    color: '#e2e8f0',
    textShadow: 'none',
    hlColor: '#86efac',
    hlStyle: 'color: #86efac; background: rgba(34, 197, 94, 0.22); border-bottom: 2px solid #4ade80; border-radius: 3px; padding: 0 4px; box-shadow: none; text-shadow: none;',
    miniHlStyle: 'color: #86efac; background: rgba(34, 197, 94, 0.22); border-bottom: 1.5px solid #4ade80; border-radius: 2px; padding: 0 3px;'
  }
};

const ENGINE_BADGE_LABELS = {
  classic: '🖥️ CLASSIC DEFAULT',
  carrera3d: '✨ 3D TACTILE DESK',
  cinema3d_phone: '📱 3D PHONE STAGE',
  cabinet_3d: '🏢 3D GLASS TOWER',
  onetake_map: '🗺️ ONETAKE TRANSIT MAP',
  printfilm: '🎞️ 35MM PRINTFILM',
  dramaclaw: '🎭 MANGA DRAMACLAW',
  aseprite_retro: '🕹️ PIXEL CRT OS',
  editorial: '📜 CLAUDE EDITORIAL',
  stickman: '✏️ WHITEBOARD',
  carousel3d: '🧊 IVORY 3D STAGE',
  cyber: '🖤 CYBER DARK'
};

const VALID_ENGINES = [
  'classic', 'carrera3d', 'cinema3d_phone', 'cabinet_3d', 'onetake_map', 'printfilm',
  'dramaclaw', 'aseprite_retro', 'editorial', 'cyber', 'carousel3d', 'stickman'
];

const ENGINE_DESCRIPTIONS = {
  classic: 'Safe untouched Classic Live Browser scrolling + CapCut captions.',
  carrera3d: 'Three.js 3D Tactile Desk, Open Laptop Screen, 2K Summary Index Card & Holographic Stickers.',
  cinema3d_phone: 'Three.js Floating 3D Titanium Smartphone + 6 Orbiting Frosted Bento Slabs + Live App/Repo Screen.',
  cabinet_3d: 'Ground-Up 3D Architectural Glass Tower + 2026 UI/UX Craft bays, golden beam trace & plaza reflection (18 UI/UX Repos or any Repo/Site).',
  onetake_map: 'OneTake Continuous Camera Fly-Through across Illustrated City Transit Map + 6 Live Animated Widgets + Serif Index Finale.',
  printfilm: '35mm Perforated Filmstrip Sprockets + Swiss Crimson Broadsheet + Takram Gauges.',
  dramaclaw: 'Bold Comic/Manga Panel Gutters + Dual Expressive Actors + Halftone Speed-Lines.',
  aseprite_retro: '10fps Aseprite Pixel Hero + Retro CRT Terminal + Phosphor Scanlines.',
  editorial: 'Warm Claude Paper Typographic Editorial Motion + Smooth Bento Reveals.',
  stickman: 'Interactive Whiteboard Sketch Story + Hand-Drawn Actor + Sticky Notes.',
  carousel3d: 'Ivory Perspective 3D Cuboid Stage + Crisp Card Deck Transitions.',
  cyber: 'Obsidian Dark Neon Tech Bento + High-Contrast Glowing Stats.'
};

function syncTopModeAndBgPills() {
  const curEng = selectVisualEngine ? selectVisualEngine.value : 'classic';
  const curBg = selectBgTheme ? selectBgTheme.value : 'claude-paper';
  document.querySelectorAll('.top-mode-pill[data-engine]').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.engine === curEng);
  });
  document.querySelectorAll('.top-bg-pill[data-bg]').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.bg === curBg);
  });
  const engBadge = document.getElementById('preview-engine-badge');
  if (engBadge) {
    engBadge.textContent = ENGINE_BADGE_LABELS[curEng] || '🖥️ CLASSIC DEFAULT';
    engBadge.style.background = (curEng === 'carrera3d' || curEng === 'onetake_map')
      ? 'linear-gradient(135deg, rgba(217,98,54,0.95), rgba(234,88,12,0.95))'
      : (curEng === 'cabinet_3d'
        ? 'linear-gradient(135deg, rgba(146,64,14,0.96), rgba(217,119,6,0.94))'
        : 'rgba(15, 23, 42, 0.85)');
  }
  const cPrev = document.getElementById('classic-engine-preview');
  const mockInner = document.querySelector('#canvas-stage .mockup-inner');
  if (cPrev) {
    if (curEng === 'classic') {
      cPrev.style.display = 'none';
      cPrev.innerHTML = '';
      if (mockInner) mockInner.style.display = '';
    } else {
      const cardStage = document.querySelector(`.pro-format-card[data-engine="${curEng}"] .pro-mini-stage`);
      if (cardStage) {
        cPrev.innerHTML = cardStage.outerHTML;
        cPrev.style.display = 'flex';
        if (mockInner) mockInner.style.display = 'none';
      }
    }
  }
}

function renderStageThemePreview() {
  const bgKey = selectBgTheme ? selectBgTheme.value : 'claude-paper';
  const rawCapKey = selectCaptionStyle ? selectCaptionStyle.value : 'hormozi-classic';
  const capKey = CAPTION_PREVIEW_SPECS[rawCapKey] ? rawCapKey : 'hormozi-classic';
  const cSpec = CAPTION_PREVIEW_SPECS[capKey];

  if (canvasStage) {
    canvasStage.style.background = STAGE_BG_SPECS[bgKey] || STAGE_BG_SPECS['claude-paper'];
  }
  if (previewCaptionBox) {
    previewCaptionBox.style.background = cSpec.bg;
    previewCaptionBox.style.border = cSpec.border;
    previewCaptionBox.style.borderRadius = cSpec.borderRadius;
    previewCaptionBox.style.padding = cSpec.padding;
    previewCaptionBox.style.boxShadow = cSpec.shadow;
    previewCaptionBox.style.backdropFilter = cSpec.backdropFilter || 'none';
    previewCaptionBox.style.webkitBackdropFilter = cSpec.backdropFilter || 'none';
    previewCaptionBox.style.fontFamily = cSpec.fontFamily;
    previewCaptionBox.style.fontSize = cSpec.fontSize;
    previewCaptionBox.style.fontWeight = cSpec.fontWeight;
    previewCaptionBox.style.fontStyle = cSpec.fontStyle;
    previewCaptionBox.style.letterSpacing = cSpec.letterSpacing;
    previewCaptionBox.style.textTransform = cSpec.textTransform;
    previewCaptionBox.style.color = cSpec.color;
    previewCaptionBox.style.textShadow = cSpec.textShadow;
  }
  if (previewCaptionHl) {
    previewCaptionHl.style.cssText = cSpec.hlStyle || `color: ${cSpec.hlColor};`;
  }
  if (captionActiveDesignLabel) {
    captionActiveDesignLabel.textContent = cSpec.label;
  }
  document.querySelectorAll('.caption-design-card').forEach(card => {
    card.classList.toggle('active', card.dataset.captionKey === capKey);
  });
  syncTopModeAndBgPills();
}

function renderCaptionDesignGallery() {
  if (!captionDesignGallery) return;
  captionDesignGallery.innerHTML = '';
  const activeKey = (selectCaptionStyle && CAPTION_PREVIEW_SPECS[selectCaptionStyle.value])
    ? selectCaptionStyle.value
    : 'hormozi-classic';

  Object.entries(CAPTION_PREVIEW_SPECS).forEach(([key, spec]) => {
    const card = document.createElement('div');
    card.className = `caption-design-card ${activeKey === key ? 'active' : ''}`;
    card.dataset.captionKey = key;

    const sample = document.createElement('div');
    sample.className = 'caption-design-sample';
    sample.style.cssText = `background:${spec.bg}; border:${spec.border}; border-radius:${spec.borderRadius}; padding:3px 7px; box-shadow:${spec.shadow}; backdrop-filter:${spec.backdropFilter || 'none'}; font-family:${spec.fontFamily}; font-size:10.5px; font-weight:${spec.fontWeight}; font-style:${spec.fontStyle}; letter-spacing:0.35px; text-transform:${spec.textTransform}; color:${spec.color}; text-shadow:${spec.textShadow};`;
    sample.innerHTML = `YOUR <span style="${spec.miniHlStyle || `color:${spec.hlColor};`}">AI</span>`;

    const nameEl = document.createElement('span');
    nameEl.className = 'caption-design-name';
    nameEl.textContent = spec.short;

    card.appendChild(sample);
    card.appendChild(nameEl);

    card.addEventListener('click', () => {
      if (selectCaptionStyle) selectCaptionStyle.value = key;
      renderStageThemePreview();
      saveStudioPrefs();
    });

    captionDesignGallery.appendChild(card);
  });
}

function _derivePreviewCtaKeyword(captionText, targetShort) {
  const txt = String(captionText || '');
  const m = txt.match(/comment\s+["']?([A-Za-z0-9_-]{2,18})["']?/i);
  const stopWords = new Set([
    'below', 'now', 'here', 'for', 'the', 'this', 'that', 'with', 'your', 'and', 'get', 'in',
    'a', 'an', 'my', 'our', 'how', 'why', 'what', 'when', 'new', 'meet', 'free', 'best', 'top',
    'using', 'ultimate', 'complete', 'guide', 'handbook', 'intro', 'live', 'web'
  ]);
  if (m && m[1] && !stopWords.has(m[1].toLowerCase())) {
    return m[1].toUpperCase();
  }
  const tail = String(targetShort || '').replace(/\/+$/, '').split('/').pop() || '';
  const words = tail.replace(/[^A-Za-z0-9]+/g, ' ').trim().split(/\s+/);
  const chosen = words.find(w => w.length >= 2 && w.length <= 14 && !stopWords.has(w.toLowerCase()));
  return chosen ? chosen.toUpperCase() : 'LINK';
}

function updatePreviewChromeBar() {
  if (!currentRepo) return;
  const isWeb = currentRepo.source_type === 'website';
  const rawShort = isWeb ? (currentRepo.title || currentRepo.name) : currentRepo.name.split('/').pop();
  const tail = String(rawShort || 'Trending Tool').replace(/\/+$/, '');
  const cleanShort = (tail.includes('/') && !tail.split('/')[0].includes(' ')) ? tail.split('/').pop() : tail;
  const brandDomain = String((brandConfig && brandConfig.text) || 'falconspido.com')
    .replace(/^https?:\/\//i, '')
    .replace(/\/+$/, '')
    .trim() || 'falconspido.com';
  const ctaWord = _derivePreviewCtaKeyword(captionTextarea ? captionTextarea.value : '', cleanShort);

  if (previewTabName) {
    previewTabName.innerText = cleanShort.trim().slice(0, 34);
  }
  if (previewAddressUrl) {
    previewAddressUrl.innerText = `🔒 Comment "${ctaWord}" for link · ${brandDomain}`;
  }
  const subtabsEl = document.getElementById('preview-subtabs');
  if (subtabsEl) {
    subtabsEl.style.display = isWeb ? 'none' : 'flex';
    if (!isWeb) {
      const spans = subtabsEl.querySelectorAll('span');
      const labels = ['README', 'Contributing', 'License'];
      spans.forEach((sp, idx) => {
        if (labels[idx]) sp.innerText = labels[idx];
      });
    }
  }
}

// 1. Initialize
document.addEventListener('DOMContentLoaded', () => {
  loadStudioPrefs();
  prefsInitialized = true;
  renderCaptionDesignGallery();
  renderStageThemePreview();
  renderBrandDesignGallery();
  initDraggableBranding();
  renderBatchQueueUi();
  loadTrendingRepos();
  loadRecentVideos();
  updateTtsHeaderStatus();
  setInterval(updateTtsHeaderStatus, 25000);
  setupEventListeners();
  applyHashRoute();
  window.addEventListener('hashchange', applyHashRoute);
  window.addEventListener('resize', () => {
    if (canvasStage && canvasStage.clientWidth > 0) {
      renderBrandingPreview();
    }
  });
});

async function updateTtsHeaderStatus() {
  const statusPill = document.getElementById('api-status-pill');
  const statusText = document.getElementById('api-status-text');
  if (!statusPill || !statusText) return;

  try {
    const res = await fetch(`/api/status?t=${Date.now()}`, { cache: 'no-store' });
    if (!res.ok) return;
    const data = await parseApiJson(res);
    const tts = data.tts_status;
    if (!tts) return;

    statusText.innerText = tts.summary || "DeepMind TTS Ready";
    statusPill.setAttribute('title', tts.tooltip || "");

    const pulseDot = statusPill.querySelector('.pulse-dot');
    if (pulseDot) {
      if (tts.all_exhausted) {
        pulseDot.style.background = '#f59e0b';
        pulseDot.style.boxShadow = '0 0 10px #f59e0b';
      } else {
        pulseDot.style.background = 'var(--accent-green, #10b981)';
        pulseDot.style.boxShadow = '0 0 10px var(--accent-green, #10b981)';
      }
    }
  } catch (err) {
    console.debug("TTS status update error:", err);
  }
}

function getTargetKey(item) {
  if (!item) return '';
  return (item.source_type === 'website' && item.url) ? item.url : item.name;
}

function safePlayVideo(videoEl) {
  if (!videoEl || typeof videoEl.play !== 'function') return;
  try {
    const p = videoEl.play();
    if (p && typeof p.catch === 'function') p.catch(() => { });
  } catch (e) { }
}

function showOutputVideo(videoUrl, filename, ownerTab = activeRenderOwnerTab) {
  const targetTab = (ownerTab === 'pro-studio') ? 'pro-studio' : 'classic';
  if (targetTab === 'classic') {
    if (finalVideoPlayer) {
      finalVideoPlayer.src = videoUrl;
      safePlayVideo(finalVideoPlayer);
    }
    if (btnDownloadVideo) {
      btnDownloadVideo.href = videoUrl;
      btnDownloadVideo.setAttribute('download', filename);
    }
    if (videoOutputBox) {
      videoOutputBox.style.display = "flex";
    }
    if (centerVideoPlayer && btnToggleCenterVideo) {
      centerVideoPlayer.src = videoUrl;
      centerVideoPlayer.style.display = 'block';
      safePlayVideo(centerVideoPlayer);
      btnToggleCenterVideo.style.display = 'inline-block';
      btnToggleCenterVideo.innerText = '📱 Edit Template';
    }
    return;
  }

  // Strictly isolated Pro 3D & Formats preview
  const proVidBox = document.getElementById('pro-video-output-box');
  const proVidPlayer = document.getElementById('pro-video-player');
  const proBtnDl = document.getElementById('pro-btn-download-video');
  if (proVidPlayer) {
    proVidPlayer.src = videoUrl;
    safePlayVideo(proVidPlayer);
  }
  if (proBtnDl) {
    proBtnDl.href = videoUrl;
    proBtnDl.setAttribute('download', filename);
  }
  if (proVidBox) {
    proVidBox.style.display = 'flex';
  }
}

async function parseApiJson(res) {
  let data = null;
  try {
    data = await res.json();
  } catch (e) {
    data = null;
  }
  if (!res.ok) {
    const msg = (data && (data.detail || data.message)) || `HTTP ${res.status}`;
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return data || {};
}

function escapeHtml(val) {
  return String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

async function safeCopyText(text) {
  if (!text) return false;
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (e) { }
  try {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(ta);
    return ok;
  } catch (e) {
    return false;
  }
}

function saveStudioPrefs() {
  if (!prefsInitialized) return;
  try {
    const payload = {
      brandConfig: { ...brandConfig },
      voice: selectVoice ? selectVoice.value : 'Puck',
      emotion: selectEmotion ? selectEmotion.value : 'high-energy viral storytelling',
      scrollSpeed: scrollSlider ? scrollSlider.value : '28',
      promoUrl: promoUrlInput ? promoUrlInput.value : 'falconspido.com',
      syncDownloads: Boolean(syncDownloadsCheck && syncDownloadsCheck.checked),
      bgTheme: selectBgTheme ? selectBgTheme.value : 'claude-paper',
      captionStyle: selectCaptionStyle ? selectCaptionStyle.value : 'hormozi-classic',
      // [PRO_MOTION_HOOK]
      visualEngine: selectVisualEngine ? selectVisualEngine.value : 'classic',
      scriptLang: selectScriptLang ? selectScriptLang.value : 'english',
      audioFx: audioFxCheck ? Boolean(audioFxCheck.checked) : true,
      mascotMode: selectMascotMode ? selectMascotMode.value : 'auto',
      fxPreset: selectFxPreset ? selectFxPreset.value : 'auto',
      aspectRatio: (document.getElementById('pro-select-aspect-ratio') || {}).value || '9:16',
      cutPace: (document.getElementById('pro-select-cut-pace') || {}).value || 'balanced',
      enhanceAssets: Boolean((document.getElementById('pro-enhance-assets-check') || { checked: true }).checked)
    };
    localStorage.setItem(STUDIO_PREFS_KEY, JSON.stringify(payload));
  } catch (e) { }
}

function syncBrandControlsToState() {
  if (brandEnabledCheck) brandEnabledCheck.checked = Boolean(brandConfig.enabled);
  if (brandTextInput) brandTextInput.value = brandConfig.text || 'falconspido.com';
  if (brandScaleSlider) brandScaleSlider.value = String(brandConfig.scale || 1.2);
  if (brandScaleVal) brandScaleVal.innerText = `${Number(brandConfig.scale || 1.2).toFixed(2)}x`;
  if (brandOpacitySlider) brandOpacitySlider.value = String(brandConfig.opacity ?? 0.95);
  if (brandOpacityVal) brandOpacityVal.innerText = `${Math.round((brandConfig.opacity ?? 0.95) * 100)}%`;
  if (brandFontSelect) brandFontSelect.value = brandConfig.font || 'sans';
  if (brandColorPicker && /^#[0-9a-f]{6}$/i.test(brandConfig.color || '')) {
    brandColorPicker.value = brandConfig.color;
  } else if (brandColorPicker) {
    brandColorPicker.value = '#ffffff';
  }
  document.querySelectorAll('#brand-color-swatches .color-chip').forEach(chip => {
    chip.classList.toggle('active', (chip.dataset.color || '') === (brandConfig.color || ''));
  });
  const spec = BRAND_STYLE_SPECS[brandConfig.style] || BRAND_STYLE_SPECS['dark-pill'];
  if (brandActiveDesignLabel) brandActiveDesignLabel.textContent = spec.label;
  document.querySelectorAll('.brand-preset-btn[data-preset]').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.preset === brandConfig.preset);
  });
  updateLogoModeUi();
}

function loadStudioPrefs() {
  try {
    const raw = localStorage.getItem(STUDIO_PREFS_KEY);
    if (!raw) {
      syncBrandControlsToState();
      return;
    }
    const saved = JSON.parse(raw);
    if (saved && saved.brandConfig && typeof saved.brandConfig === 'object') {
      brandConfig = { ...DEFAULT_BRAND_CONFIG, ...saved.brandConfig };
      if (!brandConfig.text || brandConfig.text === 'fondpeace.com') brandConfig.text = 'falconspido.com';
      if (!BRAND_STYLE_SPECS[brandConfig.style]) brandConfig.style = 'dark-pill';
      if (!BRAND_FONT_SPECS[brandConfig.font]) brandConfig.font = 'sans';
      if ((brandConfig.type === 'image' || brandConfig.type === 'logo-text') && !brandConfig.imageUrl) {
        brandConfig.type = 'text';
      }
    }
    if (selectVoice && saved.voice) selectVoice.value = saved.voice;
    if (selectEmotion && saved.emotion) selectEmotion.value = saved.emotion;
    if (scrollSlider && saved.scrollSpeed) {
      scrollSlider.value = String(saved.scrollSpeed);
      if (scrollVal) scrollVal.innerText = `${saved.scrollSpeed} px/s`;
    }
    if (promoUrlInput && typeof saved.promoUrl === 'string' && saved.promoUrl.trim()) {
      promoUrlInput.value = saved.promoUrl === 'fondpeace.com' ? 'falconspido.com' : saved.promoUrl;
    }
    if (syncDownloadsCheck && typeof saved.syncDownloads === 'boolean') {
      syncDownloadsCheck.checked = saved.syncDownloads;
    }
    if (selectBgTheme && saved.bgTheme && STAGE_BG_SPECS[saved.bgTheme]) {
      selectBgTheme.value = saved.bgTheme;
    }
    if (selectCaptionStyle && saved.captionStyle && CAPTION_PREVIEW_SPECS[saved.captionStyle]) {
      selectCaptionStyle.value = saved.captionStyle;
    }
    // [PRO_MOTION_HOOK]
    if (selectVisualEngine && saved.visualEngine && VALID_ENGINES.includes(saved.visualEngine)) {
      selectVisualEngine.value = saved.visualEngine;
    }
    if (selectScriptLang && saved.scriptLang && ['english', 'hinglish'].includes(saved.scriptLang)) {
      selectScriptLang.value = saved.scriptLang;
    }
    if (audioFxCheck && typeof saved.audioFx === 'boolean') {
      audioFxCheck.checked = saved.audioFx;
    }
    if (selectMascotMode && saved.mascotMode && ['auto', 'sketch', 'pixel', 'zeke', 'bot', 'classic', 'none'].includes(saved.mascotMode)) {
      selectMascotMode.value = saved.mascotMode;
    }
    if (selectFxPreset && saved.fxPreset && ['auto', 'studio_bloom', 'kinetic_prism', 'lemo_cinema', 'vhs_rgb', 'halftone_pop', 'light_leak', 'film_zoom', 'crt_glitch', 'clean'].includes(saved.fxPreset)) {
      selectFxPreset.value = saved.fxPreset;
    }
    const pAr = document.getElementById('pro-select-aspect-ratio');
    if (pAr && saved.aspectRatio && ['9:16', '1:1'].includes(saved.aspectRatio)) pAr.value = saved.aspectRatio;
    const pPace = document.getElementById('pro-select-cut-pace');
    if (pPace && saved.cutPace && ['rapid', 'balanced', 'cinema'].includes(saved.cutPace)) pPace.value = saved.cutPace;
    const pEnh = document.getElementById('pro-enhance-assets-check');
    if (pEnh && typeof saved.enhanceAssets === 'boolean') pEnh.checked = saved.enhanceAssets;
  } catch (e) { }
  syncBrandControlsToState();
}

function resetBrandDefaults() {
  brandConfig = { ...DEFAULT_BRAND_CONFIG };
  if (logoFileInput) logoFileInput.value = '';
  syncBrandControlsToState();
  renderBrandDesignGallery();
  renderBrandingPreview();
  saveStudioPrefs();
}

function buildStudioSettingsPayload() {
  return {
    voice_name: selectVoice.value,
    emotion_style: selectEmotion.value,
    scroll_speed: parseFloat(scrollSlider.value),
    brand_enabled: brandConfig.enabled,
    brand_type: brandConfig.type,
    brand_text: brandConfig.text,
    brand_image_url: brandConfig.imageUrl,
    brand_x: brandConfig.x,
    brand_y: brandConfig.y,
    brand_scale: brandConfig.scale,
    brand_opacity: brandConfig.opacity,
    brand_style: brandConfig.style,
    brand_font: brandConfig.font,
    brand_color: brandConfig.color,
    script_mode: currentScriptMode,
    promo_url: (promoUrlInput && promoUrlInput.value.trim()) || 'falconspido.com',
    sync_to_downloads: Boolean(syncDownloadsCheck && syncDownloadsCheck.checked),
    bg_theme: selectBgTheme ? selectBgTheme.value : 'claude-paper',
    caption_style: selectCaptionStyle ? selectCaptionStyle.value : 'hormozi-classic',
    // [PRO_MOTION_HOOK]
    visual_engine: selectVisualEngine ? selectVisualEngine.value : 'classic',
    script_lang: selectScriptLang ? selectScriptLang.value : 'english',
    audio_fx: audioFxCheck ? Boolean(audioFxCheck.checked) : true,
    mascot_mode: selectMascotMode ? selectMascotMode.value : 'auto',
    fx_preset: selectFxPreset ? selectFxPreset.value : 'auto',
    aspect_ratio: (document.getElementById('pro-select-aspect-ratio') || {}).value || '9:16',
    edit_density: 'visual_first',
    cut_pace: (document.getElementById('pro-select-cut-pace') || {}).value || 'balanced',
    enhance_assets: Boolean((document.getElementById('pro-enhance-assets-check') || { checked: true }).checked)
  };
}

function setScriptMode(mode, shouldRegenerate = false) {
  currentScriptMode = mode === 'promo' ? 'promo' : 'repo';
  if (modeBtnRepo) modeBtnRepo.classList.toggle('active', currentScriptMode === 'repo');
  if (modeBtnPromo) modeBtnPromo.classList.toggle('active', currentScriptMode === 'promo');
  if (promoUrlRow) promoUrlRow.style.display = currentScriptMode === 'promo' ? 'flex' : 'none';
  if (shouldRegenerate && currentRepo) {
    fetchScriptForCurrentTarget({ forceOverwrite: true });
  }
}

function getBrandIconHtml(iconKind, color, s) {
  if (iconKind === 'none') return '';
  const sz = (14 * s).toFixed(2);
  if (iconKind === 'verified') {
    return `<svg width="${sz}" height="${sz}" viewBox="0 0 24 24" fill="${color}" style="flex-shrink:0;display:block;"><path d="M22.5 12.5c0-1.58-.875-2.95-2.148-3.6.154-.435.238-.905.238-1.4 0-2.21-1.71-3.998-3.818-3.998-.47 0-.92.084-1.336.25C14.818 2.415 13.51 1.5 12 1.5s-2.816.917-3.437 2.25c-.415-.165-.866-.25-1.336-.25-2.11 0-3.818 1.79-3.818 4 0 .494.083.964.237 1.4-1.272.65-2.147 2.018-2.147 3.6 0 1.495.782 2.798 1.942 3.486-.02.17-.032.34-.032.514 0 2.21 1.708 4 3.818 4 .47 0 .92-.086 1.335-.25.62 1.334 1.926 2.25 3.437 2.25 1.512 0 2.818-.916 3.437-2.25.415.163.865.248 1.336.248 2.11 0 3.818-1.79 3.818-4 0-.174-.012-.344-.033-.513 1.158-.687 1.943-1.99 1.943-3.484Zm-6.616-3.334-4.334 6.5a.749.749 0 0 1-1.041.208l-.115-.094-2.415-2.415a.749.749 0 1 1 1.06-1.06l1.77 1.767 3.825-5.74a.75.75 0 0 1 1.25.833Z"/></svg>`;
  }
  if (iconKind === 'globe') {
    return `<svg width="${sz}" height="${sz}" viewBox="0 0 16 16" fill="${color}" style="flex-shrink:0;display:block;"><path d="M8 0a8 8 0 1 0 0 16A8 8 0 0 0 8 0ZM1.5 8a6.5 6.5 0 0 1 4.11-6.04A11.4 11.4 0 0 0 4.35 7.25H1.54A6.5 6.5 0 0 1 1.5 8Zm.04 1.5h2.81c.18 1.98.68 3.84 1.26 5.29A6.51 6.51 0 0 1 1.54 9.5Zm4.32-1.5c.03-2.25.55-4.38 1.39-5.87.25.03.5.04.75.04s.5-.01.75-.04c.84 1.49 1.36 3.62 1.39 5.87H5.86Zm0 1.5h4.28c-.17 2.02-.69 3.83-1.45 5.13-.45.09-.93.09-1.38 0-.76-1.3-1.28-3.11-1.45-5.13Zm4.53-7.54A6.5 6.5 0 0 1 14.46 7.25h-2.81a11.4 11.4 0 0 0-1.26-5.29Zm1.26 6.79h2.81a6.51 6.51 0 0 1-4.07 5.29c.58-1.45 1.08-3.31 1.26-5.29Z"/></svg>`;
  }
  if (iconKind === 'sparkle') {
    return `<svg width="${sz}" height="${sz}" viewBox="0 0 24 24" fill="${color}" style="flex-shrink:0;display:block;"><path d="M12 2l2.6 6.8L22 11.5l-6.4 3.4L17 22l-5-4.1L7 22l1.4-7.1L2 11.5l7.4-2.7L12 2z"/></svg>`;
  }
  if (iconKind === 'bar') {
    const bw = (3.2 * s).toFixed(2);
    const bh = (14 * s).toFixed(2);
    return `<span style="display:inline-block;width:${bw}px;height:${bh}px;border-radius:2px;background:${color};box-shadow:0 0 8px ${color};flex-shrink:0;"></span>`;
  }
  if (iconKind === 'prompt') {
    const pfs = (14 * s).toFixed(2);
    return `<span style="color:${color};font-family:monospace;font-weight:900;font-size:${pfs}px;line-height:1;flex-shrink:0;">&gt;_</span>`;
  }
  const dot = (8 * s).toFixed(2);
  return `<span style="display:inline-block;width:${dot}px;height:${dot}px;border-radius:50%;background:${color};box-shadow:0 0 8px ${color};flex-shrink:0;"></span>`;
}

function renderBrandDesignGallery() {
  if (!brandDesignGallery) return;
  brandDesignGallery.innerHTML = '';
  const [fontStack, fontWt, , textTf] = BRAND_FONT_SPECS[brandConfig.font] || BRAND_FONT_SPECS.sans;
  const demoText = brandConfig.text || 'falconspido.com';
  Object.entries(BRAND_STYLE_SPECS).forEach(([key, spec]) => {
    const card = document.createElement('div');
    card.className = `brand-design-card ${brandConfig.style === key ? 'active' : ''}`;
    card.dataset.styleKey = key;

    const mini = document.createElement('div');
    mini.style.cssText = `background:${spec.bg}; border:1px solid ${spec.border}; color:${spec.color}; border-radius:${Math.min(12, spec.radiusMult * 0.6)}px; padding:3px 8px; display:inline-flex; align-items:center; gap:5px; font-family:${fontStack}; font-size:10px; font-weight:${fontWt}; line-height:1.2; text-transform:${textTf}; box-shadow:${spec.shadow}; text-shadow:${spec.textShadow || 'none'}; max-width:100%; overflow:hidden; white-space:nowrap;`;
    mini.innerHTML = getBrandIconHtml(spec.icon, spec.iconColor, 0.72);
    const labelSpan = document.createElement('span');
    labelSpan.textContent = demoText;
    mini.appendChild(labelSpan);

    const nameEl = document.createElement('span');
    nameEl.className = 'brand-design-name';
    nameEl.textContent = spec.short;

    card.appendChild(mini);
    card.appendChild(nameEl);

    card.addEventListener('click', () => {
      brandConfig.style = key;
      if (brandConfig.type === 'image') {
        brandConfig.type = brandConfig.imageUrl ? 'logo-text' : 'text';
      }
      if (brandActiveDesignLabel) brandActiveDesignLabel.textContent = spec.label;
      document.querySelectorAll('.brand-design-card').forEach(c => c.classList.toggle('active', c.dataset.styleKey === key));
      updateLogoModeUi();
      renderBrandingPreview();
    });

    brandDesignGallery.appendChild(card);
  });
}

function updateLogoModeUi() {
  if (!logoModeRow) return;
  const hasImg = Boolean(brandConfig.imageUrl);
  logoModeRow.style.display = hasImg ? 'flex' : 'none';
  if (btnLogoOnly) btnLogoOnly.classList.toggle('active', brandConfig.type === 'image');
  if (btnLogoText) btnLogoText.classList.toggle('active', brandConfig.type === 'logo-text');
}

function getCanvasScale() {
  const cw = canvasStage ? (canvasStage.clientWidth || 356) : 356;
  // Preserve exact 0.5 scale on standard 360px desktop wrapper while scaling fluidly on narrow mobile canvases
  return (cw >= 352 && cw <= 362) ? 0.5 : (cw / 720);
}

function updateBrandReadout() {
  if (posReadout) {
    posReadout.innerText = `📍 Branding: X: ${brandConfig.x}px | Y: ${brandConfig.y}px | Size: ${brandConfig.scale.toFixed(2)}x (720x1280)`;
  }
}

function snapBrandPreset(preset) {
  if (!canvasStage || !draggableBranding) return;
  const isVisible = canvasStage.clientWidth > 0;
  const cw = canvasStage.clientWidth || 356;
  const ch = canvasStage.clientHeight || 636;
  const elemRect = draggableBranding.getBoundingClientRect();
  const ew = elemRect.width || 100;
  const eh = elemRect.height || 22;
  const marginX = Math.round(10 * (cw / 356));
  const marginTop = Math.round(3 * (ch / 636));

  let newLeft = marginX;
  let newTop = marginTop;
  if (preset === 'top-center') {
    newLeft = Math.max(0, (cw - ew) / 2);
    newTop = marginTop;
  } else if (preset === 'top-left') {
    newLeft = marginX;
    newTop = marginTop;
  } else if (preset === 'top-right') {
    newLeft = Math.max(0, cw - ew - marginX);
    newTop = marginTop;
  } else if (preset === 'center-watermark') {
    newLeft = Math.max(0, (cw - ew) / 2);
    newTop = Math.max(0, (ch - eh) / 2);
  } else if (preset === 'bottom-safe') {
    newLeft = Math.max(0, (cw - ew) / 2);
    newTop = Math.min(ch - eh - 4, Math.round(490 * (ch / 636)));
  }

  draggableBranding.style.left = `${Math.round(newLeft)}px`;
  draggableBranding.style.top = `${Math.round(newTop)}px`;
  if (isVisible) {
    brandConfig.x = Math.round(newLeft * (720 / cw));
    brandConfig.y = Math.round(newTop * (1280 / ch));
  }
  brandConfig.preset = preset;

  document.querySelectorAll('.brand-preset-btn[data-preset]').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.preset === preset);
  });
  updateBrandReadout();
  if (isVisible) {
    saveStudioPrefs();
  }
}

function renderBrandingPreview() {
  if (!draggableBranding || !previewBrandElement) return;
  const s = brandConfig.scale;
  draggableBranding.style.display = brandConfig.enabled ? 'inline-flex' : 'none';
  draggableBranding.style.opacity = String(brandConfig.opacity);
  draggableBranding.style.transform = `scale(${getCanvasScale().toFixed(4)})`;
  draggableBranding.style.transformOrigin = 'top left';

  const [fontStack, fontWt, lsMult, textTf] = BRAND_FONT_SPECS[brandConfig.font] || BRAND_FONT_SPECS.sans;

  // Render exact 720x1280 master metrics scaled 0.5x via CSS transform for zero font-hinting drift
  if (brandConfig.type === 'image' && brandConfig.imageUrl) {
    const imgH = (44 * s).toFixed(2);
    const imgRad = (8 * s).toFixed(2);
    const imgBw = (1 * s).toFixed(2);
    previewBrandElement.className = '';
    previewBrandElement.style.cssText = 'background:transparent; border:none; padding:0; box-shadow:none; backdrop-filter:none;';
    previewBrandElement.innerHTML = `<img src="${brandConfig.imageUrl}" style="display:block; height:${imgH}px; border-radius:${imgRad}px; box-shadow:0 8px 24px rgba(0,0,0,0.6); object-fit:contain; border:${imgBw}px solid rgba(255,255,255,0.2);">`;
    const imgEl = previewBrandElement.querySelector('img');
    if (imgEl) {
      imgEl.addEventListener('error', () => {
        brandConfig.imageUrl = '';
        brandConfig.type = 'text';
        updateLogoModeUi();
        renderBrandingPreview();
      }, { once: true });
    }
  } else {
    const spec = BRAND_STYLE_SPECS[brandConfig.style] || BRAND_STYLE_SPECS['dark-pill'];
    const fs = (15 * s).toFixed(2);
    const py = (6 * s).toFixed(2);
    const px = (14 * s).toFixed(2);
    const rad = (spec.radiusMult * s).toFixed(2);
    const gap = (7 * s).toFixed(2);
    const bw = (1.5 * s).toFixed(2);
    const ls = (lsMult * s).toFixed(2);
    const textCol = /^#[0-9a-fA-F]{3,8}$/.test(brandConfig.color || '') ? brandConfig.color : spec.color;

    previewBrandElement.className = 'branding-pill';
    previewBrandElement.style.cssText = `background:${spec.bg}; border:${bw}px solid ${spec.border}; color:${textCol}; box-shadow:${spec.shadow}; backdrop-filter:${spec.blur}; text-shadow:${spec.textShadow || 'none'}; border-radius:${rad}px; padding:${py}px ${px}px; gap:${gap}px; font-family:${fontStack}; font-weight:${fontWt}; font-size:${fs}px; line-height:1.2; letter-spacing:${ls}px; text-transform:${textTf};`;

    if (brandConfig.type === 'logo-text' && brandConfig.imageUrl) {
      const iconH = (18 * s).toFixed(2);
      const iconRad = (4 * s).toFixed(2);
      previewBrandElement.innerHTML = `<img src="${brandConfig.imageUrl}" style="display:block;height:${iconH}px;width:auto;border-radius:${iconRad}px;object-fit:contain;flex-shrink:0;">`;
      const logoEl = previewBrandElement.querySelector('img');
      if (logoEl) {
        logoEl.addEventListener('error', () => {
          brandConfig.imageUrl = '';
          brandConfig.type = 'text';
          updateLogoModeUi();
          renderBrandingPreview();
        }, { once: true });
      }
    } else {
      previewBrandElement.innerHTML = getBrandIconHtml(spec.icon, spec.iconColor, s);
    }

    const txtEl = document.createElement('span');
    txtEl.id = 'preview-brand-text';
    txtEl.textContent = brandConfig.text || 'falconspido.com';
    previewBrandElement.appendChild(txtEl);
  }

  if (brandConfig.preset && brandConfig.preset !== 'custom') {
    snapBrandPreset(brandConfig.preset);
  } else {
    if (canvasStage && draggableBranding) {
      const cw = canvasStage.clientWidth || 356;
      const ch = canvasStage.clientHeight || 636;
      draggableBranding.style.left = `${Math.round((brandConfig.x || 0) * (cw / 720))}px`;
      draggableBranding.style.top = `${Math.round((brandConfig.y || 0) * (ch / 1280))}px`;
    }
    updateBrandReadout();
    saveStudioPrefs();
  }
}

function setupEventListeners() {
  let pasteImportTimer = null;
  btnRefreshTrending.addEventListener('click', () => loadTrendingRepos({ forceRefresh: true, source: currentTrendingSource }));

  const sourceTabsEl = document.getElementById('trending-source-tabs');
  if (sourceTabsEl) {
    sourceTabsEl.querySelectorAll('.hub-source-tab').forEach(tabBtn => {
      tabBtn.addEventListener('click', () => {
        const nextSource = tabBtn.dataset.source || 'github';
        if (nextSource === currentTrendingSource && currentTrendingList.length > 0) return;
        loadTrendingRepos({ source: nextSource });
      });
    });
  }

  if (modeBtnRepo) modeBtnRepo.addEventListener('click', () => setScriptMode('repo', true));
  if (modeBtnPromo) modeBtnPromo.addEventListener('click', () => setScriptMode('promo', true));
  if (btnRegenScript) btnRegenScript.addEventListener('click', () => {
    if (currentRepo) fetchScriptForCurrentTarget({ forceOverwrite: true });
  });
  if (promoUrlInput) promoUrlInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && currentRepo) {
      e.preventDefault();
      fetchScriptForCurrentTarget({ forceOverwrite: true });
    }
  });

  async function handleLoadCustomRepo() {
    clearTimeout(pasteImportTimer);
    pasteImportTimer = null;
    const val = customRepoInput.value.trim();
    if (!val) {
      alert("Please paste a GitHub repository URL or any Website URL (e.g. https://falconspido.com)");
      return;
    }

    if (activeLookupAbortController) {
      activeLookupAbortController.abort();
    }
    const controller = new AbortController();
    activeLookupAbortController = controller;
    const reqId = ++activeLookupRequestId;

    btnLoadCustom.disabled = true;
    btnLoadCustom.innerText = "⏳ Researching...";

    try {
      const res = await fetch('/api/lookup-repo', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url_or_name: val }),
        signal: controller.signal
      });
      const data = await parseApiJson(res);
      if (reqId !== activeLookupRequestId || controller.signal.aborted) {
        return;
      }
      if (data.success && data.repo) {
        const repo = data.repo;
        const isWeb = repo.source_type === 'website';
        repo.rank = isWeb ? "Web" : "Custom";
        const newKey = getTargetKey(repo).toLowerCase();
        const existingIdx = currentTrendingList.findIndex(r => getTargetKey(r).toLowerCase() === newKey);
        if (existingIdx !== -1) {
          currentTrendingList[existingIdx] = { ...currentTrendingList[existingIdx], ...repo };
        } else {
          currentTrendingList.unshift(repo);
        }
        renderTrendingCards(currentTrendingList);
    syncProTargetDropdown();
        const card = document.querySelector(`[data-repo-name="${CSS.escape(getTargetKey(repo))}"]`);
        if (card) {
          document.querySelectorAll('.repo-card').forEach(c => c.classList.remove('active'));
          card.classList.add('active');
          card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
        if (isWeb) {
          setScriptMode('promo', false);
          if (promoUrlInput && !promoUrlInput.value.trim() && repo.domain) {
            promoUrlInput.value = repo.domain;
          }
        }
        selectRepo(repo);
        customRepoInput.value = '';
      } else {
        alert("Failed to load target URL. Please verify the GitHub repository or website URL.");
      }
    } catch (err) {
      if (err && err.name === 'AbortError') return;
      alert("Error loading target: " + (err && err.message ? err.message : err));
    } finally {
      if (reqId === activeLookupRequestId) {
        btnLoadCustom.disabled = false;
        btnLoadCustom.innerText = "✨ Import";
      }
    }
  }

  btnLoadCustom.addEventListener('click', handleLoadCustomRepo);

  const loadUiux18CraftPack = () => {
    if (selectVisualEngine) {
      selectVisualEngine.value = 'cabinet_3d';
      syncTopModeAndBgPills();
      saveStudioPrefs();
    }
    if (customRepoInput) {
      customRepoInput.value = 'studio:uiux-18';
      handleLoadCustomRepo();
      setTimeout(() => {
        if (typeof syncProStudioFromMain === 'function') syncProStudioFromMain();
      }, 900);
    }
  };
  const btnPresetUiux18 = document.getElementById('btn-preset-uiux18');
  if (btnPresetUiux18) btnPresetUiux18.addEventListener('click', loadUiux18CraftPack);
  const proBtnPresetUiux18 = document.getElementById('pro-btn-preset-uiux18');
  if (proBtnPresetUiux18) proBtnPresetUiux18.addEventListener('click', loadUiux18CraftPack);
  customRepoInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleLoadCustomRepo();
    }
  });
  customRepoInput.addEventListener('paste', () => {
    clearTimeout(pasteImportTimer);
    pasteImportTimer = setTimeout(handleLoadCustomRepo, 120);
  });

  scrollSlider.addEventListener('input', (e) => {
    scrollVal.innerText = `${e.target.value} px/s`;
    saveStudioPrefs();
  });
  if (selectVoice) selectVoice.addEventListener('change', saveStudioPrefs);
  if (selectEmotion) selectEmotion.addEventListener('change', saveStudioPrefs);
  if (promoUrlInput) promoUrlInput.addEventListener('input', saveStudioPrefs);
  if (syncDownloadsCheck) syncDownloadsCheck.addEventListener('change', saveStudioPrefs);
  if (btnResetBrandDefaults) btnResetBrandDefaults.addEventListener('click', resetBrandDefaults);

  if (btnBatchTop3) {
    btnBatchTop3.addEventListener('click', () => {
      batchQueue = currentTrendingList.slice(0, 3).map(r => ({
        key: getTargetKey(r),
        name: r.name,
        source_type: r.source_type || 'github'
      }));
      syncTrendingCardCheckboxes();
      renderBatchQueueUi();
    });
  }
  if (btnBatchClear) {
    btnBatchClear.addEventListener('click', () => {
      batchQueue = [];
      syncTrendingCardCheckboxes();
      renderBatchQueueUi();
    });
  }
  if (btnBatchRender) btnBatchRender.addEventListener('click', startBatchRender);
  if (btnBatchCancel) btnBatchCancel.addEventListener('click', cancelBatchRender);
  if (selectBgTheme) {
    selectBgTheme.addEventListener('change', () => {
      renderStageThemePreview();
      saveStudioPrefs();
    });
  }
  if (selectCaptionStyle) {
    selectCaptionStyle.addEventListener('change', () => {
      renderStageThemePreview();
      saveStudioPrefs();
    });
  }
  // [PRO_MOTION_HOOK]
  document.querySelectorAll('.top-mode-pill[data-engine]').forEach(btn => {
    btn.addEventListener('click', () => {
      const nextEng = btn.dataset.engine || 'classic';
      if (selectVisualEngine) selectVisualEngine.value = nextEng;
      syncTopModeAndBgPills();
      saveStudioPrefs();
      if (currentRepo) fetchScriptForCurrentTarget({ forceOverwrite: true });
    });
  });
  document.querySelectorAll('.top-bg-pill[data-bg]').forEach(btn => {
    btn.addEventListener('click', () => {
      const nextBg = btn.dataset.bg || 'claude-paper';
      if (selectBgTheme) selectBgTheme.value = nextBg;
      renderStageThemePreview();
      saveStudioPrefs();
    });
  });
  if (selectVisualEngine) {
    selectVisualEngine.addEventListener('change', () => {
      syncTopModeAndBgPills();
      saveStudioPrefs();
      if (currentRepo) fetchScriptForCurrentTarget({ forceOverwrite: true });
    });
  }
  if (selectScriptLang) {
    selectScriptLang.addEventListener('change', () => {
      saveStudioPrefs();
      if (currentRepo && selectVisualEngine && selectVisualEngine.value !== 'classic') {
        fetchScriptForCurrentTarget({ forceOverwrite: true });
      }
    });
  }
  if (audioFxCheck) {
    audioFxCheck.addEventListener('change', saveStudioPrefs);
  }
  if (selectMascotMode) {
    selectMascotMode.addEventListener('change', saveStudioPrefs);
  }
  if (selectFxPreset) {
    selectFxPreset.addEventListener('change', saveStudioPrefs);
  }
  if (btnResetCaptionDefault) {
    btnResetCaptionDefault.addEventListener('click', () => {
      if (selectCaptionStyle) selectCaptionStyle.value = 'hormozi-classic';
      renderStageThemePreview();
      saveStudioPrefs();
    });
  }
  if (btnBatchPasteToggle && batchPasteBox) {
    btnBatchPasteToggle.addEventListener('click', () => {
      const open = batchPasteBox.style.display === 'block';
      batchPasteBox.style.display = open ? 'none' : 'block';
    });
  }
  if (btnBatchPasteAdd && batchPasteInput) {
    btnBatchPasteAdd.addEventListener('click', () => {
      const lines = (batchPasteInput.value || '')
        .split(/[\r\n,]+/)
        .map(s => s.trim())
        .filter(Boolean);
      if (!lines.length) return;
      const existingKeys = new Set(batchQueue.map(i => i.key.toLowerCase()));
      lines.forEach(rawItem => {
        const ghMatch = rawItem.match(/(?:https?:\/\/)?(?:www\.)?github\.com\/([a-zA-Z0-9_.\-]+\/[a-zA-Z0-9_.\-]+)/i);
        const isGhSlug = /^[a-zA-Z0-9_.\-]+\/[a-zA-Z0-9_.\-]+$/.test(rawItem);
        const isGh = Boolean(ghMatch || isGhSlug);
        const key = ghMatch ? ghMatch[1].replace(/\.git$/i, '') : rawItem;
        if (!existingKeys.has(key.toLowerCase())) {
          existingKeys.add(key.toLowerCase());
          batchQueue.push({
            key,
            name: key,
            source_type: isGh ? 'github' : 'website'
          });
        }
      });
      batchPasteInput.value = '';
      if (batchPasteBox) batchPasteBox.style.display = 'none';
      syncTrendingCardCheckboxes();
      renderBatchQueueUi();
    });
  }

  brandTextInput.addEventListener('input', (e) => {
    brandConfig.text = e.target.value.trim() || 'falconspido.com';
    if (brandConfig.type === 'image') {
      brandConfig.type = brandConfig.imageUrl ? 'logo-text' : 'text';
      updateLogoModeUi();
    }
    renderBrandDesignGallery();
    renderBrandingPreview();
    updatePreviewChromeBar();
  });

  brandTextInput.addEventListener('change', () => {
    if (currentRepo && !scriptUserDirty && !captionUserDirty) {
      fetchScriptForCurrentTarget({ forceOverwrite: false });
    }
  });

  if (brandScaleSlider) {
    brandScaleSlider.addEventListener('input', (e) => {
      brandConfig.scale = parseFloat(e.target.value) || 1.2;
      if (brandScaleVal) brandScaleVal.innerText = `${brandConfig.scale.toFixed(2)}x`;
      renderBrandingPreview();
    });
  }

  if (brandOpacitySlider) {
    brandOpacitySlider.addEventListener('input', (e) => {
      brandConfig.opacity = parseFloat(e.target.value) || 0.95;
      if (brandOpacityVal) brandOpacityVal.innerText = `${Math.round(brandConfig.opacity * 100)}%`;
      renderBrandingPreview();
    });
  }

  if (brandFontSelect) {
    brandFontSelect.addEventListener('change', (e) => {
      brandConfig.font = e.target.value || 'sans';
      renderBrandDesignGallery();
      renderBrandingPreview();
    });
  }

  document.querySelectorAll('#brand-color-swatches .color-chip').forEach(chip => {
    chip.addEventListener('click', () => {
      brandConfig.color = chip.dataset.color || '';
      if (brandColorPicker && /^#[0-9a-f]{6}$/i.test(brandConfig.color)) {
        brandColorPicker.value = brandConfig.color;
      }
      document.querySelectorAll('#brand-color-swatches .color-chip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      renderBrandingPreview();
    });
  });

  if (brandColorPicker) {
    brandColorPicker.addEventListener('input', (e) => {
      brandConfig.color = e.target.value;
      document.querySelectorAll('#brand-color-swatches .color-chip').forEach(c => c.classList.remove('active'));
      renderBrandingPreview();
    });
  }

  if (btnLogoOnly) {
    btnLogoOnly.addEventListener('click', () => {
      if (!brandConfig.imageUrl) return;
      brandConfig.type = 'image';
      updateLogoModeUi();
      renderBrandingPreview();
    });
  }

  if (btnLogoText) {
    btnLogoText.addEventListener('click', () => {
      if (!brandConfig.imageUrl) return;
      brandConfig.type = 'logo-text';
      updateLogoModeUi();
      renderBrandingPreview();
    });
  }

  if (btnClearLogo) {
    btnClearLogo.addEventListener('click', () => {
      brandConfig.imageUrl = '';
      brandConfig.type = 'text';
      if (logoFileInput) logoFileInput.value = '';
      updateLogoModeUi();
      renderBrandingPreview();
    });
  }

  document.querySelectorAll('.brand-preset-btn[data-preset]').forEach(btn => {
    btn.addEventListener('click', () => {
      snapBrandPreset(btn.dataset.preset);
    });
  });

  brandEnabledCheck.addEventListener('change', (e) => {
    brandConfig.enabled = e.target.checked;
    renderBrandingPreview();
  });

  logoFileInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const base64Data = reader.result;
      try {
        const res = await fetch('/api/upload-logo', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ image_base64: base64Data, filename: file.name })
        });
        const data = await res.json();
        if (data.success) {
          brandConfig.imageUrl = data.url;
          brandConfig.type = 'logo-text';
          updateLogoModeUi();
          renderBrandingPreview();
        }
      } catch (err) {
        alert('Failed to upload logo: ' + err);
      } finally {
        logoFileInput.value = '';
      }
    };
    reader.readAsDataURL(file);
  });

  btnCopyCaption.addEventListener('click', async () => {
    if (!captionTextarea.value) return;
    await safeCopyText(captionTextarea.value);
    const orig = btnCopyCaption.innerText;
    btnCopyCaption.innerText = '✅ Copied!';
    setTimeout(() => { btnCopyCaption.innerText = orig; }, 2000);
  });

  function syncWordCountLabel() {
    const words = scriptTextarea.value.trim().split(/\s+/).filter(Boolean).length;
    scriptWordCount.innerText = `${words} words (~${Math.round(words / 2.5)}s)`;
  }

  scriptTextarea.addEventListener('input', () => {
    scriptUserDirty = true;
    syncWordCountLabel();
  });
  scriptTextarea.addEventListener('paste', () => {
    scriptUserDirty = true;
  });
  captionTextarea.addEventListener('input', () => {
    captionUserDirty = true;
  });
  captionTextarea.addEventListener('paste', () => {
    captionUserDirty = true;
  });

  btnRender.addEventListener('click', () => startReelRender('classic'));
}

// 2. Draggable Branding Engine (Touch & Mouse with dynamic aspect-ratio scaling)
function initDraggableBranding() {
  let isDragging = false;
  let startX, startY, initialLeft, initialTop;

  function onStart(clientX, clientY) {
    isDragging = true;
    startX = clientX;
    startY = clientY;
    initialLeft = draggableBranding.offsetLeft;
    initialTop = draggableBranding.offsetTop;
  }

  function onMove(clientX, clientY) {
    if (!isDragging) return;
    const dx = clientX - startX;
    const dy = clientY - startY;

    const cw = canvasStage.clientWidth || 356;
    const ch = canvasStage.clientHeight || 636;
    const elemRect = draggableBranding.getBoundingClientRect();

    let newLeft = Math.max(0, Math.min(cw - elemRect.width, initialLeft + dx));
    let newTop = Math.max(0, Math.min(ch - elemRect.height, initialTop + dy));

    // Magnetic center snap when within 6px of horizontal center
    const centerLeft = Math.max(0, (cw - elemRect.width) / 2);
    const nearCenter = Math.abs(newLeft - centerLeft) <= 6;
    if (nearCenter) {
      newLeft = centerLeft;
    }
    if (canvasCenterGuide) {
      canvasCenterGuide.style.display = nearCenter ? 'block' : 'none';
    }

    draggableBranding.style.left = `${newLeft}px`;
    draggableBranding.style.top = `${newTop}px`;

    // Dynamic scale mapping to 720x1280 master canvas
    const scaleX = 720 / cw;
    const scaleY = 1280 / ch;
    brandConfig.x = Math.round(newLeft * scaleX);
    brandConfig.y = Math.round(newTop * scaleY);
    brandConfig.preset = 'custom';
    document.querySelectorAll('.brand-preset-btn[data-preset]').forEach(btn => btn.classList.remove('active'));

    updateBrandReadout();
  }

  function onEnd() {
    if (isDragging) {
      isDragging = false;
      saveStudioPrefs();
    }
    if (canvasCenterGuide) canvasCenterGuide.style.display = 'none';
  }

  // Initial top-center alignment with exact 1:2 scale parity
  renderBrandingPreview();

  // Mouse events (Desktop / Laptop)
  draggableBranding.addEventListener('mousedown', (e) => {
    onStart(e.clientX, e.clientY);
    e.preventDefault();
  });
  document.addEventListener('mousemove', (e) => onMove(e.clientX, e.clientY));
  document.addEventListener('mouseup', onEnd);

  // Touch events (Mobile phone, Tablet, Surface)
  draggableBranding.addEventListener('touchstart', (e) => {
    if (e.touches.length > 0) {
      onStart(e.touches[0].clientX, e.touches[0].clientY);
      e.preventDefault();
    }
  }, { passive: false });

  document.addEventListener('touchmove', (e) => {
    if (isDragging && e.touches.length > 0) {
      onMove(e.touches[0].clientX, e.touches[0].clientY);
      e.preventDefault();
    }
  }, { passive: false });

  document.addEventListener('touchend', onEnd);
}

// 3. Load Trending Repositories & Multi-Source Trends
const _HUB_SOURCE_META = {
  github: { title: '🔥 GitHub Trending Hub', loading: "⏳ Scanning today's breakout repositories from GitHub..." },
  huggingface: { title: '🤗 Hugging Face Trending', loading: '⏳ Fetching trending Spaces, Papers & Models from Hugging Face...' },
  hackernews: { title: '🟧 Hacker News Top', loading: '⏳ Fetching top & Show HN launches from Hacker News...' },
  reddit: { title: '🤖 Reddit AI & Makers', loading: '⏳ Fetching trending AI & open-source posts from Reddit...' },
};

async function loadTrendingRepos({ forceRefresh = false, source = currentTrendingSource } = {}) {
  const activeSource = _HUB_SOURCE_META[source] ? source : 'github';
  currentTrendingSource = activeSource;

  document.querySelectorAll('#trending-source-tabs .hub-source-tab').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.source === activeSource);
  });
  const hubTitleEl = document.querySelector('#panel-trending .panel-title');
  if (hubTitleEl && _HUB_SOURCE_META[activeSource]) {
    hubTitleEl.textContent = _HUB_SOURCE_META[activeSource].title;
  }

  trendingContainer.innerHTML = `
    <div style="text-align:center; padding: 40px; color: var(--text-muted); font-size: 13px;">
      ${_HUB_SOURCE_META[activeSource].loading}
    </div>
  `;

  try {
    const params = new URLSearchParams({ source: activeSource });
    if (forceRefresh) {
      params.set('refresh', '1');
      params.set('t', String(Date.now()));
    }
    const res = await fetch(`/api/trending?${params.toString()}`);
    const data = await parseApiJson(res);
    const reposList = data.repos || data.trending || [];
    if (data.success && reposList.length > 0) {
      currentTrendingList = reposList;
      renderTrendingCards(reposList);
      if (activeSource === 'github') {
        setScriptMode('repo', false);
      } else if (reposList[0].source_type === 'website') {
        setScriptMode('promo', false);
      }
      // Select first item by default
      selectRepo(reposList[0]);
    } else {
      trendingContainer.innerHTML = `<div style="padding:20px; color:#f85149;">No trending repositories found.</div>`;
    }
  } catch (err) {
    trendingContainer.innerHTML = `<div style="padding:20px; color:#f85149;">Failed to load trending: ${err}</div>`;
  }
}

function toggleBatchItem(repo, checked) {
  const key = getTargetKey(repo);
  if (!key) return;
  const idx = batchQueue.findIndex(item => item.key === key);
  if (checked && idx === -1) {
    batchQueue.push({ key, name: repo.name || key, source_type: repo.source_type || 'github' });
  } else if (!checked && idx !== -1) {
    batchQueue.splice(idx, 1);
  }
  renderBatchQueueUi();
}

function syncTrendingCardCheckboxes() {
  const keys = new Set(batchQueue.map(i => i.key));
  document.querySelectorAll('.repo-card').forEach(card => {
    const cb = card.querySelector('.batch-check');
    if (cb) cb.checked = keys.has(card.dataset.repoName);
  });
}

function renderBatchQueueUi(serverBatch = null) {
  const itemsToShow = (serverBatch && serverBatch.active) ? serverBatch.items : batchQueue;
  if (batchQueueCount) batchQueueCount.textContent = String(itemsToShow.length);
  const isRunning = Boolean(serverBatch && serverBatch.active);
  if (btnBatchRender) {
    btnBatchRender.disabled = isRunning || itemsToShow.length === 0;
    btnBatchRender.textContent = isRunning
      ? `⏳ Batch Rendering (${serverBatch.completed}/${serverBatch.total})...`
      : `🚀 Batch Render Selected${itemsToShow.length ? ` (${itemsToShow.length})` : ''}`;
  }
  if (btnBatchCancel) btnBatchCancel.style.display = isRunning ? 'inline-block' : 'none';
  if (!batchStatusList) return;

  if (!itemsToShow.length) {
    batchStatusList.style.display = 'none';
    batchStatusList.innerHTML = '';
    return;
  }
  batchStatusList.style.display = 'flex';
  batchStatusList.innerHTML = '';
  itemsToShow.forEach((entry) => {
    const pill = document.createElement('div');
    pill.className = 'batch-item-pill';
    const labelSpan = document.createElement('span');
    labelSpan.style.cssText = 'overflow:hidden; text-overflow:ellipsis; white-space:nowrap; flex:1;';
    const labelName = entry.name || entry.repo_name || entry.key;
    const statusIcon = entry.status === 'completed' ? '✅ ' : entry.status === 'rendering' ? '⏳ ' : entry.status === 'failed' ? '❌ ' : entry.status === 'cancelled' ? '⏹ ' : '';
    labelSpan.textContent = `${statusIcon}${labelName}`;
    pill.appendChild(labelSpan);

    if (!isRunning) {
      const rm = document.createElement('button');
      rm.type = 'button';
      rm.className = 'brand-preset-btn';
      rm.style.cssText = 'padding:1px 6px; font-size:10px;';
      rm.textContent = '×';
      rm.addEventListener('click', () => {
        batchQueue = batchQueue.filter(i => i.key !== entry.key);
        syncTrendingCardCheckboxes();
        renderBatchQueueUi();
      });
      pill.appendChild(rm);
    }
    batchStatusList.appendChild(pill);
  });
}

function renderTrendingCards(repos) {
  trendingContainer.innerHTML = '';
  const queuedKeys = new Set(batchQueue.map(i => i.key));
  repos.forEach((repo, idx) => {
    const isWeb = repo.source_type === 'website';
    const targetKey = getTargetKey(repo);
    const card = document.createElement('div');
    card.className = `repo-card ${idx === 0 ? 'active' : ''}`;
    card.dataset.repoName = targetKey;

    const parts = repo.name.split('/');
    const hasCustomFeed = Boolean(repo.source_feed && repo.source_feed !== 'github');
    const owner = !isWeb && parts.length > 1 ? parts[0] : '';
    const repoTitle = (isWeb || hasCustomFeed) ? (repo.title || repo.name) : (parts.length > 1 ? parts[1] : repo.name);
    const rankLabel = repo.badge_label || (isWeb ? '🌐 Live Web' : `#${repo.rank || idx + 1} Trending`);
    const starStat = isWeb ? `🌐 ${repo.domain || repo.name}` : (hasCustomFeed ? (repo.total_stars || 'GitHub Repo') : `★ ${repo.total_stars}`);
    const todayMetric = hasCustomFeed ? escapeHtml(repo.stars_today || 'Trending') : `📈 ${escapeHtml(repo.stars_today)}`;

    const descText = repo.description || (isWeb ? 'Live interactive webpage loaded cleanly for Reel recording.' : 'Breakout open-source project trending today on GitHub.');
    const langText = repo.language || (isWeb ? 'Website' : 'Code');

    card.innerHTML = `
      <div class="repo-card-top">
        <span class="repo-rank-pill">${escapeHtml(rankLabel)}</span>
        <div style="display:flex; align-items:center; gap:8px;">
          <label class="batch-check-wrap" title="Include in Batch Queue">
            <input type="checkbox" class="batch-check" ${queuedKeys.has(targetKey) ? 'checked' : ''}>
            <span>Queue</span>
          </label>
          <span class="repo-stars-today">${todayMetric}</span>
        </div>
      </div>
      <div class="repo-name" title="${escapeHtml(repo.name)}">
        ${owner ? `<span style="color:#94a3b8; font-weight:600; font-size:12.5px;">${escapeHtml(owner)} / </span>` : ''}
        <span style="color:#ffffff; font-weight:800;">${escapeHtml(repoTitle)}</span>
      </div>
      <div class="repo-desc">${escapeHtml(descText)}</div>
      <div class="repo-meta">
        <span style="color:#fbbf24; font-weight:700;">${escapeHtml(starStat)}</span>
        <span class="repo-lang-pill">${escapeHtml(langText)}</span>
      </div>
    `;

    const checkWrap = card.querySelector('.batch-check-wrap');
    const checkInput = card.querySelector('.batch-check');
    if (checkWrap) checkWrap.addEventListener('click', (e) => e.stopPropagation());
    if (checkInput) {
      checkInput.addEventListener('click', (e) => e.stopPropagation());
      checkInput.addEventListener('change', (e) => toggleBatchItem(repo, e.target.checked));
    }

    card.addEventListener('click', () => {
      document.querySelectorAll('.repo-card').forEach(c => c.classList.remove('active'));
      card.classList.add('active');
      if (isWeb) setScriptMode('promo', false);
      selectRepo(repo);
      if (window.innerWidth <= 991) {
        showMobileToast(`✨ Loaded ${repo.name}!`);
        setTimeout(() => switchToMobileTab('panel-studio'), 450);
      }
    });

    trendingContainer.appendChild(card);
  });
}

async function fetchScriptForCurrentTarget({ forceOverwrite = false } = {}) {
  if (!currentRepo) return;
  const target = currentRepo;
  const isWeb = target.source_type === 'website';
  const targetKey = getTargetKey(target);
  const promoSite = (promoUrlInput && promoUrlInput.value.trim()) || target.domain || 'falconspido.com';

  if (forceOverwrite) {
    scriptUserDirty = false;
    captionUserDirty = false;
  }

  if (activeScriptAbortController) {
    activeScriptAbortController.abort();
  }
  const controller = new AbortController();
  activeScriptAbortController = controller;
  const reqId = ++activeScriptRequestId;

  if (!scriptUserDirty) {
    scriptTextarea.value = currentScriptMode === 'promo'
      ? `⏳ Researching ${target.name} benefits & generating Website Promo script (${promoSite})...`
      : "⏳ Generating viral spoken script with Gemini AI...";
  }
  if (!captionUserDirty) {
    captionTextarea.value = "⏳ Generating clean social media caption & SEO hashtags...";
  }

  try {
    const res = await fetch('/api/script', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        repo_name: targetKey,
        source_type: isWeb ? 'website' : 'github',
        script_mode: currentScriptMode,
        promo_url: promoSite,
        brand_text: brandConfig.text || 'falconspido.com',
        // [PRO_MOTION_HOOK]
        visual_engine: selectVisualEngine ? selectVisualEngine.value : 'classic',
        script_lang: selectScriptLang ? selectScriptLang.value : 'english',
        edit_density: 'visual_first',
        cut_pace: (document.getElementById('pro-select-cut-pace') || {}).value || 'balanced'
      }),
      signal: controller.signal
    });
    const data = await parseApiJson(res);
    if (reqId !== activeScriptRequestId || controller.signal.aborted || !currentRepo || getTargetKey(currentRepo) !== targetKey) {
      return;
    }
    if (data.success) {
      if (!scriptUserDirty) {
        scriptTextarea.value = data.voiceover_script;
      }
      if (!captionUserDirty) {
        captionTextarea.value = data.post_caption;
      }
      renderSyncedStoryboardStrip(data.scenes || []);
      if (typeof syncProStudioFromMain === 'function') syncProStudioFromMain();
      updatePreviewChromeBar();
      const words = scriptTextarea.value.trim().split(/\s+/).filter(Boolean).length;
      scriptWordCount.innerText = `${words} words (~${Math.round(words / 2.5)}s)`;
    }
  } catch (err) {
    if (err && err.name === 'AbortError') {
      return;
    }
    if (reqId === activeScriptRequestId && currentRepo && getTargetKey(currentRepo) === targetKey) {
      if (!scriptUserDirty) {
        scriptTextarea.value = "Error generating script. You can write your script manually here.";
      }
      if (!captionUserDirty && captionTextarea.value.trim().startsWith('⏳')) {
        captionTextarea.value = "";
      }
    }
  }
}

// 4. Select Repository or Website & Auto-Generate AI Script
async function selectRepo(repo) {
  const prevKey = currentRepo ? getTargetKey(currentRepo) : '';
  const nextKey = getTargetKey(repo);
  currentRepo = repo;

  if (prevKey !== nextKey) {
    scriptUserDirty = false;
    captionUserDirty = false;
    if (videoOutputBox) videoOutputBox.style.display = 'none';
    if (finalVideoPlayer) {
      finalVideoPlayer.pause();
      finalVideoPlayer.removeAttribute('src');
      finalVideoPlayer.load();
    }
    if (centerVideoPlayer) {
      centerVideoPlayer.pause();
      centerVideoPlayer.removeAttribute('src');
      centerVideoPlayer.load();
      centerVideoPlayer.style.display = 'none';
    }
    if (btnToggleCenterVideo) btnToggleCenterVideo.style.display = 'none';
  }
  const isWeb = repo.source_type === 'website';

  // 1. Update Selected Target Full Details Card in Right Panel
  const selRank = document.getElementById('selected-repo-rank');
  const selLang = document.getElementById('selected-repo-lang');
  const selLink = document.getElementById('selected-repo-link');
  const selName = document.getElementById('selected-repo-name');
  const selDesc = document.getElementById('selected-repo-desc');
  const selToday = document.getElementById('selected-repo-today');
  const selStars = document.getElementById('selected-repo-stars');
  const btnCopyClone = document.getElementById('btn-copy-clone-cmd');
  const lbl1 = document.getElementById('selected-stat-label-1');
  const lbl2 = document.getElementById('selected-stat-label-2');
  const lbl3 = document.getElementById('selected-stat-label-3');

  const repoUrl = repo.url || (isWeb ? `https://${repo.name}` : `https://github.com/${repo.name}`);
  const repoShort = isWeb ? (repo.title || repo.name) : repo.name.split('/').pop();

  const hasCustomFeed = Boolean(repo.source_feed && repo.source_feed !== 'github');
  if (lbl1) lbl1.innerText = isWeb ? 'Source' : 'Momentum';
  if (lbl2) lbl2.innerText = isWeb ? 'Domain' : (hasCustomFeed ? 'Community' : 'Total Stars');
  if (lbl3) lbl3.innerText = isWeb ? 'Website Link' : 'Quickstart';
  if (selRank) selRank.innerText = repo.badge_label || (isWeb ? '🌐 Live Website' : `#${repo.rank || 1} Trending`);
  if (selLang) selLang.innerText = isWeb ? `🌍 ${repo.language || 'Web App / Page'}` : `💻 ${repo.language || 'Code'}`;
  if (selLink) {
    selLink.href = repoUrl;
    selLink.innerText = isWeb ? '🌐 Open Website ↗' : '🔗 Open GitHub ↗';
  }
  if (selName) selName.innerText = (hasCustomFeed && repo.title && repo.source_type === 'website') ? repo.title : repo.name;
  if (selDesc) selDesc.innerText = repo.description || (isWeb ? 'Live web page walkthrough & guide.' : 'Trending open source project.');
  if (selToday) selToday.innerText = hasCustomFeed ? (repo.stars_today || 'Trending') : `📈 ${repo.stars_today || 'Trending'}`;
  if (selStars) selStars.innerText = isWeb ? `🌐 ${repo.domain || repo.name}` : (hasCustomFeed ? (repo.total_stars || 'GitHub Repo') : `★ ${repo.total_stars || 'Active'}`);

  if (btnCopyClone) {
    btnCopyClone.innerText = isWeb ? '📋 Copy URL' : '📋 Copy Clone';
    btnCopyClone.onclick = async () => {
      const copyVal = isWeb ? repoUrl : `git clone ${repoUrl}.git`;
      await safeCopyText(copyVal);
      const orig = btnCopyClone.innerText;
      btnCopyClone.innerText = '✅ Copied!';
      setTimeout(() => { btnCopyClone.innerText = orig; }, 2000);
    };
  }

  // 2. Update 9:16 Center Phone Canvas Preview Mockup
  syncProTargetPillAndSelect();
  previewRepoTitle.innerText = repoShort;
  updatePreviewChromeBar();

  const previewTagline = document.getElementById('preview-repo-tagline');
  const previewStars = document.getElementById('preview-stars-badge');
  const previewToday = document.getElementById('preview-today-badge');
  const previewLang = document.getElementById('preview-lang-badge');
  const previewDesc = document.getElementById('preview-repo-desc');
  const previewCmd = document.getElementById('preview-cmd-badge');

  if (previewTagline) previewTagline.innerText = repo.description || 'High-retention walkthrough & guide.';
  if (previewStars) previewStars.innerText = isWeb ? `🌐 ${repo.domain || repo.name}` : `★ ${repo.total_stars || '10,000+'}`;
  if (previewToday) {
    const st = repo.stars_today || 'Trending';
    previewToday.innerText = hasCustomFeed
      ? (isWeb ? (repo.badge_label || 'Live Web') : st)
      : (isWeb ? 'Live Web' : (st.toLowerCase() === 'trending' ? 'Trending' : `${st} today`));
  }
  if (previewLang) previewLang.innerText = repo.language || (isWeb ? 'Website' : 'Code');
  if (previewDesc) previewDesc.innerText = repo.description || 'Featured tool & interactive breakdown.';
  if (previewCmd) previewCmd.innerText = isWeb ? `🌐 ${repoUrl}` : `$ git clone ${repoUrl}.git`;

  // 3. Fetch AI Script & Clean Social Caption
  await fetchScriptForCurrentTarget({ forceOverwrite: true });
}

// 5. Start Reel Render with Live Progress Polling (Per-Tab Isolated)
async function startReelRender(ownerTab = 'classic') {
  if (!currentRepo) {
    alert("Please select a trending repository or import a URL first.");
    return;
  }

  activeRenderOwnerTab = (ownerTab === 'pro-studio') ? 'pro-studio' : 'classic';
  const isProOwner = activeRenderOwnerTab === 'pro-studio';

  if (isProOwner) {
    const pCard = document.getElementById('pro-progress-card');
    const pOut = document.getElementById('pro-video-output-box');
    const pFill = document.getElementById('pro-progress-bar-fill');
    const pPct = document.getElementById('pro-progress-pct');
    const pStep = document.getElementById('pro-progress-step');
    if (pCard) pCard.style.display = 'block';
    if (pOut) pOut.style.display = 'none';
    if (pFill) pFill.style.width = '5%';
    if (pPct) pPct.innerText = '5%';
    if (pStep) pStep.innerText = 'Initiating Pro Motion Pipeline...';
  } else {
    btnRender.disabled = true;
    btnRender.innerText = "⏳ Rendering Reel in Progress...";
    progressCard.style.display = "block";
    videoOutputBox.style.display = "none";
    progressBarFill.style.width = "5%";
    progressPctText.innerText = "5%";
    progressStepText.innerText = "Initiating Production Pipeline...";
  }

  const rawScriptVal = scriptTextarea.value.trim();
  const safeCustomScript = (rawScriptVal && !rawScriptVal.startsWith('⏳') && !rawScriptVal.startsWith('Error generating')) ? rawScriptVal : '';
  const isProEngine = selectVisualEngine && selectVisualEngine.value !== 'classic';
  const effectiveCustomScript = (!isProEngine || scriptUserDirty) ? safeCustomScript : '';
  const rawCaptionVal = captionTextarea.value.trim();
  const safeCustomCaption = (rawCaptionVal && !rawCaptionVal.startsWith('⏳') && (!isProEngine || captionUserDirty)) ? rawCaptionVal : '';

  const payload = {
    repo_name: currentRepo.url && currentRepo.source_type === 'website' ? currentRepo.url : currentRepo.name,
    ...buildStudioSettingsPayload(),
    custom_script: effectiveCustomScript,
    custom_caption: safeCustomCaption,
    source_type: currentRepo.source_type || 'github'
  };

  try {
    const res = await fetch('/api/render', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await parseApiJson(res);

    if (!data.success) {
      alert(data.message);
      btnRender.disabled = false;
      btnRender.innerText = "🚀 Render Viral Reel (9:16 MP4)";
      return;
    }

    // Start progress polling
    pollRenderProgress();
  } catch (err) {
    alert("Render failed: " + (err && err.message ? err.message : err));
    btnRender.disabled = false;
    btnRender.innerText = "🚀 Render Viral Reel (9:16 MP4)";
  }
}

async function startBatchRender() {
  if (!batchQueue.length) return;
  if (btnBatchRender) btnBatchRender.disabled = true;
  if (btnRender) btnRender.disabled = true;
  progressCard.style.display = "block";
  videoOutputBox.style.display = "none";
  progressBarFill.style.width = "5%";
  progressPctText.innerText = "5%";
  progressStepText.innerText = `Batch Queue (0/${batchQueue.length})...`;

  const payload = {
    targets: batchQueue.map(i => ({ repo_name: i.key, source_type: i.source_type })),
    ...buildStudioSettingsPayload()
  };

  try {
    const res = await fetch('/api/batch-render', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await parseApiJson(res);
    if (!data.success) {
      alert(data.message);
      if (btnRender) btnRender.disabled = false;
      renderBatchQueueUi();
      return;
    }
    pollBatchProgress();
  } catch (err) {
    alert("Batch render failed: " + (err && err.message ? err.message : err));
    if (btnRender) btnRender.disabled = false;
    renderBatchQueueUi();
  }
}

async function cancelBatchRender() {
  try {
    await fetch('/api/batch-cancel', { method: 'POST' });
    if (btnBatchCancel) btnBatchCancel.disabled = true;
  } catch (e) { }
}

function pollBatchProgress() {
  if (batchPollInterval) {
    clearInterval(batchPollInterval);
    batchPollInterval = null;
  }
  let lastCompletedCount = 0;
  batchPollInterval = setInterval(async () => {
    try {
      const res = await fetch(`/api/batch-progress?t=${Date.now()}`, { cache: 'no-store' });
      const data = await parseApiJson(res);
      const b = data.batch || {};
      const jp = data.job_progress || {};

      progressBarFill.style.width = `${jp.percentage || 0}%`;
      progressPctText.innerText = `${jp.percentage || 0}%`;
      progressStepText.innerText = `Batch Queue (${b.completed || 0}/${b.total || 0})`;
      progressDetailText.innerText = jp.message || "Rendering batch...";
      renderBatchQueueUi(b);

      if ((b.completed || 0) > lastCompletedCount) {
        lastCompletedCount = b.completed;
        loadRecentVideos();
        updateTtsHeaderStatus();
      }

      if (!b.active) {
        clearInterval(batchPollInterval);
        batchPollInterval = null;
        if (btnRender) btnRender.disabled = false;
        if (btnBatchCancel) btnBatchCancel.disabled = false;
        if (jp.result && jp.result.video_filename) {
          showOutputVideo(`/output/${jp.result.video_filename}?t=${Date.now()}`, jp.result.video_filename);
        }
        loadRecentVideos();
        renderBatchQueueUi(b);
        updateTtsHeaderStatus();
      }
    } catch (err) {
      console.error("Batch poll error:", err);
    }
  }, 1300);
}

function pollRenderProgress() {
  if (progressPollInterval) {
    clearInterval(progressPollInterval);
    progressPollInterval = null;
  }
  progressPollInterval = setInterval(async () => {
    try {
      const res = await fetch(`/api/progress?t=${Date.now()}`, { cache: 'no-store' });
      const data = await parseApiJson(res);

      const pct = data.percentage || 0;
      const isProOwner = activeRenderOwnerTab === 'pro-studio';
      if (isProOwner) {
        const pPct = document.getElementById('pro-progress-pct');
        const pFill = document.getElementById('pro-progress-bar-fill');
        const pDet = document.getElementById('pro-progress-detail');
        if (pFill) pFill.style.width = `${pct}%`;
        if (pPct) pPct.innerText = `${pct}%`;
        if (pDet) pDet.innerText = data.message || "Working...";
      } else {
        progressBarFill.style.width = `${pct}%`;
        progressPctText.innerText = `${pct}%`;
        progressDetailText.innerText = data.message || "Working...";
      }

      if (data.status === 'completed') {
        clearInterval(progressPollInterval);
        progressPollInterval = null;
        if (isProOwner) {
          const pStep = document.getElementById('pro-progress-step');
          const proBtnRender = document.getElementById('pro-btn-render');
          if (pStep) pStep.innerText = "🎉 Complete!";
          if (proBtnRender) {
            proBtnRender.disabled = false;
            proBtnRender.innerText = "🚀 Render Selected Format (1080p HD MP4)";
          }
        } else {
          btnRender.disabled = false;
          btnRender.innerText = "🚀 Render Viral Reel (9:16 MP4)";
          progressStepText.innerText = "🎉 Complete!";
        }

        // Show video player ONLY inside the tab that started the render
        if (data.result && data.result.video_filename) {
          const videoUrl = `/output/${data.result.video_filename}?t=${Date.now()}`;
          showOutputVideo(videoUrl, data.result.video_filename, activeRenderOwnerTab);
          loadRecentVideos();
        }
        updateTtsHeaderStatus();
      } else if (data.status === 'failed') {
        clearInterval(progressPollInterval);
        progressPollInterval = null;
        btnRender.disabled = false;
        btnRender.innerText = "🚀 Render Viral Reel (9:16 MP4)";
        const proBtnRender = document.getElementById('pro-btn-render');
        if (proBtnRender) {
          proBtnRender.disabled = false;
          proBtnRender.innerText = "🚀 Render Selected Format (1080p HD MP4)";
        }
        alert("Render error: " + data.error);
        updateTtsHeaderStatus();
      }
    } catch (err) {
      console.error("Progress poll error:", err);
    }
  }, 1200);
}

// 6. Recent Videos Gallery
const recentVideosList = document.getElementById('recent-videos-list');
const btnRefreshVideos = document.getElementById('btn-refresh-videos');

if (btnRefreshVideos) {
  btnRefreshVideos.addEventListener('click', loadRecentVideos);
}

async function loadRecentVideos() {
  if (!recentVideosList) return;
  try {
    const res = await fetch(`/api/videos?t=${Date.now()}`, { cache: 'no-store' });
    const data = await parseApiJson(res);
    if (!data.videos || data.videos.length === 0) {
      recentVideosList.innerHTML = '<div style="font-size:11px; color:var(--text-muted); padding:6px 0;">No exported reels yet.</div>';
      renderLibraryTab([]);
      return;
    }
    renderLibraryTab(data.videos);
    recentVideosList.innerHTML = '';
    data.videos.forEach(v => {
      const item = document.createElement('div');
      item.style.cssText = 'display:flex; justify-content:space-between; align-items:center; background:rgba(255,255,255,0.03); border:1px solid var(--border-color); border-radius:8px; padding:8px 12px; font-size:12px; gap:8px;';

      const nameEl = document.createElement('div');
      nameEl.style.cssText = 'overflow:hidden; text-overflow:ellipsis; white-space:nowrap; flex:1; font-weight:600; color:var(--text-main);';
      nameEl.title = v.filename;
      nameEl.textContent = `📹 ${v.filename}`;

      const actions = document.createElement('div');
      actions.style.cssText = 'display:flex; gap:6px; align-items:center; flex-shrink:0;';

      const sizeEl = document.createElement('span');
      sizeEl.style.cssText = 'font-size:10px; color:var(--text-muted); font-family:monospace;';
      sizeEl.textContent = `${v.size_mb}MB`;

      const btnPlay = document.createElement('button');
      btnPlay.type = 'button';
      btnPlay.className = 'btn-secondary';
      btnPlay.style.cssText = 'padding:3px 8px; font-size:11px;';
      btnPlay.textContent = '▶️ Play';
      btnPlay.addEventListener('click', () => playRecentVideo(v.url, v.filename));

      actions.appendChild(sizeEl);
      actions.appendChild(btnPlay);
      if (v.has_caption && v.caption_filename) {
        const btnCap = document.createElement('button');
        btnCap.type = 'button';
        btnCap.className = 'btn-secondary btn-copy-recent-caption';
        btnCap.style.cssText = 'padding:3px 8px; font-size:11px;';
        btnCap.textContent = '📋 Caption';
        btnCap.addEventListener('click', async () => {
          try {
            const capRes = await fetch(`/api/caption/${encodeURIComponent(v.caption_filename)}?t=${Date.now()}`, { cache: 'no-store' });
            const capData = await parseApiJson(capRes);
            if (capData.caption) {
              await safeCopyText(capData.caption);
              btnCap.textContent = '✅ Copied';
              setTimeout(() => { btnCap.textContent = '📋 Caption'; }, 1800);
            }
          } catch (capErr) {
            alert('Failed to load caption: ' + (capErr && capErr.message ? capErr.message : capErr));
          }
        });
        actions.appendChild(btnCap);
      }

      const btnSave = document.createElement('a');
      btnSave.href = v.url;
      btnSave.setAttribute('download', v.filename);
      btnSave.className = 'btn-primary';
      btnSave.style.cssText = 'padding:3px 8px; font-size:11px; text-decoration:none;';
      btnSave.textContent = '⬇️ Save';

      const btnDel = document.createElement('button');
      btnDel.type = 'button';
      btnDel.className = 'btn-secondary btn-delete-recent-video';
      btnDel.style.cssText = 'padding:3px 7px; font-size:11px; color:#fca5a5; border-color:rgba(248,113,113,0.35);';
      btnDel.title = 'Delete reel & paired caption';
      btnDel.textContent = '🗑️';
      btnDel.addEventListener('click', async () => {
        try {
          const delRes = await fetch(`/api/videos/${encodeURIComponent(v.filename)}`, { method: 'DELETE' });
          await parseApiJson(delRes);
          if (btnDownloadVideo && btnDownloadVideo.getAttribute('download') === v.filename) {
            if (videoOutputBox) videoOutputBox.style.display = 'none';
            if (finalVideoPlayer) {
              finalVideoPlayer.pause();
              finalVideoPlayer.removeAttribute('src');
              finalVideoPlayer.load();
            }
            if (centerVideoPlayer) {
              centerVideoPlayer.pause();
              centerVideoPlayer.removeAttribute('src');
              centerVideoPlayer.load();
              centerVideoPlayer.style.display = 'none';
            }
            if (btnToggleCenterVideo) btnToggleCenterVideo.style.display = 'none';
          }
          loadRecentVideos();
        } catch (delErr) {
          alert('Delete failed: ' + (delErr && delErr.message ? delErr.message : delErr));
        }
      });

      actions.appendChild(btnSave);
      actions.appendChild(btnDel);
      item.appendChild(nameEl);
      item.appendChild(actions);
      recentVideosList.appendChild(item);
    });
  } catch (err) {
    console.error("Failed to load recent videos:", err);
  }
}

const centerVideoPlayer = document.getElementById('center-video-player');
const btnToggleCenterVideo = document.getElementById('btn-toggle-center-video');

if (btnToggleCenterVideo && centerVideoPlayer) {
  btnToggleCenterVideo.addEventListener('click', () => {
    if (centerVideoPlayer.style.display === 'none') {
      centerVideoPlayer.style.display = 'block';
      safePlayVideo(centerVideoPlayer);
      btnToggleCenterVideo.innerText = '📱 Edit Template';
    } else {
      centerVideoPlayer.style.display = 'none';
      centerVideoPlayer.pause();
      btnToggleCenterVideo.innerText = '▶️ Watch Video';
    }
  });
}

window.playRecentVideo = function (url, filename) {
  showOutputVideo(url, filename);
  if (videoOutputBox && typeof videoOutputBox.scrollIntoView === 'function') {
    videoOutputBox.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }
};

function renderLibraryTab(videos) {
  const grid = document.getElementById('library-videos-grid');
  if (!grid) return;
  if (!Array.isArray(videos) || !videos.length) {
    grid.innerHTML = '<div class="panel" style="grid-column:1/-1; text-align:center; padding:32px; color:var(--text-muted);">No exported reels yet. Render a video in Classic, Pro 3D, or News Creator tab to see it here.</div>';
    return;
  }
  grid.innerHTML = '';
  videos.slice(0, 30).forEach(v => {
    const card = document.createElement('div');
    card.className = 'library-video-card';
    const title = document.createElement('div');
    title.style.cssText = 'font-size:12.5px; font-weight:800; color:#f8fafc; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;';
    title.title = v.filename;
    title.textContent = `🎬 ${v.filename}`;

    const vid = document.createElement('video');
    vid.controls = true;
    vid.preload = 'none';
    vid.playsInline = true;
    vid.src = v.url;

    const metaRow = document.createElement('div');
    metaRow.style.cssText = 'display:flex; justify-content:space-between; align-items:center; gap:6px; font-size:11px; color:#94a3b8;';
    metaRow.innerHTML = `<span>Size: ${v.size_mb} MB</span>`;

    const btnRow = document.createElement('div');
    btnRow.style.cssText = 'display:flex; flex-wrap:wrap; gap:6px;';

    const dl = document.createElement('a');
    dl.href = v.url;
    dl.setAttribute('download', v.filename);
    dl.className = 'btn-primary';
    dl.style.cssText = 'padding:5px 10px; font-size:11px; text-decoration:none;';
    dl.textContent = '⬇️ Download';
    btnRow.appendChild(dl);

    if (v.has_caption && v.caption_filename) {
      const capBtn = document.createElement('button');
      capBtn.type = 'button';
      capBtn.className = 'btn-secondary';
      capBtn.style.cssText = 'padding:5px 10px; font-size:11px;';
      capBtn.textContent = '📋 Copy Caption';
      capBtn.addEventListener('click', async () => {
        try {
          const res = await fetch(`/api/caption/${encodeURIComponent(v.caption_filename)}?t=${Date.now()}`, { cache: 'no-store' });
          const d = await parseApiJson(res);
          if (d.caption) {
            await safeCopyText(d.caption);
            capBtn.textContent = '✅ Copied';
            setTimeout(() => { capBtn.textContent = '📋 Copy Caption'; }, 1800);
          }
        } catch (err) {
          alert('Caption load failed: ' + (err.message || err));
        }
      });
      btnRow.appendChild(capBtn);
    }

    const delBtn = document.createElement('button');
    delBtn.type = 'button';
    delBtn.className = 'btn-secondary';
    delBtn.style.cssText = 'padding:5px 9px; font-size:11px; color:#fca5a5; border-color:rgba(248,113,113,0.35); margin-left:auto;';
    delBtn.textContent = '🗑️ Delete';
    delBtn.addEventListener('click', async () => {
      try {
        const res = await fetch(`/api/videos/${encodeURIComponent(v.filename)}`, { method: 'DELETE' });
        await parseApiJson(res);
        loadRecentVideos();
      } catch (err) {
        alert('Delete failed: ' + (err.message || err));
      }
    });
    btnRow.appendChild(delBtn);

    card.appendChild(title);
    card.appendChild(vid);
    card.appendChild(metaRow);
    card.appendChild(btnRow);
    grid.appendChild(card);
  });
}

// ==========================================================================
// PWA INSTALLATION & MOBILE APP NAVIGATION
// ==========================================================================
let deferredInstallPrompt = null;
const btnInstallPwa = document.getElementById('btn-install-pwa');

window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  deferredInstallPrompt = e;
  if (btnInstallPwa) {
    btnInstallPwa.style.display = 'inline-flex';
  }
});

if (btnInstallPwa) {
  btnInstallPwa.addEventListener('click', async () => {
    if (deferredInstallPrompt) {
      deferredInstallPrompt.prompt();
      const { outcome } = await deferredInstallPrompt.userChoice;
      console.log('PWA install outcome:', outcome);
      deferredInstallPrompt = null;
      btnInstallPwa.style.display = 'none';
    } else {
      alert("To install FondPeace Studio as a standalone desktop/phone app, tap your browser's menu (⋮ or ⋯) and select 'Install FondPeace Studio' or 'Add to Home Screen'!");
    }
  });
}

// Mobile Bottom Navigation Tabs (Responsive Device Navigation)
const navTabs = document.querySelectorAll('.mobile-bottom-nav .nav-tab');
const panels = {
  'panel-trending': document.getElementById('panel-trending'),
  'panel-preview': document.getElementById('panel-preview'),
  'panel-studio': document.getElementById('panel-studio'),
  'recent-videos-section': document.getElementById('recent-videos-section')
};

// Default active tab on mobile/tablet
if (panels['panel-trending']) {
  panels['panel-trending'].classList.add('tab-active');
}

function activateMobileTab(targetId, { smoothScroll = true } = {}) {
  const behavior = smoothScroll ? 'smooth' : 'auto';
  if (targetId === 'recent-videos-section') {
    if (window.innerWidth <= 991) {
      const studioNav = document.querySelector('.nav-tab[data-target="recent-videos-section"]');
      navTabs.forEach(t => t.classList.remove('active'));
      if (studioNav) studioNav.classList.add('active');
      Object.values(panels).forEach(p => p && p.classList.remove('tab-active'));
      if (panels['panel-studio']) {
        panels['panel-studio'].classList.add('tab-active');
      }
    }
    const rvs = document.getElementById('recent-videos-section');
    if (rvs) rvs.scrollIntoView({ behavior });
    return;
  }

  if (!panels[targetId]) return;
  const navBtn = document.querySelector(`.nav-tab[data-target="${targetId}"]`);
  if (navBtn) {
    navTabs.forEach(t => t.classList.remove('active'));
    navBtn.classList.add('active');
  }
  Object.values(panels).forEach(p => p && p.classList.remove('tab-active'));
  panels[targetId].classList.add('tab-active');
  if (targetId === 'panel-preview') {
    renderBrandingPreview();
  }
  if (window.innerWidth <= 991) {
    window.scrollTo({ top: 0, behavior });
  }
}

function applyHashRoute() {
  const hash = (window.location.hash || '').toLowerCase();
  if (hash === '#pro-studio') {
    switchWorkspaceTab('pro-studio', { updateHash: false });
    return;
  }
  if (hash === '#news-creator') {
    switchWorkspaceTab('news-creator', { updateHash: false });
    return;
  }
  if (hash === '#library') {
    switchWorkspaceTab('library', { updateHash: false });
    return;
  }
  if (hash === '#showcase') {
    switchWorkspaceTab('showcase', { updateHash: false });
    return;
  }
  switchWorkspaceTab('classic', { updateHash: false });
  const routeMap = {
    '#trending': 'panel-trending',
    '#preview': 'panel-preview',
    '#studio': 'panel-studio',
    '#videos': 'recent-videos-section',
  };
  const targetId = routeMap[hash];
  if (targetId) {
    activateMobileTab(targetId, { smoothScroll: false });
  }
}

// ==========================================================================
// DEDICATED PRO 3D & MULTI-FORMAT STUDIO TAB (/#pro-studio)
// ==========================================================================
function cloneSelectOptions(srcEl, dstEl) {
  if (!srcEl || !dstEl) return;
  dstEl.innerHTML = srcEl.innerHTML;
  dstEl.value = srcEl.value;
}

function renderSyncedStoryboardStrip(scenes) {
  ['pro-scene-sync-strip', 'classic-scene-sync-strip'].forEach(stripId => {
    const strip = document.getElementById(stripId);
    if (!strip) return;
    if (!Array.isArray(scenes) || !scenes.length) {
      strip.style.display = 'none';
      strip.innerHTML = '';
      return;
    }
    strip.style.display = 'grid';
    strip.innerHTML = scenes.slice(0, 6).map((sc, i) => `
      <div style="background:rgba(255,255,255,0.04); border:1px solid var(--border-color); border-radius:8px; padding:6px 8px; font-size:10.5px;">
        <div style="font-weight:800; color:#fbbf24;">S${sc.index || (i + 1)} · ${String(sc.headline || '').replace(/</g,'&lt;')}</div>
        <div style="color:var(--text-muted); margin-top:2px; line-height:1.3;">${String(sc.vo_line || sc.sub_text || '').replace(/</g,'&lt;')}</div>
      </div>
    `).join('');
  });
}

function syncProStudioFromMain() {
  const curEng = selectVisualEngine ? selectVisualEngine.value : 'classic';
  const curBg = selectBgTheme ? selectBgTheme.value : 'claude-paper';
  document.querySelectorAll('.pro-format-card[data-engine]').forEach(card => {
    card.classList.toggle('active', card.dataset.engine === curEng);
  });
  const badge = ENGINE_BADGE_LABELS[curEng] || '🖥️ CLASSIC DEFAULT';
  const proBadge = document.getElementById('pro-active-format-badge');
  const proTitle = document.getElementById('pro-selected-format-title');
  const proDesc = document.getElementById('pro-selected-format-desc');
  if (proBadge) proBadge.textContent = badge;
  if (proTitle) proTitle.textContent = badge;
  if (proDesc) proDesc.textContent = ENGINE_DESCRIPTIONS[curEng] || '';

  const pairs = [
    [selectBgTheme, 'pro-select-bg-theme'],
    [selectVoice, 'pro-select-voice'],
    [selectScriptLang, 'pro-select-script-lang'],
    [selectEmotion, 'pro-select-emotion'],
    [selectMascotMode, 'pro-select-mascot-mode'],
    [selectFxPreset, 'pro-select-fx-preset'],
    [selectCaptionStyle, 'pro-select-caption-style'],
  ];
  pairs.forEach(([src, dstId]) => {
    const dst = document.getElementById(dstId);
    if (src && dst && dst.value !== src.value) dst.value = src.value;
  });

  const pBrandChk = document.getElementById('pro-brand-enabled-check');
  const pBrandTxt = document.getElementById('pro-brand-text-input');
  const pAudioChk = document.getElementById('pro-audio-fx-check');
  const pDlChk = document.getElementById('pro-sync-downloads-check');
  const pScript = document.getElementById('pro-script-textarea');
  const pTarget = document.getElementById('pro-target-pill');

  if (pBrandChk && brandEnabledCheck) pBrandChk.checked = brandEnabledCheck.checked;
  if (pBrandTxt && brandTextInput) pBrandTxt.value = brandTextInput.value;
  if (pAudioChk && audioFxCheck) pAudioChk.checked = audioFxCheck.checked;
  if (pDlChk && syncDownloadsCheck) pDlChk.checked = syncDownloadsCheck.checked;
  if (pScript && scriptTextarea && document.activeElement !== pScript) pScript.value = scriptTextarea.value;
  syncProTargetDropdown();
  syncProTargetPillAndSelect();
}

function switchWorkspaceTab(tabName, { updateHash = true } = {}) {
  const validTabs = ['classic', 'pro-studio', 'news-creator', 'library', 'showcase'];
  const activeTab = validTabs.includes(tabName) ? tabName : 'classic';
  const isPro = activeTab === 'pro-studio';
  const isNews = activeTab === 'news-creator';
  const isLibrary = activeTab === 'library';
  const isShowcase = activeTab === 'showcase';
  const isClassic = activeTab === 'classic';

  const classicWrap = document.getElementById('classic-studio-wrap');
  const proWrap = document.getElementById('pro-studio-view');
  const newsWrap = document.getElementById('news-studio-view');
  const libraryWrap = document.getElementById('library-studio-view');
  const showcaseWrap = document.getElementById('showcase-studio-view');
  const btnClassic = document.getElementById('tab-btn-classic');
  const btnPro = document.getElementById('tab-btn-pro');
  const btnNews = document.getElementById('tab-btn-news');
  const btnLibrary = document.getElementById('tab-btn-library');
  const btnShowcase = document.getElementById('tab-btn-showcase');
  const btnPopout = document.getElementById('btn-popout-tab');

  if (classicWrap) classicWrap.style.display = isClassic ? '' : 'none';
  if (proWrap) proWrap.style.display = isPro ? 'flex' : 'none';
  if (newsWrap) newsWrap.style.display = isNews ? 'flex' : 'none';
  if (libraryWrap) libraryWrap.style.display = isLibrary ? 'flex' : 'none';
  if (showcaseWrap) showcaseWrap.style.display = isShowcase ? 'flex' : 'none';
  if (btnClassic) btnClassic.classList.toggle('active', isClassic);
  if (btnPro) btnPro.classList.toggle('active', isPro);
  if (btnNews) btnNews.classList.toggle('active', isNews);
  if (btnLibrary) btnLibrary.classList.toggle('active', isLibrary);
  if (btnShowcase) btnShowcase.classList.toggle('active', isShowcase);

  // Show Classic/Pro engine & desk BG pills only on Classic & Pro tabs
  const showEngineBar = isClassic || isPro;
  document.querySelectorAll('#top-mode-bar .top-mode-group').forEach(g => {
    g.style.display = showEngineBar ? '' : 'none';
  });

  // Pause background video playback cleanly when leaving a tab
  if (!isClassic) {
    if (finalVideoPlayer) finalVideoPlayer.pause();
    if (centerVideoPlayer) centerVideoPlayer.pause();
  }
  if (!isPro) {
    const pv = document.getElementById('pro-video-player');
    if (pv) pv.pause();
  }
  if (!isNews) {
    const ns = document.getElementById('news-source-player');
    const nv = document.getElementById('news-video-player');
    if (ns) ns.pause();
    if (nv) nv.pause();
  }
  if (isLibrary) {
    loadRecentVideos();
  }
  if (isShowcase) {
    const sf = document.getElementById('showcase-iframe');
    if (sf && !sf.getAttribute('src')) {
      sf.src = '/caption-showcase';
    }
  }

  const targetHash = isClassic ? '' : `#${activeTab}`;
  const tabLabel = isNews
    ? 'News & Creator Reel'
    : isPro
      ? '3D & Pro Formats'
      : isLibrary
        ? 'Video Library'
        : isShowcase
          ? 'Caption Showcase'
          : 'Classic Video Studio';
  if (btnPopout) {
    const exactUrl = new URL(targetHash ? `/${targetHash}` : '/', window.location.origin).href;
    btnPopout.href = exactUrl;
    btnPopout.title = `Open ${tabLabel} in Chrome browser (${exactUrl})`;
  }

  const mobileTargetTab = document.querySelector(`.mobile-bottom-nav .nav-tab[data-workspace-tab="${activeTab}"]`);
  if (mobileTargetTab && !isClassic) {
    navTabs.forEach(t => t.classList.remove('active'));
    mobileTargetTab.classList.add('active');
  }
  if (isPro) syncProStudioFromMain();
  if (updateHash && window.location.hash !== targetHash) {
    history.replaceState(null, '', targetHash || window.location.pathname);
  }
}

function syncProTargetDropdown() {
  const sel = document.getElementById('pro-select-target');
  if (!sel) return;
  const prev = sel.value;
  sel.innerHTML = '';
  const ph = document.createElement('option');
  ph.value = '';
  ph.textContent = '🎯 Quick Pick Target...';
  sel.appendChild(ph);

  const packOpt = document.createElement('option');
  packOpt.value = 'studio:uiux-18';
  packOpt.textContent = '🏢 18 UI/UX Design Tower (studio:uiux-18)';
  sel.appendChild(packOpt);

  (currentTrendingList || []).forEach(r => {
    const key = getTargetKey(r);
    if (!key || key === 'studio/uiux-18-craft' || key === 'studio:uiux-18') return;
    const opt = document.createElement('option');
    opt.value = key;
    opt.textContent = `${r.source_type === 'website' ? '🌐' : '📦'} ${r.title || r.name}`;
    sel.appendChild(opt);
  });

  if (currentRepo) {
    const curKey = currentRepo.craft_pack === 'uiux-18' ? 'studio:uiux-18' : getTargetKey(currentRepo);
    if (curKey && Array.from(sel.options).some(o => o.value === curKey)) {
      sel.value = curKey;
      return;
    }
  }
  if (prev && Array.from(sel.options).some(o => o.value === prev)) {
    sel.value = prev;
  }
}

function syncProTargetPillAndSelect() {
  const pTarget = document.getElementById('pro-target-pill');
  const pSel = document.getElementById('pro-select-target');
  if (pTarget && currentRepo) {
    const label = (currentRepo.source_type === 'website' && currentRepo.url) ? currentRepo.url : currentRepo.name;
    pTarget.textContent = `🎯 Target: ${label}`;
  }
  if (pSel && currentRepo) {
    const curKey = currentRepo.craft_pack === 'uiux-18' ? 'studio:uiux-18' : getTargetKey(currentRepo);
    if (curKey && Array.from(pSel.options).some(o => o.value === curKey)) {
      pSel.value = curKey;
    }
  }
}

(function initProStudioTab() {
  const btnClassic = document.getElementById('tab-btn-classic');
  const btnPro = document.getElementById('tab-btn-pro');
  const btnBack = document.getElementById('pro-btn-back-classic');
  if (btnClassic) btnClassic.addEventListener('click', () => switchWorkspaceTab('classic'));
  if (btnPro) btnPro.addEventListener('click', () => switchWorkspaceTab('pro-studio'));
  if (btnBack) btnBack.addEventListener('click', () => switchWorkspaceTab('classic'));
  window.addEventListener('hashchange', applyHashRoute);

  cloneSelectOptions(selectBgTheme, document.getElementById('pro-select-bg-theme'));
  cloneSelectOptions(selectVoice, document.getElementById('pro-select-voice'));
  cloneSelectOptions(selectScriptLang, document.getElementById('pro-select-script-lang'));
  cloneSelectOptions(selectEmotion, document.getElementById('pro-select-emotion'));
  cloneSelectOptions(selectMascotMode, document.getElementById('pro-select-mascot-mode'));
  cloneSelectOptions(selectFxPreset, document.getElementById('pro-select-fx-preset'));
  cloneSelectOptions(selectCaptionStyle, document.getElementById('pro-select-caption-style'));

  const bindMirror = (proId, mainEl, onSync) => {
    const el = document.getElementById(proId);
    if (!el || !mainEl) return;
    el.addEventListener('change', () => {
      mainEl.value = el.value;
      mainEl.dispatchEvent(new Event('change'));
      if (onSync) onSync();
    });
  };
  bindMirror('pro-select-bg-theme', selectBgTheme);
  bindMirror('pro-select-voice', selectVoice);
  bindMirror('pro-select-script-lang', selectScriptLang);
  bindMirror('pro-select-emotion', selectEmotion);
  bindMirror('pro-select-mascot-mode', selectMascotMode);
  bindMirror('pro-select-fx-preset', selectFxPreset);
  bindMirror('pro-select-caption-style', selectCaptionStyle);

  const pBrandChk = document.getElementById('pro-brand-enabled-check');
  const pBrandTxt = document.getElementById('pro-brand-text-input');
  const pAudioChk = document.getElementById('pro-audio-fx-check');
  const pDlChk = document.getElementById('pro-sync-downloads-check');
  const pScript = document.getElementById('pro-script-textarea');

  if (pBrandChk && brandEnabledCheck) {
    pBrandChk.addEventListener('change', () => {
      brandEnabledCheck.checked = pBrandChk.checked;
      brandEnabledCheck.dispatchEvent(new Event('change'));
    });
  }
  if (pBrandTxt && brandTextInput) {
    pBrandTxt.addEventListener('input', () => {
      brandTextInput.value = pBrandTxt.value;
      brandTextInput.dispatchEvent(new Event('input'));
    });
  }
  if (pAudioChk && audioFxCheck) {
    pAudioChk.addEventListener('change', () => {
      audioFxCheck.checked = pAudioChk.checked;
      saveStudioPrefs();
    });
  }
  ['pro-select-aspect-ratio', 'pro-select-cut-pace', 'pro-enhance-assets-check'].forEach(pid => {
    const pe = document.getElementById(pid);
    if (pe) pe.addEventListener('change', saveStudioPrefs);
  });
  if (pDlChk && syncDownloadsCheck) {
    pDlChk.addEventListener('change', () => {
      syncDownloadsCheck.checked = pDlChk.checked;
      saveStudioPrefs();
    });
  }
  if (pScript && scriptTextarea) {
    pScript.addEventListener('input', () => {
      scriptTextarea.value = pScript.value;
      scriptTextarea.dispatchEvent(new Event('input'));
    });
  }

  document.querySelectorAll('.pro-format-card[data-engine]').forEach(card => {
    card.addEventListener('click', () => {
      const nextEng = card.dataset.engine || 'classic';
      if (selectVisualEngine) {
        selectVisualEngine.value = nextEng;
        selectVisualEngine.dispatchEvent(new Event('change'));
      }
      syncProStudioFromMain();
    });
  });

  const pImportBtn = document.getElementById('pro-btn-import');
  const pImportInp = document.getElementById('pro-custom-input');
  const mainCustomInp = document.getElementById('custom-repo-input');
  const mainLoadBtn = document.getElementById('btn-load-custom');
  if (pImportBtn && pImportInp && mainCustomInp && mainLoadBtn) {
    pImportBtn.addEventListener('click', () => {
      if (!pImportInp.value.trim()) return;
      mainCustomInp.value = pImportInp.value.trim();
      mainLoadBtn.click();
      setTimeout(syncProStudioFromMain, 900);
    });
    pImportInp.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        pImportBtn.click();
      }
    });
  }

  const pSelectTarget = document.getElementById('pro-select-target');
  if (pSelectTarget) {
    pSelectTarget.addEventListener('change', () => {
      const val = (pSelectTarget.value || '').trim();
      if (!val) return;
      if (val === 'studio:uiux-18') {
        const uiuxBtn = document.getElementById('pro-btn-preset-uiux18');
        if (uiuxBtn) uiuxBtn.click();
        return;
      }
      const match = (currentTrendingList || []).find(r => getTargetKey(r) === val);
      if (match) {
        const card = document.querySelector(`[data-repo-name="${CSS.escape(val)}"]`);
        if (card) {
          document.querySelectorAll('.repo-card').forEach(c => c.classList.remove('active'));
          card.classList.add('active');
        }
        if (match.source_type === 'website') setScriptMode('promo', false);
        selectRepo(match);
      } else if (mainCustomInp && mainLoadBtn) {
        mainCustomInp.value = val;
        mainLoadBtn.click();
      }
    });
  }

  const pCopyCapBtn = document.getElementById('pro-btn-copy-caption');
  if (pCopyCapBtn) {
    pCopyCapBtn.addEventListener('click', async () => {
      const txt = captionTextarea ? captionTextarea.value.trim() : '';
      if (!txt) return;
      await safeCopyText(txt);
      const orig = pCopyCapBtn.innerText;
      pCopyCapBtn.innerText = '✅ Copied!';
      setTimeout(() => { pCopyCapBtn.innerText = orig; }, 1800);
    });
  }

  const pRegenBtn = document.getElementById('pro-btn-regen-script');
  if (pRegenBtn && btnRegenScript) {
    pRegenBtn.addEventListener('click', () => {
      btnRegenScript.click();
      setTimeout(syncProStudioFromMain, 900);
    });
  }

  const pRenderBtn = document.getElementById('pro-btn-render');
  if (pRenderBtn) {
    pRenderBtn.addEventListener('click', () => {
      if (!currentRepo) {
        alert("Pehle upar se GitHub Repo ya Website URL load karein (Load Target), ya Classic tab me koi trending repo select karein.");
        return;
      }
      pRenderBtn.disabled = true;
      pRenderBtn.innerText = "⏳ Rendering in Progress...";
      const pCard = document.getElementById('pro-progress-card');
      const pOut = document.getElementById('pro-video-output-box');
      if (pCard) pCard.style.display = 'block';
      if (pOut) pOut.style.display = 'none';
      startReelRender('pro-studio');
    });
  }

  if (selectVisualEngine) {
    selectVisualEngine.addEventListener('change', syncProStudioFromMain);
  }
  if (selectBgTheme) {
    selectBgTheme.addEventListener('change', syncProStudioFromMain);
  }
  syncProStudioFromMain();
  applyHashRoute();
})();

navTabs.forEach(tab => {
  tab.addEventListener('click', () => {
    const wsTab = tab.getAttribute('data-workspace-tab');
    if (wsTab) {
      switchWorkspaceTab(wsTab);
      navTabs.forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return;
    }
    const targetId = tab.getAttribute('data-target');
    if (targetId) {
      switchWorkspaceTab('classic');
      activateMobileTab(targetId, { smoothScroll: true });
    }
  });
});

// Service Worker Registration for Offline App Mode (Root Scope)
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js', { scope: '/', updateViaCache: 'none' })
      .then((reg) => {
        if (reg && typeof reg.update === 'function') reg.update();
      })
      .catch(err => {
        console.log('SW registration error:', err);
      });
  });
}

// Mobile Toast Notification Helper
function showMobileToast(msg) {
  const toast = document.getElementById('mobile-toast');
  if (!toast) return;
  toast.innerText = msg;
  toast.style.display = 'block';
  clearTimeout(window._toastTimeout);
  window._toastTimeout = setTimeout(() => {
    toast.style.display = 'none';
  }, 2800);
}

// Function to switch tab programmatically on mobile
function switchToMobileTab(tabId) {
  if (window.innerWidth > 991) return;
  activateMobileTab(tabId, { smoothScroll: true });
}

// ==========================================================================
// MULTI-DEVICE & LAN MOBILE CONNECT MODAL
// ==========================================================================
const btnConnectMobile = document.getElementById('btn-connect-mobile');
const deviceModal = document.getElementById('device-connect-modal');
const btnCloseDeviceModal = document.getElementById('btn-close-device-modal');
const lanUrlText = document.getElementById('lan-url-text');
const btnCopyLanUrl = document.getElementById('btn-copy-lan-url');
const qrContainer = document.getElementById('lan-qrcode-container');

async function openDeviceConnectModal() {
  if (!deviceModal) return;
  deviceModal.style.display = 'flex';

  try {
    const res = await fetch('/api/network-info');
    const data = await res.json();
    const url = data.lan_url || `http://${window.location.hostname}:8000`;

    if (lanUrlText) lanUrlText.innerText = url;

    // Render QR code
    if (qrContainer) {
      const qrApiUrl = `https://api.qrserver.com/v1/create-qr-code/?size=180x180&data=${encodeURIComponent(url)}&bgcolor=ffffff&color=090d16&margin=1`;
      qrContainer.innerHTML = `<img src="${qrApiUrl}" alt="Scan QR Code" width="180" height="180" style="display:block; border-radius:8px;" onerror="this.onerror=null; this.src='https://chart.googleapis.com/chart?chs=180x180&cht=qr&chl=' + encodeURIComponent('${url}');">`;
    }
  } catch (err) {
    if (lanUrlText) lanUrlText.innerText = window.location.origin;
  }
}

if (btnConnectMobile) {
  btnConnectMobile.addEventListener('click', openDeviceConnectModal);
}

if (btnCloseDeviceModal) {
  btnCloseDeviceModal.addEventListener('click', () => {
    deviceModal.style.display = 'none';
  });
}

if (deviceModal) {
  deviceModal.addEventListener('click', (e) => {
    if (e.target === deviceModal) {
      deviceModal.style.display = 'none';
    }
  });
}

if (btnCopyLanUrl) {
  btnCopyLanUrl.addEventListener('click', async () => {
    const text = lanUrlText ? lanUrlText.innerText : '';
    if (!text) return;
    await safeCopyText(text);
    const orig = btnCopyLanUrl.innerText;
    btnCopyLanUrl.innerText = '✅ Copied!';
    setTimeout(() => { btnCopyLanUrl.innerText = orig; }, 2000);
  });
}



// ==========================================================================
// TAB 3: NEWS & CREATOR COMMENTARY REEL STUDIO CONTROLLER (/#news-creator)
// ==========================================================================
(function initNewsCreatorStudio() {
  const btnTabNews = document.getElementById('tab-btn-news');
  const btnTabLibrary = document.getElementById('tab-btn-library');
  const btnTabShowcase = document.getElementById('tab-btn-showcase');
  const btnBackClassic = document.getElementById('news-btn-back-classic');
  const btnLibBack = document.getElementById('library-btn-back-classic');
  const btnLibRefresh = document.getElementById('library-btn-refresh');
  const btnShowcaseBack = document.getElementById('showcase-btn-back-classic');
  if (btnTabNews) btnTabNews.addEventListener('click', () => switchWorkspaceTab('news-creator'));
  if (btnTabLibrary) btnTabLibrary.addEventListener('click', () => switchWorkspaceTab('library'));
  if (btnTabShowcase) btnTabShowcase.addEventListener('click', () => switchWorkspaceTab('showcase'));
  if (btnBackClassic) btnBackClassic.addEventListener('click', () => switchWorkspaceTab('classic'));
  if (btnLibBack) btnLibBack.addEventListener('click', () => switchWorkspaceTab('classic'));
  if (btnShowcaseBack) btnShowcaseBack.addEventListener('click', () => switchWorkspaceTab('classic'));
  if (btnLibRefresh) btnLibRefresh.addEventListener('click', () => loadRecentVideos());

  const localSel = document.getElementById('news-local-video-select');
  const btnRefresh = document.getElementById('news-btn-refresh-videos');
  const fileInp = document.getElementById('news-video-file-input');
  const fitSel = document.getElementById('news-fit-mode');
  const videoMetaEl = document.getElementById('news-video-meta');
  const topicInp = document.getElementById('news-topic-input');
  const creditInp = document.getElementById('news-credit-input');
  const btnAnalyze = document.getElementById('news-btn-analyze');
  const themeGrid = document.getElementById('news-theme-grid');
  const activeThemeBadge = document.getElementById('news-active-theme-badge');

  const insetDropzone = document.getElementById('news-inset-dropzone');
  const insetDropCircleImg = document.getElementById('news-inset-drop-circle-img');
  const insetDropPlaceholder = document.getElementById('news-inset-drop-placeholder');
  const insetGallery = document.getElementById('news-inset-gallery');
  const showInsetChk = document.getElementById('news-show-inset-check');
  const insetFileInp = document.getElementById('news-inset-file-input');
  const insetUrlInp = document.getElementById('news-inset-url-input');
  const shapePillsWrap = document.getElementById('news-shape-pills');
  const insetSizeSlider = document.getElementById('news-inset-size-slider');
  const insetSizeVal = document.getElementById('news-inset-size-val');
  const arrowPillsWrap = document.getElementById('news-arrow-pills');
  const arrowCurveSlider = document.getElementById('news-arrow-curve-slider');
  const arrowCurveVal = document.getElementById('news-arrow-curve-val');
  const arrowRotSlider = document.getElementById('news-arrow-rot-slider');
  const arrowRotVal = document.getElementById('news-arrow-rot-val');
  const arrowScaleSlider = document.getElementById('news-arrow-scale-slider');
  const arrowScaleVal = document.getElementById('news-arrow-scale-val');
  const btnArrowFlip = document.getElementById('news-btn-arrow-flip');
  const textDragModeWrap = document.getElementById('news-text-drag-mode');
  const btnResetLayout = document.getElementById('news-btn-reset-layout');

  const wmInp = document.getElementById('news-watermark-input');
  const showWmChk = document.getElementById('news-show-wm-check');
  const wmPosSel = document.getElementById('news-wm-pos-select');
  const wmBgSel = document.getElementById('news-wm-bg-select');
  const wmBgColorInp = document.getElementById('news-wm-bg-color');
  const wmLogoDrop = document.getElementById('news-wm-logo-dropzone');
  const wmLogoFileInp = document.getElementById('news-wm-logo-file');
  const wmLogoLabel = document.getElementById('news-wm-logo-label');
  const btnClearLogo = document.getElementById('news-btn-clear-logo');
  const wmScaleSlider = document.getElementById('news-wm-scale-slider');
  const wmScaleVal = document.getElementById('news-wm-scale-val');
  const pvWmLogo = document.getElementById('news-pv-wm-logo');
  const topBannerInp = document.getElementById('news-top-banner-input');
  const kickerInp = document.getElementById('news-kicker-input');
  const highlightInp = document.getElementById('news-highlight-input');
  const headlineInp = document.getElementById('news-headline-input');
  const quoteInp = document.getElementById('news-quote-input');
  const capTextarea = document.getElementById('news-caption-textarea');
  const btnCopyCap = document.getElementById('news-btn-copy-caption');
  const syncDlChk = document.getElementById('news-sync-downloads-check');
  const btnRenderNews = document.getElementById('news-btn-render');

  const liveStage = document.getElementById('news-live-stage');
  const phoneFrame = document.getElementById('news-phone-frame');
  const demoStage = document.getElementById('news-engine-demo-stage');
  const previewModePillsWrap = document.getElementById('news-preview-mode-pills');
  const srcPlayer = document.getElementById('news-source-player');
  const videoCtrlBar = document.getElementById('news-video-controls-bar');
  const btnPlayPause = document.getElementById('news-btn-play-pause');
  const btnMute = document.getElementById('news-btn-mute');
  const videoSeekInp = document.getElementById('news-video-seek');
  const videoTimeEl = document.getElementById('news-video-time');
  const pvWm = document.getElementById('news-pv-watermark');
  const pvWmText = document.getElementById('news-pv-watermark-text');
  const pvScrim = document.getElementById('news-scrim-bottom');
  const scrimColorPillsWrap = document.getElementById('news-scrim-color-pills');
  const scrimHSlider = document.getElementById('news-scrim-h-slider');
  const scrimHVal = document.getElementById('news-scrim-h-val');
  const scrimWSlider = document.getElementById('news-scrim-w-slider');
  const scrimWVal = document.getElementById('news-scrim-w-val');
  const scrimOpSlider = document.getElementById('news-scrim-op-slider');
  const scrimOpVal = document.getElementById('news-scrim-op-val');
  const pvTopBanner = document.getElementById('news-pv-top-banner');
  const pvTopBannerPill = document.getElementById('news-pv-top-banner-pill');
  const pvKicker = document.getElementById('news-pv-kicker');
  const pvArrow = document.getElementById('news-pv-arrow');
  const pvInsetWrap = document.getElementById('news-pv-inset-wrap');
  const pvInsetImg = document.getElementById('news-pv-inset-img');
  const pvInsetEmpty = document.getElementById('news-pv-inset-empty');
  const pvHighlight = document.getElementById('news-pv-highlight');
  const pvHeadline = document.getElementById('news-pv-headline');
  const pvQuote = document.getElementById('news-pv-quote');

  const progCard = document.getElementById('news-progress-card');
  const progStep = document.getElementById('news-progress-step');
  const progPct = document.getElementById('news-progress-pct');
  const progFill = document.getElementById('news-progress-bar-fill');
  const progDet = document.getElementById('news-progress-detail');
  const outBox = document.getElementById('news-video-output-box');
  const outDl = document.getElementById('news-btn-download');
  const outPlayer = document.getElementById('news-video-player');

  if (!liveStage || !localSel) return;

  let currentThemeId = 'crimson_pulse';
  let currentVideoPath = '';
  let currentInsetUrl = '';
  let currentWmLogoUrl = '';
  let themeList = [];
  let suggestedImages = [];

  // Interactive geometry state synced 1:1 with 1080x1920 render
  let insetShape = 'circle';
  let insetSizePx = 356;
  let insetXPct = null;
  let insetYPct = null;

  let arrowStyle = 'arc_45';
  let arrowXPct = 40.74;
  let arrowYPct = 57.81;
  let arrowRotate = 0;
  let arrowScale = 1.0;
  let arrowFlip = false;
  let arrowCurve = 0;

  let wmXPct = null;
  let wmYPct = 3.96;
  let wmScale = 1.0;

  let scrimColor = 'black'; // 'black' | 'white' | 'none'
  let scrimXPct = null;
  let scrimYPct = null;
  let scrimWPct = 100;
  let scrimHPct = 43.75;
  let scrimOpacity = 1.0;

  let textDragMode = 'group'; // 'group' | 'single'
  let hasCustomTextDrag = false;
  let newsSourceMode = 'url'; // 'url' | 'video'
  let newsPreviewMode = 'auto'; // 'auto' | 'video' | 'demo'
  let activeNewsRepoObj = null;
  let newsTrendingItems = [];
  let lastResearchedUrl = '';
  const DEFAULT_TEXT_POS = {
    topBanner: { x: 5.56, y: 8.44 },
    kicker: { x: 5.56, y: 63.44 },
    highlight: { x: 5.56, y: 68.65 },
    headline: { x: 5.56, y: 73.44 },
    quote: { x: 5.56, y: 81.15 },
  };
  let textPositions = {
    topBanner: { ...DEFAULT_TEXT_POS.topBanner },
    kicker: { ...DEFAULT_TEXT_POS.kicker },
    highlight: { ...DEFAULT_TEXT_POS.highlight },
    headline: { ...DEFAULT_TEXT_POS.headline },
    quote: { ...DEFAULT_TEXT_POS.quote },
  };
  function resetTextPositions() {
    hasCustomTextDrag = false;
    Object.keys(DEFAULT_TEXT_POS).forEach((k) => {
      textPositions[k] = { ...DEFAULT_TEXT_POS[k] };
    });
  }

  function computeArrowheadPaths(x2, y2, dx, dy, strokeColor = 'currentColor', strokeWidth = 8) {
    const mag = Math.hypot(dx, dy) || 1.0;
    const ux = dx / mag;
    const uy = dy / mag;
    const px = -uy;
    const py = ux;
    const headLen = 32.0;
    const wing = 22.0;
    const lx = x2 - ux * headLen + px * wing;
    const ly = y2 - uy * headLen + py * wing;
    const rx = x2 - ux * headLen - px * wing;
    const ry = y2 - uy * headLen - py * wing;
    return `<path d="M ${lx.toFixed(1)} ${ly.toFixed(1)} L ${x2.toFixed(1)} ${y2.toFixed(1)} L ${rx.toFixed(1)} ${ry.toFixed(1)}" stroke="${strokeColor}" stroke-width="${strokeWidth}" stroke-linecap="round" stroke-linejoin="round"/>`;
  }

  function buildArrowSvgMarkup(style, curve = 0, strokeColor = 'currentColor') {
    const st = String(style || 'arc_45').trim().toLowerCase();
    if (st === 'none') return '';
    const cv = Math.max(-100, Math.min(100, Number(curve) || 0));
    const bend = cv * 1.35;

    if (st === 'straight_clean') {
      const x1 = 18, y1 = 190, x2 = 188, y2 = 44;
      if (Math.abs(cv) < 1.5) {
        const head = computeArrowheadPaths(x2, y2, x2 - x1, y2 - y1, strokeColor, 9);
        return `<path d="M ${x1} ${y1} L ${x2} ${y2}" stroke="${strokeColor}" stroke-width="9" stroke-linecap="round"/>${head}`;
      }
      const cx = 103 - bend * 0.75;
      const cy = 117 - bend * 0.85;
      const head = computeArrowheadPaths(x2, y2, x2 - cx, y2 - cy, strokeColor, 9);
      return `<path d="M ${x1} ${y1} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2} ${y2}" stroke="${strokeColor}" stroke-width="9" stroke-linecap="round"/>${head}`;
    }
    if (st === 'tight_swoosh') {
      const x1 = 16, y1 = 196, x2 = 192, y2 = 52;
      const c1x = 18 - bend * 0.35, c1y = 110 - bend * 0.5;
      const c2x = 92 - bend * 0.45, c2y = 40 - bend * 0.65;
      const head = computeArrowheadPaths(x2, y2, x2 - c2x, y2 - c2y, strokeColor, 9);
      return `<path d="M ${x1} ${y1} C ${c1x.toFixed(1)} ${c1y.toFixed(1)} ${c2x.toFixed(1)} ${c2y.toFixed(1)} ${x2} ${y2}" stroke="${strokeColor}" stroke-width="9" stroke-linecap="round"/>${head}`;
    }
    if (st === 'double_curve') {
      const x1 = 12, y1 = 198, x2 = 192, y2 = 48;
      const c1x = 70 + bend * 0.4, c1y = 202 + bend * 0.35;
      const c2x = 104 - bend * 0.55, c2y = 68 - bend * 0.6;
      const head = computeArrowheadPaths(x2, y2, x2 - c2x, y2 - c2y, strokeColor, 8);
      return `<path d="M ${x1} ${y1} C ${c1x.toFixed(1)} ${c1y.toFixed(1)} ${c2x.toFixed(1)} ${c2y.toFixed(1)} ${x2} ${y2}" stroke="${strokeColor}" stroke-width="8" stroke-linecap="round"/>${head}`;
    }
    if (st === 'hand_drawn') {
      const x1 = 16, y1 = 196, x2 = 190, y2 = 48;
      const cx = 68 - bend * 0.45, cy = 42 - bend * 0.45;
      const head = computeArrowheadPaths(x2, y2, x2 - cx, y2 - cy, strokeColor, 8);
      return `<path d="M ${x1} ${y1} Q ${(28 - bend * 0.15).toFixed(1)} ${(118 - bend * 0.15).toFixed(1)} 82 126 Q 48 156 54 110 Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2} ${y2}" stroke="${strokeColor}" stroke-width="8" stroke-linecap="round"/>${head}`;
    }
    if (st === 'dashed_pro') {
      const x1 = 16, y1 = 196, x2 = 186, y2 = 48;
      const cx = 22 - bend * 0.65, cy = 70 - bend * 0.65;
      const head = computeArrowheadPaths(x2, y2, x2 - cx, y2 - cy, strokeColor, 8);
      return `<path d="M ${x1} ${y1} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2} ${y2}" stroke="${strokeColor}" stroke-width="8" stroke-dasharray="16 14" stroke-linecap="round"/>${head}`;
    }
    const x1 = 14, y1 = 206, x2 = 186, y2 = 48;
    const cx = 16 - bend * 0.65, cy = 72 - bend * 0.65;
    const head = computeArrowheadPaths(x2, y2, x2 - cx, y2 - cy, strokeColor, 8);
    return `<path d="M ${x1} ${y1} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2} ${y2}" stroke="${strokeColor}" stroke-width="8" stroke-linecap="round"/>${head}`;
  }

  function getInsetGeometry(shape, sizePx) {
    const s = Math.max(200, Math.min(480, Number(sizePx) || 356));
    if (shape === 'rounded_rect') return { w: s, h: s, radius: '9px', clip: 'none' };
    if (shape === 'square') return { w: s, h: s, radius: '3px', clip: 'none' };
    if (shape === 'wide_card') return { w: Math.round(s * 1.24), h: Math.round(s * 0.78), radius: '7px', clip: 'none' };
    if (shape === 'pill') return { w: Math.round(s * 0.78), h: Math.round(s * 1.12), radius: '999px', clip: 'none' };
    if (shape === 'octagon') return { w: s, h: s, radius: '4px', clip: 'polygon(24% 0%, 76% 0%, 100% 24%, 100% 76%, 76% 100%, 24% 100%, 0% 76%, 0% 24%)' };
    return { w: s, h: s, radius: '50%', clip: 'none' };
  }

  function getSelectedWmBgStyle() {
    if (!wmBgSel) return 'theme';
    if (wmBgSel.value === 'custom' && wmBgColorInp) return wmBgColorInp.value || '#1e293b';
    return wmBgSel.value || 'theme';
  }

  function getResolvedScrimCoords() {
    const curX = scrimXPct !== null ? scrimXPct : ((100 - scrimWPct) / 2);
    const curY = scrimYPct !== null ? scrimYPct : (100 - scrimHPct);
    return { curX, curY };
  }

  function updateLivePreview() {
    const themeObj = themeList.find(t => t.id === currentThemeId);
    liveStage.className = `news-live-stage theme-${currentThemeId}${fitSel && fitSel.value === 'blur_fit' ? ' fit-blur' : ''}`;
    if (activeThemeBadge && themeObj) activeThemeBadge.textContent = themeObj.name;

    if (pvScrim) {
      if (scrimColor === 'none' || scrimOpacity <= 0.02) {
        pvScrim.style.display = 'none';
      } else {
        pvScrim.style.display = 'block';
        const { curX, curY } = getResolvedScrimCoords();
        pvScrim.style.left = `${curX.toFixed(2)}%`;
        pvScrim.style.top = `${curY.toFixed(2)}%`;
        pvScrim.style.width = `${scrimWPct.toFixed(2)}%`;
        pvScrim.style.height = `${scrimHPct.toFixed(2)}%`;
        pvScrim.style.borderRadius = (scrimWPct < 99 || curY + scrimHPct < 98.5) ? '10px' : '0px';
        const op = scrimOpacity;
        if (scrimColor === 'white') {
          pvScrim.style.background = `linear-gradient(0deg, rgba(255,255,255,${(0.96 * op).toFixed(3)}) 0%, rgba(255,255,255,${(0.92 * op).toFixed(3)}) 24%, rgba(255,255,255,${(0.80 * op).toFixed(3)}) 50%, rgba(255,255,255,${(0.44 * op).toFixed(3)}) 74%, rgba(255,255,255,${(0.14 * op).toFixed(3)}) 89%, transparent 100%)`;
        } else {
          pvScrim.style.background = `linear-gradient(0deg, rgba(0,0,0,${(1.0 * op).toFixed(3)}) 0%, rgba(0,0,0,${(1.0 * op).toFixed(3)}) 24%, rgba(0,0,0,${(0.88 * op).toFixed(3)}) 50%, rgba(0,0,0,${(0.50 * op).toFixed(3)}) 74%, rgba(0,0,0,${(0.16 * op).toFixed(3)}) 89%, transparent 100%)`;
        }
      }
    }

    const rawWmTxt = wmInp ? wmInp.value.trim() : 'falconspido.com';
    const wmVisible = (!showWmChk || showWmChk.checked) && (Boolean(rawWmTxt) || Boolean(currentWmLogoUrl));
    const bgStyle = getSelectedWmBgStyle();
    if (wmBgColorInp) wmBgColorInp.style.display = (wmBgSel && wmBgSel.value === 'custom') ? 'block' : 'none';
    if (pvWm) {
      pvWm.style.display = wmVisible ? 'inline-flex' : 'none';
      const isLeft = wmPosSel && wmPosSel.value === 'top-left';
      pvWm.classList.toggle('left', Boolean(isLeft && wmXPct === null));
      pvWm.classList.toggle('dragged', wmXPct !== null);
      pvWm.classList.toggle('logo-only', Boolean(currentWmLogoUrl && !rawWmTxt));
      if (wmXPct !== null && wmYPct !== null) {
        pvWm.style.left = `${wmXPct.toFixed(2)}%`;
        pvWm.style.right = 'auto';
        pvWm.style.top = `${wmYPct.toFixed(2)}%`;
        pvWm.style.transformOrigin = 'top left';
      } else {
        pvWm.style.left = isLeft ? '5.5%' : 'auto';
        pvWm.style.right = isLeft ? 'auto' : '5.5%';
        pvWm.style.top = '4%';
        pvWm.style.transformOrigin = isLeft ? 'top left' : 'top right';
      }
      pvWm.style.transform = `scale(${wmScale.toFixed(2)})`;
      if (bgStyle === 'transparent') {
        pvWm.style.background = 'transparent';
        pvWm.style.border = 'none';
        pvWm.style.color = '#ffffff';
        pvWm.style.boxShadow = 'none';
      } else if (bgStyle === 'magenta') {
        pvWm.style.background = '#D81B60';
        pvWm.style.border = '1px solid rgba(255,255,255,0.3)';
        pvWm.style.color = '#ffffff';
        pvWm.style.boxShadow = '0 4px 12px rgba(0,0,0,0.45)';
      } else if (bgStyle === 'white_pill') {
        pvWm.style.background = 'rgba(255,255,255,0.94)';
        pvWm.style.border = '1px solid rgba(15,23,42,0.12)';
        pvWm.style.color = '#0f172a';
        pvWm.style.boxShadow = '0 4px 12px rgba(0,0,0,0.35)';
      } else if (bgStyle === 'dark_glass') {
        pvWm.style.background = 'rgba(10,14,24,0.84)';
        pvWm.style.border = '1px solid rgba(255,255,255,0.28)';
        pvWm.style.color = '#ffffff';
        pvWm.style.boxShadow = '0 4px 12px rgba(0,0,0,0.45)';
      } else if (/^#[0-9a-fA-F]{6}$/.test(bgStyle)) {
        pvWm.style.background = bgStyle;
        pvWm.style.border = '1px solid rgba(255,255,255,0.35)';
        pvWm.style.color = '#ffffff';
        pvWm.style.boxShadow = '0 4px 12px rgba(0,0,0,0.45)';
      } else {
        pvWm.style.background = '';
        pvWm.style.border = '';
        pvWm.style.color = '';
        pvWm.style.boxShadow = '';
      }
    }
    if (pvWmLogo) {
      if (currentWmLogoUrl) {
        pvWmLogo.src = currentWmLogoUrl;
        pvWmLogo.style.display = 'block';
      } else {
        pvWmLogo.style.display = 'none';
        pvWmLogo.removeAttribute('src');
      }
    }
    if (pvWmText) {
      pvWmText.style.display = rawWmTxt ? 'inline' : 'none';
      pvWmText.textContent = rawWmTxt;
    }

    const tbTxt = (topBannerInp && topBannerInp.value.trim()) || '';
    if (pvTopBanner) {
      pvTopBanner.style.display = tbTxt ? 'flex' : 'none';
      if (pvTopBannerPill) {
        pvTopBannerPill.textContent = tbTxt;
      } else {
        pvTopBanner.textContent = tbTxt;
      }
      pvTopBanner.style.left = `${textPositions.topBanner.x.toFixed(2)}%`;
      pvTopBanner.style.top = `${textPositions.topBanner.y.toFixed(2)}%`;
    }

    const kickerTxt = (kickerInp && kickerInp.value.trim()) || '';
    if (pvKicker) {
      pvKicker.style.display = kickerTxt ? 'inline-block' : 'none';
      pvKicker.textContent = kickerTxt;
      pvKicker.style.left = `${textPositions.kicker.x.toFixed(2)}%`;
      pvKicker.style.top = `${textPositions.kicker.y.toFixed(2)}%`;
    }

    const hlTxt = (highlightInp && highlightInp.value.trim()) || '';
    const hlDemo = !hlTxt && !(highlightInp && highlightInp.dataset.userEdited === '1');
    const hdTxt = (headlineInp && headlineInp.value.trim()) || '';
    const hdDemo = !hdTxt && !(headlineInp && headlineInp.dataset.userEdited === '1');
    const pvFontPx = hdTxt.length > 62 ? '13.1px' : '14.8px';
    if (pvHighlight) {
      pvHighlight.style.display = (hlTxt || hlDemo) ? 'inline-block' : 'none';
      pvHighlight.classList.toggle('is-demo-placeholder', hlDemo);
      pvHighlight.textContent = hlTxt || 'Story Highlight Headline';
      pvHighlight.style.fontSize = pvFontPx;
      pvHighlight.style.left = `${textPositions.highlight.x.toFixed(2)}%`;
      pvHighlight.style.top = `${textPositions.highlight.y.toFixed(2)}%`;
    }

    if (pvHeadline) {
      pvHeadline.style.display = (hdTxt || hdDemo) ? 'block' : 'none';
      pvHeadline.classList.toggle('is-demo-placeholder', hdDemo);
      pvHeadline.textContent = hdTxt || 'Clear, high-contrast creator commentary title goes here';
      pvHeadline.style.fontSize = pvFontPx;
      pvHeadline.style.left = `${textPositions.headline.x.toFixed(2)}%`;
      pvHeadline.style.top = `${textPositions.headline.y.toFixed(2)}%`;
    }

    const qTxt = (quoteInp && quoteInp.value.trim()) || '';
    const qDemo = !qTxt && !(quoteInp && quoteInp.dataset.userEdited === '1');
    if (pvQuote) {
      pvQuote.style.display = (qTxt || qDemo) ? 'block' : 'none';
      pvQuote.classList.toggle('is-demo-placeholder', qDemo);
      pvQuote.textContent = qTxt || '"Researched takeaway quote & key fact"';
      pvQuote.style.left = `${textPositions.quote.x.toFixed(2)}%`;
      pvQuote.style.top = `${textPositions.quote.y.toFixed(2)}%`;
    }

    // Auto-flow non-overlapping vertical stack when user hasn't custom-dragged lines
    if (!hasCustomTextDrag && liveStage) {
      const stRectFlow = liveStage.getBoundingClientRect();
      if (stRectFlow.height > 120) {
        const flowLayers = [
          { key: 'kicker', el: pvKicker, baseY: DEFAULT_TEXT_POS.kicker.y, gapPct: 0.9 },
          { key: 'highlight', el: pvHighlight, baseY: DEFAULT_TEXT_POS.highlight.y, gapPct: 0.7 },
          { key: 'headline', el: pvHeadline, baseY: DEFAULT_TEXT_POS.headline.y, gapPct: 0.9 },
          { key: 'quote', el: pvQuote, baseY: DEFAULT_TEXT_POS.quote.y, gapPct: 0 },
        ];
        let cursorY = 0;
        let lastBottomY = 0;
        flowLayers.forEach((item) => {
          if (!item.el || item.el.style.display === 'none') return;
          const nextY = Math.max(item.baseY, cursorY);
          textPositions[item.key].x = DEFAULT_TEXT_POS[item.key].x;
          textPositions[item.key].y = nextY;
          item.el.style.left = `${textPositions[item.key].x.toFixed(2)}%`;
          item.el.style.top = `${nextY.toFixed(2)}%`;
          const elH = item.el.getBoundingClientRect().height;
          const elHPct = (elH / stRectFlow.height) * 100;
          lastBottomY = nextY + elHPct;
          cursorY = lastBottomY + item.gapPct;
        });
        if (lastBottomY > 95.5) {
          const shiftUp = Math.min(18, lastBottomY - 95.5);
          flowLayers.forEach((item) => {
            if (!item.el || item.el.style.display === 'none') return;
            textPositions[item.key].y = Math.max(44, textPositions[item.key].y - shiftUp);
            item.el.style.top = `${textPositions[item.key].y.toFixed(2)}%`;
          });
        }
      }
    }

    const showCircle = !showInsetChk || showInsetChk.checked;
    const geom = getInsetGeometry(insetShape, insetSizePx);
    const defInsetX = ((1080 - 82 - geom.w) / 1080) * 100;
    let defInsetY = ((1317 - geom.h) / 1920) * 100;
    if (insetYPct === null && liveStage) {
      const stRect = liveStage.getBoundingClientRect();
      const anchorEl = (pvHighlight && pvHighlight.style.display !== 'none') ? pvHighlight : pvHeadline;
      if (stRect.height > 100 && anchorEl && anchorEl.style.display !== 'none') {
        const aRect = anchorEl.getBoundingClientRect();
        const inHStage = (geom.h / 1920) * stRect.height;
        if (aRect.top > stRect.top + 20) {
          const targetBottomPx = aRect.top - stRect.top - 1;
          defInsetY = Math.max(2, ((targetBottomPx - inHStage) / stRect.height) * 100);
        }
      }
    }
    const curInX = insetXPct !== null ? insetXPct : defInsetX;
    const curInY = insetYPct !== null ? insetYPct : defInsetY;

    if (pvInsetWrap) {
      pvInsetWrap.style.display = showCircle ? 'flex' : 'none';
      pvInsetWrap.classList.toggle('shape-octagon', insetShape === 'octagon');
      pvInsetWrap.style.left = `${curInX.toFixed(2)}%`;
      pvInsetWrap.style.top = `${curInY.toFixed(2)}%`;
      pvInsetWrap.style.width = `${((geom.w / 1080) * 100).toFixed(2)}%`;
      pvInsetWrap.style.aspectRatio = `${geom.w} / ${geom.h}`;
      pvInsetWrap.style.borderRadius = geom.radius;
      pvInsetWrap.style.clipPath = insetShape === 'octagon' ? '' : geom.clip;
    }
    if (typeof updateNewsStageDemo === 'function') {
      updateNewsStageDemo();
    }
    if (pvArrow) {
      const svgMarkup = buildArrowSvgMarkup(arrowStyle, arrowCurve, 'currentColor');
      pvArrow.style.display = (showCircle && Boolean(svgMarkup)) ? 'block' : 'none';
      if (svgMarkup) pvArrow.innerHTML = svgMarkup;
      pvArrow.style.left = `${arrowXPct.toFixed(2)}%`;
      pvArrow.style.top = `${arrowYPct.toFixed(2)}%`;
      pvArrow.style.transform = `scaleX(${arrowFlip ? -1 : 1}) rotate(${arrowRotate}deg) scale(${arrowScale.toFixed(2)})`;
    }
    if (pvInsetImg && pvInsetEmpty) {
      if (currentInsetUrl) {
        if (pvInsetImg.src !== currentInsetUrl) pvInsetImg.src = currentInsetUrl;
        pvInsetImg.style.display = 'block';
        pvInsetEmpty.style.display = 'none';
      } else {
        pvInsetImg.style.display = 'none';
        pvInsetImg.removeAttribute('src');
        pvInsetEmpty.style.display = 'block';
      }
    }
    if (insetDropCircleImg && insetDropPlaceholder) {
      const dropWrap = insetDropCircleImg.parentElement;
      if (dropWrap) {
        dropWrap.style.borderRadius = geom.radius;
        dropWrap.style.clipPath = geom.clip;
        const maxBox = 108;
        const scale = maxBox / Math.max(geom.w, geom.h);
        dropWrap.style.width = `${Math.round(geom.w * scale)}px`;
        dropWrap.style.height = `${Math.round(geom.h * scale)}px`;
        dropWrap.style.flex = `0 0 ${Math.round(geom.w * scale)}px`;
      }
      if (currentInsetUrl) {
        if (insetDropCircleImg.src !== currentInsetUrl) insetDropCircleImg.src = currentInsetUrl;
        insetDropCircleImg.style.display = 'block';
        insetDropPlaceholder.style.display = 'none';
      } else {
        insetDropCircleImg.style.display = 'none';
        insetDropPlaceholder.style.display = 'inline';
      }
    }
  }

  function renderThemeCards() {
    if (!themeGrid) return;
    themeGrid.innerHTML = '';
    themeList.forEach(t => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `news-theme-card ${t.id === currentThemeId ? 'active' : ''}`;
      btn.innerHTML = `<span class="news-theme-swatch" style="background:${t.pill_bg};"></span><span>${escapeHtml(t.name)}</span>`;
      btn.title = t.desc || t.name;
      btn.addEventListener('click', () => {
        currentThemeId = t.id;
        renderThemeCards();
        updateLivePreview();
      });
      themeGrid.appendChild(btn);
    });
  }

  function renderInsetThumbs() {
    if (!insetGallery) return;
    insetGallery.innerHTML = '';
    suggestedImages.forEach(url => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `news-inset-thumb ${url === currentInsetUrl ? 'active' : ''}`;
      const img = document.createElement('img');
      img.src = url;
      img.alt = 'Candidate inset';
      img.addEventListener('error', () => btn.remove());
      btn.appendChild(img);
      btn.addEventListener('click', () => {
        currentInsetUrl = url;
        if (insetUrlInp && !url.startsWith('data:')) insetUrlInp.value = url;
        renderInsetThumbs();
        updateLivePreview();
      });
      insetGallery.appendChild(btn);
    });
  }

  function getNewsRenderBtnIdleText() {
    return newsSourceMode === 'url'
      ? '🚀 Render Final HD News Reel from Link (1080×1920)'
      : '🎬 Render 1080×1920 HD Creator Reel';
  }

  function _buildNewsDemoCardData() {
    const rawUrl = (urlInp && urlInp.value ? urlInp.value.trim() : '');
    const repo = activeNewsRepoObj;
    const isGitHubUrl = /^https?:\/\/(www\.)?github\.com\/[^/\s]+\/[^/\s]+/i.test(rawUrl) || /^[a-zA-Z0-9_.-]+\/[a-zA-Z0-9_.-]+$/.test(rawUrl);
    if (repo && ((repo.url || repo.name || '').toLowerCase() === rawUrl.toLowerCase() || !rawUrl)) {
      const isWeb = repo.source_type === 'website';
      const u = repo.url || (isWeb ? `https://${repo.name}` : `https://github.com/${repo.name}`);
      const shortName = isWeb ? (repo.title || repo.name) : String(repo.name || '').split('/').pop();
      return {
        isWeb,
        tabName: `${shortName || 'Preview'} · Showcase`,
        barText: isWeb ? `🌐 ${u}` : `🔒 Comment "${String(shortName || 'REPO').toUpperCase().slice(0, 12)}" for link · falconspido.com`,
        title: shortName || repo.name || 'Trending Repo',
        desc: repo.description || 'Featured open-source tool & walkthrough.',
        badge1: isWeb ? `🌐 ${repo.domain || repo.name}` : `★ ${repo.total_stars || 'Trending'}`,
        badge2: isWeb ? (repo.badge_label || 'Live Web') : (repo.stars_today || 'Today'),
        badge3: repo.language || (isWeb ? 'Website' : 'Code'),
        cmdText: isWeb ? `🌐 ${u}` : `$ git clone ${u}.git`,
      };
    }
    if (!rawUrl) {
      return {
        isWeb: false,
        tabName: 'GitHub / Link · Showcase',
        barText: '🔒 Pick Trending or Enter URL · falconspido.com',
        title: 'Pick Trending or Paste URL',
        desc: 'Enter any GitHub repo or Website URL on the left to preview & build a 1080×1920 News Reel.',
        badge1: '★ GitHub / Web',
        badge2: 'Live Research',
        badge3: 'Auto Script',
        cmdText: '$ git clone https://github.com/owner/repo.git',
      };
    }
    if (isGitHubUrl) {
      const cleaned = rawUrl.replace(/^https?:\/\/(www\.)?github\.com\//i, '').replace(/\.git$/i, '').replace(/^\/+|\/+$/g, '');
      const parts = cleaned.split('/').slice(0, 2);
      const slug = parts.join('/');
      const shortName = parts[parts.length - 1] || slug;
      return {
        isWeb: false,
        tabName: `${shortName} · GitHub`,
        barText: `🔒 Comment "${shortName.toUpperCase().slice(0, 12)}" for link · falconspido.com`,
        title: slug,
        desc: (headlineInp && headlineInp.value.trim()) || `Live repository walkthrough & breakdown for ${slug}.`,
        badge1: '★ GitHub Repo',
        badge2: 'Live Fetch',
        badge3: 'Open Source',
        cmdText: `$ git clone https://github.com/${slug}.git`,
      };
    }
    const cleanWeb = /^https?:\/\//i.test(rawUrl) ? rawUrl : `https://${rawUrl}`;
    let host = rawUrl.replace(/^https?:\/\/(www\.)?/i, '').split('/')[0];
    return {
      isWeb: true,
      tabName: `${host} · Website`,
      barText: `🌐 ${cleanWeb}`,
      title: host || cleanWeb,
      desc: (headlineInp && headlineInp.value.trim()) || `Live webpage showcase & commentary for ${host}.`,
      badge1: `🌐 ${host}`,
      badge2: 'Live Web',
      badge3: 'Website',
      cmdText: `🌐 ${cleanWeb}`,
    };
  }

  function updateNewsStageDemo() {
    if (!liveStage) return;
    const ratioVal = urlRatioSel ? urlRatioSel.value : '9:16';
    const showDemo = newsPreviewMode === 'demo' || (newsPreviewMode === 'auto' && !currentVideoPath);
    if (phoneFrame) phoneFrame.classList.toggle('ratio-square', showDemo && ratioVal === '1:1');

    const engKey = urlEngineSel ? urlEngineSel.value : 'classic';
    const bgKey = urlBgSel ? urlBgSel.value : 'claude-paper';
    const capKeyRaw = urlCapStyleSel ? urlCapStyleSel.value : 'hormozi-classic';
    const capKey = CAPTION_PREVIEW_SPECS[capKeyRaw] ? capKeyRaw : 'hormozi-classic';
    const capSpec = CAPTION_PREVIEW_SPECS[capKey];
    const langVal = urlLangSel ? urlLangSel.value : 'english';
    const voiceVal = urlVoiceSel ? urlVoiceSel.value : 'Puck';
    if (previewModePillsWrap) {
      previewModePillsWrap.querySelectorAll('[data-pv-mode]').forEach((b) => {
        const m = b.getAttribute('data-pv-mode');
        b.classList.toggle('active', showDemo ? m === 'demo' : m === 'video');
      });
    }
    if (demoStage) {
      demoStage.style.display = showDemo ? 'flex' : 'none';
      if (showDemo) {
        demoStage.style.background = STAGE_BG_SPECS[bgKey] || STAGE_BG_SPECS['claude-paper'];
        const engLabel = ENGINE_BADGE_LABELS[engKey] || '🖥️ CLASSIC DEFAULT';
        const info = _buildNewsDemoCardData();
        const capCss = `background:${capSpec.bg};border:${capSpec.border};border-radius:${capSpec.borderRadius};box-shadow:${capSpec.shadow};font-family:${capSpec.fontFamily};font-weight:${capSpec.fontWeight};font-style:${capSpec.fontStyle};text-transform:${capSpec.textTransform};color:${capSpec.color};text-shadow:${capSpec.textShadow};`;
        const hlCss = capSpec.hlStyle || `color:${capSpec.hlColor};`;
        demoStage.innerHTML = `
          <div class="news-demo-meta-row">
            <span class="news-demo-engine-pill">${escapeHtml(engLabel)}</span>
            <span class="news-demo-engine-pill" style="border-color:rgba(168,85,247,0.45);">🎙️ ${escapeHtml(voiceVal)} · ${escapeHtml(langVal)}</span>
          </div>
          <div class="news-demo-browser">
            <div class="news-demo-browser-top">
              <span style="display:inline-flex;gap:3px;"><i style="width:5px;height:5px;border-radius:50%;background:#ff5f56;display:inline-block;"></i><i style="width:5px;height:5px;border-radius:50%;background:#ffbd2e;display:inline-block;"></i><i style="width:5px;height:5px;border-radius:50%;background:#27c93f;display:inline-block;"></i></span>
              <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(info.tabName)}</span>
            </div>
            <div class="news-demo-browser-url">${escapeHtml(info.barText)}</div>
            <div class="news-demo-browser-body">
              <div class="news-demo-repo-title">${escapeHtml(info.title)}</div>
              <div class="news-demo-pills">
                <span style="background:#238636;">${escapeHtml(info.badge1)}</span>
                <span style="background:#1f6feb;">${escapeHtml(info.badge2)}</span>
                <span style="background:#30363d;">${escapeHtml(info.badge3)}</span>
              </div>
              <div class="news-demo-repo-desc">${escapeHtml(info.desc)}</div>
              <div class="news-demo-cmd">${escapeHtml(info.cmdText)}</div>
            </div>
          </div>
          <div class="news-demo-cap-wrap">
            <span class="news-demo-cap-pill" style="${capCss}">YOUR <span style="${hlCss}">AI REEL</span></span>
          </div>
        `;
      }
    }
    if (srcPlayer) {
      srcPlayer.style.display = showDemo ? 'none' : 'block';
    }
    if (videoCtrlBar) {
      videoCtrlBar.style.opacity = showDemo ? '0.45' : '1';
    }
  }

  function formatVideoSec(s) {
    const sec = Math.max(0, Math.floor(Number(s) || 0));
    const m = Math.floor(sec / 60);
    const r = sec % 60;
    return `${m}:${String(r).padStart(2, '0')}`;
  }

  function syncNewsVideoTransport() {
    if (!srcPlayer) return;
    if (btnPlayPause) btnPlayPause.textContent = srcPlayer.paused ? '▶ Play' : '⏸ Pause';
    if (btnMute) btnMute.textContent = srcPlayer.muted ? '🔇' : '🔊';
    const dur = Number.isFinite(srcPlayer.duration) && srcPlayer.duration > 0 ? srcPlayer.duration : 0;
    const cur = Number.isFinite(srcPlayer.currentTime) ? srcPlayer.currentTime : 0;
    if (videoSeekInp && dur > 0) {
      videoSeekInp.value = ((cur / dur) * 100).toFixed(1);
    } else if (videoSeekInp) {
      videoSeekInp.value = '0';
    }
    if (videoTimeEl) {
      videoTimeEl.textContent = `${formatVideoSec(cur)} / ${formatVideoSec(dur)}`;
    }
  }

  if (previewModePillsWrap) {
    previewModePillsWrap.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-pv-mode]');
      if (!btn) return;
      const mode = btn.getAttribute('data-pv-mode');
      if (mode === 'video' && !currentVideoPath) {
        alert('Pick or generate a video first, or preview overlays over Engine Demo!');
        return;
      }
      newsPreviewMode = mode === 'demo' ? 'demo' : 'video';
      if (newsPreviewMode === 'demo' && srcPlayer) srcPlayer.pause();
      if (newsPreviewMode === 'video' && currentVideoPath && srcPlayer) safePlayVideo(srcPlayer);
      updateLivePreview();
    });
  }
  if (btnPlayPause && srcPlayer) {
    btnPlayPause.addEventListener('click', () => {
      if (!currentVideoPath) return;
      newsPreviewMode = 'video';
      updateNewsStageDemo();
      if (srcPlayer.paused) safePlayVideo(srcPlayer);
      else srcPlayer.pause();
      syncNewsVideoTransport();
    });
  }
  if (btnMute && srcPlayer) {
    btnMute.addEventListener('click', () => {
      srcPlayer.muted = !srcPlayer.muted;
      syncNewsVideoTransport();
    });
  }
  if (videoSeekInp && srcPlayer) {
    videoSeekInp.addEventListener('input', () => {
      if (Number.isFinite(srcPlayer.duration) && srcPlayer.duration > 0) {
        srcPlayer.currentTime = (Number(videoSeekInp.value) / 100) * srcPlayer.duration;
        syncNewsVideoTransport();
      }
    });
  }
  if (srcPlayer) {
    ['play', 'pause', 'timeupdate', 'loadedmetadata', 'volumechange'].forEach((ev) => {
      srcPlayer.addEventListener(ev, syncNewsVideoTransport);
    });
  }

  function setSelectedVideo(pathStr, labelText = '', autoLoadStream = true, switchSourceTab = false) {
    currentVideoPath = pathStr || '';
    if (!currentVideoPath) {
      newsPreviewMode = 'demo';
      if (srcPlayer) {
        srcPlayer.pause();
        srcPlayer.removeAttribute('src');
        srcPlayer.load();
      }
      if (videoMetaEl) videoMetaEl.textContent = 'No video selected yet.';
      syncNewsVideoTransport();
      updateLivePreview();
      return;
    }
    if (switchSourceTab) {
      newsSourceMode = 'video';
      const urlPanel = document.getElementById('news-source-url-panel');
      const vidPanel = document.getElementById('news-source-video-panel');
      const srcTabs = document.getElementById('news-source-mode-tabs');
      if (urlPanel) urlPanel.style.display = 'none';
      if (vidPanel) vidPanel.style.display = 'block';
      if (srcTabs) {
        srcTabs.querySelectorAll('[data-source-mode]').forEach((b) => {
          b.classList.toggle('active', b.getAttribute('data-source-mode') === 'video');
        });
      }
      if (btnRenderNews && !btnRenderNews.disabled) btnRenderNews.textContent = getNewsRenderBtnIdleText();
    }
    newsPreviewMode = 'video';
    const newsView = document.getElementById('news-studio-view');
    const isNewsActive = Boolean(newsView && newsView.style.display !== 'none');
    if (srcPlayer && (autoLoadStream && isNewsActive)) {
      srcPlayer.src = `/api/news-creator/video-stream?path=${encodeURIComponent(currentVideoPath)}&t=${Date.now()}`;
      safePlayVideo(srcPlayer);
    }
    if (videoMetaEl) videoMetaEl.textContent = labelText ? `Loaded: ${labelText}` : `Selected: ${currentVideoPath}`;
    updateLivePreview();
  }
  if (btnTabNews) {
    btnTabNews.addEventListener('click', () => {
      if (currentVideoPath && srcPlayer && !srcPlayer.getAttribute('src')) {
        srcPlayer.src = `/api/news-creator/video-stream?path=${encodeURIComponent(currentVideoPath)}&t=${Date.now()}`;
        safePlayVideo(srcPlayer);
      }
      requestAnimationFrame(() => updateLivePreview());
    });
  }

  async function loadNewsMeta(preserveSelection = true) {
    try {
      const res = await fetch(`/api/news-creator/meta?t=${Date.now()}`, { cache: 'no-store' });
      const data = await parseApiJson(res);
      themeList = data.themes || [];
      renderThemeCards();

      const prevVal = preserveSelection ? (currentVideoPath || localSel.value) : '';
      localSel.innerHTML = '<option value="">-- Select Video (none loaded) --</option>';
      (data.local_videos || []).forEach(v => {
        const opt = document.createElement('option');
        opt.value = v.path;
        opt.textContent = v.label;
        localSel.appendChild(opt);
      });
      if (prevVal && Array.from(localSel.options).some(o => o.value === prevVal)) {
        localSel.value = prevVal;
      } else {
        localSel.value = '';
      }
      if (wmInp && !wmInp.value.trim()) wmInp.value = data.default_watermark || 'falconspido.com';
      updateLivePreview();
    } catch (e) {
      console.error('News Creator meta error:', e);
    }
  }

  localSel.addEventListener('change', () => {
    const opt = localSel.options[localSel.selectedIndex];
    setSelectedVideo(localSel.value, opt ? opt.textContent : '', true, Boolean(localSel.value));
  });

  if (btnRefresh) btnRefresh.addEventListener('click', () => loadNewsMeta(true));

  if (fileInp) {
    fileInp.addEventListener('change', async () => {
      const f = fileInp.files && fileInp.files[0];
      if (!f) return;
      if (videoMetaEl) videoMetaEl.textContent = `Uploading ${f.name}...`;
      try {
        const fd = new FormData();
        fd.append('file', f);
        const res = await fetch('/api/news-creator/upload-video', { method: 'POST', body: fd });
        const data = await parseApiJson(res);
        if (data.success && data.path) {
          await loadNewsMeta(false);
          const opt = document.createElement('option');
          opt.value = data.path;
          opt.textContent = `[Uploaded] ${data.name}`;
          localSel.appendChild(opt);
          localSel.value = data.path;
          setSelectedVideo(data.path, data.name, true, true);
        }
      } catch (err) {
        alert('Upload failed: ' + err.message);
      } finally {
        fileInp.value = '';
      }
    });
  }

  async function handleInsetFileUpload(f) {
    if (!f) return;
    if (insetDropPlaceholder) insetDropPlaceholder.textContent = 'Loading...';
    try {
      const fd = new FormData();
      fd.append('file', f);
      const res = await fetch('/api/news-creator/upload-inset', { method: 'POST', body: fd });
      const data = await parseApiJson(res);
      if (data.success && data.data_uri) {
        suggestedImages = [data.data_uri, ...suggestedImages.filter(u => u !== data.data_uri)].slice(0, 8);
        currentInsetUrl = data.data_uri;
        if (showInsetChk) showInsetChk.checked = true;
        if (insetUrlInp) insetUrlInp.value = '';
        renderInsetThumbs();
        updateLivePreview();
      }
    } catch (err) {
      if (insetDropPlaceholder) insetDropPlaceholder.textContent = 'Circle Preview';
      alert('Inset upload failed: ' + err.message);
    }
  }

  if (insetFileInp) {
    insetFileInp.addEventListener('change', () => {
      const f = insetFileInp.files && insetFileInp.files[0];
      if (f) handleInsetFileUpload(f);
      insetFileInp.value = '';
    });
  }

  if (insetDropzone && insetFileInp) {
    insetDropzone.addEventListener('click', (e) => {
      if (e.target === insetUrlInp) return;
      insetFileInp.click();
    });
    insetDropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      insetDropzone.classList.add('dragover');
    });
    insetDropzone.addEventListener('dragleave', () => insetDropzone.classList.remove('dragover'));
    insetDropzone.addEventListener('drop', (e) => {
      e.preventDefault();
      insetDropzone.classList.remove('dragover');
      const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) handleInsetFileUpload(f);
    });
  }

  if (insetUrlInp) {
    insetUrlInp.addEventListener('input', () => {
      const val = insetUrlInp.value.trim();
      if (val) {
        currentInsetUrl = val;
        updateLivePreview();
      }
    });
  }

  function applyNewsAnalyzeData(data, { fillTopic = false } = {}) {
    if (fillTopic && data.topic_summary && topicInp) topicInp.value = data.topic_summary;
    if (data.credit_handle && creditInp && !creditInp.value.trim()) creditInp.value = data.credit_handle;
    if (data.kicker_text && kickerInp) { kickerInp.value = data.kicker_text; delete kickerInp.dataset.userEdited; }
    if (data.highlight_headline && highlightInp) { highlightInp.value = data.highlight_headline; delete highlightInp.dataset.userEdited; }
    if (data.main_headline && headlineInp) { headlineInp.value = data.main_headline; delete headlineInp.dataset.userEdited; }
    if (data.sub_quote && quoteInp) { quoteInp.value = data.sub_quote; delete quoteInp.dataset.userEdited; }
    if (data.caption_full && capTextarea) capTextarea.value = data.caption_full;

    suggestedImages = [...(data.suggested_images || [])].slice(0, 8);
    currentInsetUrl = data.selected_inset || suggestedImages[0] || '';
    if (insetUrlInp) {
      insetUrlInp.value = (currentInsetUrl && !currentInsetUrl.startsWith('data:')) ? currentInsetUrl : '';
    }
    resetTextPositions();
    renderInsetThumbs();
    updateLivePreview();
  }

  const btnExact = document.getElementById('news-btn-exact');
  async function runNewsAnalyze(preserveExact = false) {
    const activeBtn = preserveExact ? btnExact : btnAnalyze;
    const origTxt = activeBtn ? activeBtn.textContent : '';
    if (activeBtn) {
      activeBtn.disabled = true;
      activeBtn.textContent = preserveExact ? '⏳ Formatting & Fetching Entity Photos...' : '⏳ Researching Web & Photos...';
    }
    try {
      const res = await fetch('/api/news-creator/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          video_path: currentVideoPath,
          topic_text: topicInp ? topicInp.value : '',
          credit_handle: creditInp ? creditInp.value : '',
          watermark_text: wmInp ? wmInp.value : 'falconspido.com',
          preserve_exact: preserveExact,
        })
      });
      const data = await parseApiJson(res);
      applyNewsAnalyzeData(data);
    } catch (err) {
      alert('Research failed: ' + (err && err.message ? err.message : err));
    } finally {
      if (activeBtn) {
        activeBtn.disabled = false;
        activeBtn.textContent = origTxt;
      }
    }
  }
  if (btnAnalyze) btnAnalyze.addEventListener('click', () => runNewsAnalyze(false));
  if (btnExact) btnExact.addEventListener('click', () => runNewsAnalyze(true));

  const urlInp = document.getElementById('news-url-input');
  const urlEngineSel = document.getElementById('news-url-engine');
  const urlLangSel = document.getElementById('news-url-lang');
  const urlVoiceSel = document.getElementById('news-url-voice');
  const urlEmotionSel = document.getElementById('news-url-emotion');
  const urlMascotSel = document.getElementById('news-url-mascot');
  const urlFxSel = document.getElementById('news-url-fx');
  const urlBgSel = document.getElementById('news-url-bg');
  const urlCapStyleSel = document.getElementById('news-url-capstyle');
  const urlCutPaceSel = document.getElementById('news-url-cutpace');
  const urlRatioSel = document.getElementById('news-url-ratio');
  const urlScrollInp = document.getElementById('news-url-scroll');
  const urlScrollVal = document.getElementById('news-url-scroll-val');
  const urlScriptModeSel = document.getElementById('news-url-script-mode');
  const urlPromoInp = document.getElementById('news-url-promo-url');
  const urlScriptInp = document.getElementById('news-url-script');
  const btnUrlScript = document.getElementById('news-btn-url-script');
  const urlAudioFxChk = document.getElementById('news-url-audiofx');
  const urlEnhanceChk = document.getElementById('news-url-enhance');
  const urlSyncDlChk = document.getElementById('news-url-syncdl');

  const newsTrendSourceSel = document.getElementById('news-trending-source');
  const newsTrendSel = document.getElementById('news-trending-select');
  const btnRefreshNewsTrend = document.getElementById('news-btn-refresh-trending');
  const btnNewsUiux18 = document.getElementById('news-btn-uiux18');

  const reelVoiceModeSel = document.getElementById('news-reel-voice-mode');
  const reelVoiceOpts = document.getElementById('news-reel-voice-opts');
  const reelVoiceSel = document.getElementById('news-reel-voice');
  const reelEmotionSel = document.getElementById('news-reel-emotion');
  const reelVoTextInp = document.getElementById('news-reel-vo-text');

  // Sync all Voice, Emotion, Mascot, FX, BG & Caption options directly from Tab 1 controls
  cloneSelectOptions(selectVoice, urlVoiceSel);
  cloneSelectOptions(selectEmotion, urlEmotionSel);
  cloneSelectOptions(selectMascotMode, urlMascotSel);
  cloneSelectOptions(selectFxPreset, urlFxSel);
  cloneSelectOptions(selectBgTheme, urlBgSel);
  cloneSelectOptions(selectCaptionStyle, urlCapStyleSel);
  cloneSelectOptions(selectVoice, reelVoiceSel);
  cloneSelectOptions(selectEmotion, reelEmotionSel);

  if (urlVoiceSel && reelVoiceSel) {
    urlVoiceSel.addEventListener('change', () => { reelVoiceSel.value = urlVoiceSel.value; });
    reelVoiceSel.addEventListener('change', () => { urlVoiceSel.value = reelVoiceSel.value; });
  }
  if (urlEmotionSel && reelEmotionSel) {
    urlEmotionSel.addEventListener('change', () => { reelEmotionSel.value = urlEmotionSel.value; });
    reelEmotionSel.addEventListener('change', () => { urlEmotionSel.value = reelEmotionSel.value; });
  }
  if (urlScrollInp && urlScrollVal) {
    urlScrollInp.addEventListener('input', () => {
      urlScrollVal.textContent = `${urlScrollInp.value} px/s`;
    });
  }
  if (reelVoiceModeSel && reelVoiceOpts) {
    reelVoiceModeSel.addEventListener('change', () => {
      reelVoiceOpts.style.display = reelVoiceModeSel.value === 'keep_original' ? 'none' : 'block';
    });
  }

  const srcModeTabs = document.getElementById('news-source-mode-tabs');
  const srcUrlPanel = document.getElementById('news-source-url-panel');
  const srcVideoPanel = document.getElementById('news-source-video-panel');

  function setNewsSourceMode(mode) {
    newsSourceMode = mode === 'video' ? 'video' : 'url';
    if (srcModeTabs) {
      srcModeTabs.querySelectorAll('[data-source-mode]').forEach((b) => {
        b.classList.toggle('active', b.getAttribute('data-source-mode') === newsSourceMode);
      });
    }
    if (srcUrlPanel) srcUrlPanel.style.display = newsSourceMode === 'url' ? 'block' : 'none';
    if (srcVideoPanel) srcVideoPanel.style.display = newsSourceMode === 'video' ? 'block' : 'none';
    if (newsSourceMode === 'url') {
      newsPreviewMode = 'demo';
      if (srcPlayer) srcPlayer.pause();
    } else {
      newsPreviewMode = currentVideoPath ? 'video' : 'demo';
      if (newsPreviewMode === 'video' && srcPlayer) safePlayVideo(srcPlayer);
    }
    if (btnRenderNews && !btnRenderNews.disabled) {
      btnRenderNews.textContent = getNewsRenderBtnIdleText();
    }
    updateLivePreview();
  }

  if (srcModeTabs) {
    srcModeTabs.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-source-mode]');
      if (!btn) return;
      setNewsSourceMode(btn.getAttribute('data-source-mode'));
    });
  }
  setNewsSourceMode('url');

  function populateNewsTrendingSelect(list) {
    newsTrendingItems = Array.isArray(list) ? list : [];
    if (!newsTrendSel) return;
    newsTrendSel.innerHTML = '<option value="">🔥 Pick from Trending Hub...</option>';
    newsTrendingItems.forEach((item, idx) => {
      const opt = document.createElement('option');
      const targetVal = item.source_type === 'website'
        ? (item.url || item.name)
        : (item.url || item.name);
      opt.value = targetVal || '';
      opt.dataset.sourceType = item.source_type || 'github';
      const title = item.title || item.name || targetVal;
      const meta = item.stars_today || item.total_stars || '';
      opt.textContent = `#${idx + 1} ${title}${meta ? ` (${meta})` : ''}`;
      newsTrendSel.appendChild(opt);
    });
    if (newsTrendingItems.length && urlInp && !urlInp.value.trim()) {
      const first = newsTrendingItems[0];
      const firstVal = first.source_type === 'website' ? (first.url || first.name) : (first.url || first.name);
      if (firstVal) {
        activeNewsRepoObj = first;
        newsTrendSel.value = firstVal;
        urlInp.value = firstVal;
        if (urlScriptModeSel) urlScriptModeSel.value = first.source_type === 'website' ? 'promo' : 'repo';
        updateNewsStageDemo();
      }
    }
  }

  async function loadNewsTrendingFeed(source = 'github', forceRefresh = false) {
    if (!newsTrendSel) return;
    try {
      newsTrendSel.innerHTML = '<option value="">⏳ Loading Trending feed...</option>';
      const params = new URLSearchParams({ source: source || 'github' });
      if (forceRefresh) {
        params.set('refresh', '1');
        params.set('t', String(Date.now()));
      }
      const res = await fetch(`/api/trending?${params.toString()}`);
      const data = await parseApiJson(res);
      populateNewsTrendingSelect(data.repos || data.trending || []);
    } catch (e) {
      newsTrendSel.innerHTML = '<option value="">⚠️ Could not load trending (click 🔄)</option>';
    }
  }

  if (newsTrendSourceSel) {
    newsTrendSourceSel.addEventListener('change', () => {
      loadNewsTrendingFeed(newsTrendSourceSel.value, false);
    });
  }
  if (btnRefreshNewsTrend) {
    btnRefreshNewsTrend.addEventListener('click', () => {
      loadNewsTrendingFeed(newsTrendSourceSel ? newsTrendSourceSel.value : 'github', true);
    });
  }
  [urlEngineSel, urlBgSel, urlCapStyleSel, urlRatioSel, urlLangSel, urlVoiceSel, urlMascotSel, urlFxSel].forEach(el => {
    if (el) el.addEventListener('change', () => {
      newsPreviewMode = 'demo';
      updateNewsStageDemo();
    });
  });
  if (urlInp) {
    urlInp.addEventListener('input', () => {
      if (newsPreviewMode === 'demo' || !currentVideoPath) updateNewsStageDemo();
    });
  }

  if (newsTrendSel) {
    newsTrendSel.addEventListener('change', () => {
      const val = newsTrendSel.value;
      if (!val) return;
      activeNewsRepoObj = newsTrendingItems.find(it => (it.url || it.name) === val) || null;
      if (urlInp) urlInp.value = val;
      const selOpt = newsTrendSel.options[newsTrendSel.selectedIndex];
      const st = selOpt && selOpt.dataset ? selOpt.dataset.sourceType : 'github';
      if (urlScriptModeSel) urlScriptModeSel.value = st === 'website' ? 'promo' : 'repo';
      newsPreviewMode = 'demo';
      updateNewsStageDemo();
    });
  }
  if (btnNewsUiux18) {
    btnNewsUiux18.addEventListener('click', () => {
      activeNewsRepoObj = null;
      if (urlInp) urlInp.value = 'studio/uiux-18-craft';
      if (urlEngineSel) urlEngineSel.value = 'cabinet_3d';
      if (urlScriptModeSel) urlScriptModeSel.value = 'repo';
      runNewsUrlResearchOnly();
    });
  }

  if (btnTabNews) {
    btnTabNews.addEventListener('click', () => {
      if (newsTrendSel && newsTrendSel.options.length <= 1) {
        if (Array.isArray(currentTrendingList) && currentTrendingList.length) {
          populateNewsTrendingSelect(currentTrendingList);
        } else {
          loadNewsTrendingFeed(newsTrendSourceSel ? newsTrendSourceSel.value : 'github', false);
        }
      }
    });
  }

  if (btnUrlScript) {
    btnUrlScript.addEventListener('click', async () => {
      const rawUrl = (urlInp && urlInp.value ? urlInp.value : '').trim();
      if (!rawUrl) {
        alert('Please pick a Trending repo or enter a GitHub / Website URL first.');
        if (urlInp) urlInp.focus();
        return;
      }
      const origTxt = btnUrlScript.textContent;
      btnUrlScript.disabled = true;
      btnUrlScript.textContent = '⏳ Writing Script...';
      try {
        const promoSite = (urlPromoInp && urlPromoInp.value.trim()) || 'falconspido.com';
        const wmVal = (wmInp && wmInp.value.trim()) || 'falconspido.com';
        const res = await fetch('/api/script', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            repo_name: rawUrl,
            script_mode: urlScriptModeSel ? urlScriptModeSel.value : 'repo',
            promo_url: promoSite,
            brand_text: wmVal,
            visual_engine: urlEngineSel ? urlEngineSel.value : 'editorial',
            script_lang: urlLangSel ? urlLangSel.value : 'english',
            edit_density: 'visual_first',
            cut_pace: urlCutPaceSel ? urlCutPaceSel.value : 'balanced',
          })
        });
        const sData = await parseApiJson(res);
        if (sData.voiceover_script && urlScriptInp) {
          urlScriptInp.value = sData.voiceover_script;
          if (reelVoTextInp && !reelVoTextInp.value.trim()) {
            reelVoTextInp.value = sData.voiceover_script;
          }
        }
      } catch (err) {
        alert('Script generation failed: ' + (err && err.message ? err.message : err));
      } finally {
        btnUrlScript.disabled = false;
        btnUrlScript.textContent = origTxt;
      }
    });
  }

  const btnUrlResearch = document.getElementById('news-btn-url-research');
  const urlProgBox = document.getElementById('news-url-prog-box');
  const urlProgFill = document.getElementById('news-url-prog-fill');
  const urlProgText = document.getElementById('news-url-prog-text');
  const urlProgPct = document.getElementById('news-url-prog-pct');

  function setNewsUrlProgress(pct, msg) {
    if (urlProgBox) urlProgBox.style.display = 'block';
    const clamped = Math.max(0, Math.min(100, Number(pct) || 0));
    if (urlProgFill) urlProgFill.style.width = `${clamped}%`;
    if (urlProgPct) urlProgPct.textContent = `${Math.round(clamped)}%`;
    if (urlProgText) urlProgText.textContent = msg || '';
  }

  async function researchNewsUrlIntoOverlays(rawUrl, overwriteEdited = true) {
    const res = await fetch('/api/news-creator/research-url', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        url_or_repo: rawUrl,
        video_path: '',
        credit_handle: creditInp ? creditInp.value : '',
        watermark_text: wmInp ? wmInp.value : 'falconspido.com',
      })
    });
    const rData = await parseApiJson(res);
    lastResearchedUrl = rawUrl;
    if (overwriteEdited) {
      applyNewsAnalyzeData(rData, { fillTopic: true });
    } else {
      if (rData.topic_summary && topicInp && !topicInp.value.trim()) topicInp.value = rData.topic_summary;
      if (rData.credit_handle && creditInp && !creditInp.value.trim()) creditInp.value = rData.credit_handle;
      if (rData.kicker_text && kickerInp && kickerInp.dataset.userEdited !== '1') kickerInp.value = rData.kicker_text;
      if (rData.highlight_headline && highlightInp && highlightInp.dataset.userEdited !== '1' && !highlightInp.value.trim()) highlightInp.value = rData.highlight_headline;
      if (rData.main_headline && headlineInp && headlineInp.dataset.userEdited !== '1' && !headlineInp.value.trim()) headlineInp.value = rData.main_headline;
      if (rData.sub_quote && quoteInp && quoteInp.dataset.userEdited !== '1' && !quoteInp.value.trim()) quoteInp.value = rData.sub_quote;
      if (rData.caption_full && capTextarea && !capTextarea.value.trim()) capTextarea.value = rData.caption_full;
      if ((!suggestedImages.length || !currentInsetUrl) && Array.isArray(rData.suggested_images) && rData.suggested_images.length) {
        suggestedImages = [...rData.suggested_images].slice(0, 8);
        currentInsetUrl = rData.selected_inset || suggestedImages[0] || '';
        if (insetUrlInp && currentInsetUrl && !currentInsetUrl.startsWith('data:')) insetUrlInp.value = currentInsetUrl;
        renderInsetThumbs();
      }
      updateLivePreview();
    }
    return rData;
  }

  async function runNewsUrlResearchOnly() {
    const rawUrl = (urlInp && urlInp.value ? urlInp.value : '').trim();
    if (!rawUrl) {
      alert('Please enter a GitHub repo, website URL, or link first.');
      if (urlInp) urlInp.focus();
      return;
    }
    const origResearchTxt = btnUrlResearch ? btnUrlResearch.textContent : '';
    if (btnUrlResearch) {
      btnUrlResearch.disabled = true;
      btnUrlResearch.textContent = '⏳ Fetching URL...';
    }
    try {
      setNewsUrlProgress(25, 'Researching GitHub / Website link & auto-filling News overlays...');
      const rData = await researchNewsUrlIntoOverlays(rawUrl, true);
      setNewsUrlProgress(100, `Loaded ${rData.repo_name || rawUrl} into Preview & Overlays!`);
    } catch (err) {
      setNewsUrlProgress(0, 'Failed: ' + (err && err.message ? err.message : err));
      alert('URL Research failed: ' + (err && err.message ? err.message : err));
    } finally {
      if (btnUrlResearch) {
        btnUrlResearch.disabled = false;
        btnUrlResearch.textContent = origResearchTxt;
      }
    }
  }
  if (btnUrlResearch) btnUrlResearch.addEventListener('click', runNewsUrlResearchOnly);

  [wmInp, wmBgColorInp, topBannerInp, kickerInp, highlightInp, headlineInp, quoteInp].forEach(el => {
    if (el) el.addEventListener('input', () => {
      el.dataset.userEdited = '1';
      updateLivePreview();
    });
  });
  [showWmChk, wmPosSel, wmBgSel, showInsetChk, fitSel].forEach(el => {
    if (el) el.addEventListener('change', updateLivePreview);
  });

  async function handleWmLogoFile(file) {
    if (!file) return;
    if (wmLogoLabel) wmLogoLabel.textContent = `Uploading ${file.name}...`;
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch('/api/news-creator/upload-inset', { method: 'POST', body: fd });
      const data = await parseApiJson(res);
      if (data.success && data.data_uri) {
        currentWmLogoUrl = data.data_uri;
        if (wmLogoLabel) wmLogoLabel.textContent = `✓ ${file.name.slice(0, 18)}`;
        if (btnClearLogo) btnClearLogo.style.display = 'inline';
        updateLivePreview();
      }
    } catch (err) {
      if (wmLogoLabel) wmLogoLabel.textContent = 'Upload or Drop Logo';
      alert('Logo upload failed: ' + err.message);
    }
  }
  if (wmLogoDrop && wmLogoFileInp) {
    wmLogoDrop.addEventListener('click', (e) => {
      if (e.target === btnClearLogo) return;
      wmLogoFileInp.click();
    });
    wmLogoFileInp.addEventListener('change', () => {
      const f = wmLogoFileInp.files && wmLogoFileInp.files[0];
      if (f) handleWmLogoFile(f);
      wmLogoFileInp.value = '';
    });
    wmLogoDrop.addEventListener('dragover', (e) => {
      e.preventDefault();
      wmLogoDrop.classList.add('dragover');
    });
    wmLogoDrop.addEventListener('dragleave', () => wmLogoDrop.classList.remove('dragover'));
    wmLogoDrop.addEventListener('drop', (e) => {
      e.preventDefault();
      wmLogoDrop.classList.remove('dragover');
      const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) handleWmLogoFile(f);
    });
  }
  if (btnClearLogo) {
    btnClearLogo.addEventListener('click', (e) => {
      e.stopPropagation();
      currentWmLogoUrl = '';
      if (wmLogoLabel) wmLogoLabel.textContent = 'Upload or Drop Logo';
      btnClearLogo.style.display = 'none';
      updateLivePreview();
    });
  }

  // Interactive Pointer Dragging on 9:16 Stage (Inset Frame, Arrow, Watermark Logo)
  function attachStageDrag(el, getStartPct, applyPct) {
    if (!el || !liveStage) return;
    el.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      e.stopPropagation();
      el.setPointerCapture(e.pointerId);
      el.classList.add('dragging');
      const rect = liveStage.getBoundingClientRect();
      const startCoords = getStartPct(rect);
      const startX = e.clientX;
      const startY = e.clientY;
      function onMove(ev) {
        const dxPct = ((ev.clientX - startX) / rect.width) * 100;
        const dyPct = ((ev.clientY - startY) / rect.height) * 100;
        const nx = Math.max(-4, Math.min(94, startCoords.x + dxPct));
        const ny = Math.max(0, Math.min(94, startCoords.y + dyPct));
        applyPct(nx, ny);
      }
      function onUp(ev) {
        el.classList.remove('dragging');
        el.removeEventListener('pointermove', onMove);
        el.removeEventListener('pointerup', onUp);
        el.removeEventListener('pointercancel', onUp);
      }
      el.addEventListener('pointermove', onMove);
      el.addEventListener('pointerup', onUp);
      el.addEventListener('pointercancel', onUp);
    });
  }

  attachStageDrag(
    pvInsetWrap,
    (stageRect) => {
      const r = pvInsetWrap.getBoundingClientRect();
      return {
        x: ((r.left - stageRect.left) / stageRect.width) * 100,
        y: ((r.top - stageRect.top) / stageRect.height) * 100,
      };
    },
    (nx, ny) => {
      insetXPct = nx;
      insetYPct = ny;
      updateLivePreview();
    }
  );
  attachStageDrag(
    pvArrow,
    () => ({ x: arrowXPct, y: arrowYPct }),
    (nx, ny) => {
      arrowXPct = nx;
      arrowYPct = ny;
      updateLivePreview();
    }
  );
  attachStageDrag(
    pvWm,
    (stageRect) => {
      const r = pvWm.getBoundingClientRect();
      return {
        x: ((r.left - stageRect.left) / stageRect.width) * 100,
        y: ((r.top - stageRect.top) / stageRect.height) * 100,
      };
    },
    (nx, ny) => {
      wmXPct = nx;
      wmYPct = ny;
      updateLivePreview();
    }
  );
  attachStageDrag(
    pvScrim,
    () => {
      const { curX, curY } = getResolvedScrimCoords();
      return { x: curX, y: curY };
    },
    (nx, ny) => {
      scrimXPct = Math.max(-5, Math.min(85, nx));
      scrimYPct = Math.max(-2, Math.min(92, ny));
      updateLivePreview();
    }
  );

  if (scrimColorPillsWrap) {
    scrimColorPillsWrap.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-scrim-color]');
      if (!btn) return;
      scrimColor = btn.getAttribute('data-scrim-color') || 'black';
      scrimColorPillsWrap.querySelectorAll('.news-mini-pill').forEach((p) => p.classList.toggle('active', p === btn));
      updateLivePreview();
    });
  }
  if (scrimHSlider) {
    scrimHSlider.addEventListener('input', () => {
      scrimHPct = Math.max(12, Math.min(88, Number(scrimHSlider.value) || 44));
      if (scrimHVal) scrimHVal.textContent = `${Math.round(scrimHPct)}%`;
      updateLivePreview();
    });
  }
  if (scrimWSlider) {
    scrimWSlider.addEventListener('input', () => {
      scrimWPct = Math.max(30, Math.min(100, Number(scrimWSlider.value) || 100));
      if (scrimWVal) scrimWVal.textContent = `${Math.round(scrimWPct)}%`;
      updateLivePreview();
    });
  }
  if (scrimOpSlider) {
    scrimOpSlider.addEventListener('input', () => {
      const pct = Math.max(15, Math.min(100, Number(scrimOpSlider.value) || 100));
      scrimOpacity = pct / 100;
      if (scrimOpVal) scrimOpVal.textContent = `${pct}%`;
      updateLivePreview();
    });
  }

  // Interactive Pointer Dragging for Text Layers (All Together OR Each Line)
  const LOWER_TEXT_KEYS = ['kicker', 'highlight', 'headline', 'quote'];
  const LOWER_TEXT_ELS = { kicker: pvKicker, highlight: pvHighlight, headline: pvHeadline, quote: pvQuote };
  function attachTextLayerDrag(el, key, allowGroup) {
    if (!el || !liveStage) return;
    el.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      e.stopPropagation();
      el.setPointerCapture(e.pointerId);
      const isGroup = Boolean(allowGroup && textDragMode === 'group');
      const targetKeys = isGroup ? LOWER_TEXT_KEYS : [key];
      targetKeys.forEach((k) => {
        const node = k === 'topBanner' ? pvTopBanner : LOWER_TEXT_ELS[k];
        if (node) node.classList.add('dragging');
      });
      const rect = liveStage.getBoundingClientRect();
      const startSnap = {};
      targetKeys.forEach((k) => {
        startSnap[k] = { x: textPositions[k].x, y: textPositions[k].y };
      });
      const startX = e.clientX;
      const startY = e.clientY;
      function onMove(ev) {
        hasCustomTextDrag = true;
        const dxPct = ((ev.clientX - startX) / rect.width) * 100;
        const dyPct = ((ev.clientY - startY) / rect.height) * 100;
        targetKeys.forEach((k) => {
          textPositions[k] = {
            x: Math.max(-4, Math.min(92, startSnap[k].x + dxPct)),
            y: Math.max(0, Math.min(96, startSnap[k].y + dyPct)),
          };
        });
        updateLivePreview();
      }
      function onUp() {
        targetKeys.forEach((k) => {
          const node = k === 'topBanner' ? pvTopBanner : LOWER_TEXT_ELS[k];
          if (node) node.classList.remove('dragging');
        });
        el.removeEventListener('pointermove', onMove);
        el.removeEventListener('pointerup', onUp);
        el.removeEventListener('pointercancel', onUp);
      }
      el.addEventListener('pointermove', onMove);
      el.addEventListener('pointerup', onUp);
      el.addEventListener('pointercancel', onUp);
    });
  }
  attachTextLayerDrag(pvTopBanner, 'topBanner', false);
  LOWER_TEXT_KEYS.forEach((k) => attachTextLayerDrag(LOWER_TEXT_ELS[k], k, true));

  if (textDragModeWrap) {
    textDragModeWrap.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-drag-mode]');
      if (!btn) return;
      textDragMode = btn.getAttribute('data-drag-mode') === 'single' ? 'single' : 'group';
      textDragModeWrap.querySelectorAll('.news-mini-pill').forEach((p) => p.classList.toggle('active', p === btn));
    });
  }

  // Shape, Size, Arrow & Reset Controls
  if (shapePillsWrap) {
    shapePillsWrap.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-shape]');
      if (!btn) return;
      insetShape = btn.getAttribute('data-shape') || 'circle';
      shapePillsWrap.querySelectorAll('.news-mini-pill').forEach(p => p.classList.toggle('active', p === btn));
      updateLivePreview();
    });
  }
  if (insetSizeSlider) {
    insetSizeSlider.addEventListener('input', () => {
      insetSizePx = Number(insetSizeSlider.value) || 356;
      if (insetSizeVal) insetSizeVal.textContent = `${insetSizePx}px`;
      updateLivePreview();
    });
  }
  if (arrowPillsWrap) {
    arrowPillsWrap.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-arrow]');
      if (!btn) return;
      arrowStyle = btn.getAttribute('data-arrow') || 'arc_45';
      arrowPillsWrap.querySelectorAll('.news-mini-pill').forEach(p => p.classList.toggle('active', p === btn));
      updateLivePreview();
    });
  }
  if (arrowCurveSlider) {
    arrowCurveSlider.addEventListener('input', () => {
      arrowCurve = Number(arrowCurveSlider.value) || 0;
      if (arrowCurveVal) arrowCurveVal.textContent = `${arrowCurve}`;
      updateLivePreview();
    });
  }
  if (arrowRotSlider) {
    arrowRotSlider.addEventListener('input', () => {
      arrowRotate = Number(arrowRotSlider.value) || 0;
      if (arrowRotVal) arrowRotVal.textContent = `${arrowRotate}°`;
      updateLivePreview();
    });
  }
  if (arrowScaleSlider) {
    arrowScaleSlider.addEventListener('input', () => {
      const pct = Number(arrowScaleSlider.value) || 100;
      arrowScale = pct / 100;
      if (arrowScaleVal) arrowScaleVal.textContent = `${pct}%`;
      updateLivePreview();
    });
  }
  if (btnArrowFlip) {
    btnArrowFlip.addEventListener('click', () => {
      arrowFlip = !arrowFlip;
      updateLivePreview();
    });
  }
  if (wmScaleSlider) {
    wmScaleSlider.addEventListener('input', () => {
      const pct = Number(wmScaleSlider.value) || 100;
      wmScale = pct / 100;
      if (wmScaleVal) wmScaleVal.textContent = `${pct}%`;
      updateLivePreview();
    });
  }
  if (wmPosSel) {
    wmPosSel.addEventListener('change', () => {
      wmXPct = null;
      updateLivePreview();
    });
  }
  if (btnResetLayout) {
    btnResetLayout.addEventListener('click', () => {
      insetXPct = null;
      insetYPct = null;
      insetSizePx = 356;
      if (insetSizeSlider) insetSizeSlider.value = '356';
      if (insetSizeVal) insetSizeVal.textContent = '356px';
      arrowXPct = 40.74;
      arrowYPct = 57.81;
      arrowRotate = 0;
      arrowScale = 1.0;
      arrowFlip = false;
      arrowCurve = 0;
      if (arrowCurveSlider) arrowCurveSlider.value = '0';
      if (arrowCurveVal) arrowCurveVal.textContent = '0';
      if (arrowRotSlider) arrowRotSlider.value = '0';
      if (arrowRotVal) arrowRotVal.textContent = '0°';
      if (arrowScaleSlider) arrowScaleSlider.value = '100';
      if (arrowScaleVal) arrowScaleVal.textContent = '100%';
      wmXPct = null;
      wmYPct = 3.96;
      wmScale = 1.0;
      if (wmScaleSlider) wmScaleSlider.value = '100';
      if (wmScaleVal) wmScaleVal.textContent = '100%';
      scrimXPct = null;
      scrimYPct = null;
      scrimWPct = 100;
      scrimHPct = 43.75;
      scrimOpacity = 1.0;
      if (scrimHSlider) scrimHSlider.value = '44';
      if (scrimHVal) scrimHVal.textContent = '44%';
      if (scrimWSlider) scrimWSlider.value = '100';
      if (scrimWVal) scrimWVal.textContent = '100%';
      if (scrimOpSlider) scrimOpSlider.value = '100';
      if (scrimOpVal) scrimOpVal.textContent = '100%';
      resetTextPositions();
      updateLivePreview();
    });
  }

  if (btnCopyCap && capTextarea) {
    btnCopyCap.addEventListener('click', async () => {
      if (!capTextarea.value.trim()) return;
      await safeCopyText(capTextarea.value);
      const orig = btnCopyCap.textContent;
      btnCopyCap.textContent = '✅ Copied!';
      setTimeout(() => { btnCopyCap.textContent = orig; }, 1800);
    });
  }

  async function submitNewsCreatorComposite(targetVideoPath, pctOffset = 0, pctSpan = 100) {
    const res = await fetch('/api/news-creator/render', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        video_path: targetVideoPath,
        theme_id: currentThemeId,
        watermark_text: wmInp ? wmInp.value : 'falconspido.com',
        show_watermark: !showWmChk || showWmChk.checked,
        watermark_pos: wmPosSel ? wmPosSel.value : 'top-right',
        watermark_bg_style: getSelectedWmBgStyle(),
        watermark_logo_url: currentWmLogoUrl,
        watermark_x_pct: wmXPct,
        watermark_y_pct: wmYPct,
        watermark_scale: wmScale,
        top_banner_text: topBannerInp ? topBannerInp.value : '',
        top_banner_x_pct: textPositions.topBanner.x,
        top_banner_y_pct: textPositions.topBanner.y,
        kicker_text: kickerInp ? kickerInp.value : '',
        kicker_x_pct: textPositions.kicker.x,
        kicker_y_pct: textPositions.kicker.y,
        highlight_headline: highlightInp ? highlightInp.value : '',
        highlight_x_pct: textPositions.highlight.x,
        highlight_y_pct: textPositions.highlight.y,
        main_headline: headlineInp ? headlineInp.value : '',
        headline_x_pct: textPositions.headline.x,
        headline_y_pct: textPositions.headline.y,
        sub_quote: quoteInp ? quoteInp.value : '',
        quote_x_pct: textPositions.quote.x,
        quote_y_pct: textPositions.quote.y,
        credit_handle: creditInp ? creditInp.value : '',
        caption_full: capTextarea ? capTextarea.value : '',
        inset_image_url: currentInsetUrl,
        show_inset: !showInsetChk || showInsetChk.checked,
        inset_shape: insetShape,
        inset_x_pct: insetXPct,
        inset_y_pct: insetYPct,
        inset_size_px: insetSizePx,
        arrow_style: arrowStyle,
        arrow_x_pct: arrowXPct,
        arrow_y_pct: arrowYPct,
        arrow_rotate: arrowRotate,
        arrow_scale: arrowScale,
        arrow_flip: arrowFlip,
        arrow_curve: arrowCurve,
        fit_mode: fitSel ? fitSel.value : 'cover',
        sync_to_downloads: Boolean(syncDlChk && syncDlChk.checked),
        voice_mode: reelVoiceModeSel ? reelVoiceModeSel.value : 'keep_original',
        voice_name: reelVoiceSel ? reelVoiceSel.value : (urlVoiceSel ? urlVoiceSel.value : 'Puck'),
        emotion_style: reelEmotionSel ? reelEmotionSel.value : (urlEmotionSel ? urlEmotionSel.value : 'high-energy viral storytelling'),
        voiceover_text: (reelVoTextInp && reelVoTextInp.value.trim()) ? reelVoTextInp.value.trim() : ((urlScriptInp && urlScriptInp.value.trim()) ? urlScriptInp.value.trim() : ''),
        scrim_color: scrimColor,
        scrim_x_pct: getResolvedScrimCoords().curX,
        scrim_y_pct: getResolvedScrimCoords().curY,
        scrim_w_pct: scrimWPct,
        scrim_h_pct: scrimHPct,
        scrim_opacity: scrimOpacity,
      })
    });
    const data = await parseApiJson(res);
    if (!data.success) {
      throw new Error(data.message || 'Could not start HD News Reel render');
    }
    pollNewsProgress(pctOffset, pctSpan);
  }

  function pollNewsProgress(pctOffset = 0, pctSpan = 100) {
    if (newsPollInterval) {
      clearInterval(newsPollInterval);
      newsPollInterval = null;
    }
    newsPollInterval = setInterval(async () => {
      try {
        const res = await fetch(`/api/news-creator/progress?t=${Date.now()}`, { cache: 'no-store' });
        const data = await parseApiJson(res);
        const rawPct = data.percentage || 0;
        const pct = Math.round(pctOffset + (rawPct / 100) * pctSpan);
        if (progFill) progFill.style.width = `${pct}%`;
        if (progPct) progPct.textContent = `${pct}%`;
        if (progDet) progDet.textContent = data.message || 'Compositing...';

        if (data.status === 'completed') {
          clearInterval(newsPollInterval);
          newsPollInterval = null;
          if (progStep) progStep.textContent = '🎉 Ready!';
          if (btnRenderNews) {
            btnRenderNews.disabled = false;
            btnRenderNews.textContent = getNewsRenderBtnIdleText();
          }
          if (data.result && data.result.video_filename) {
            const url = `/output/${data.result.video_filename}?t=${Date.now()}`;
            if (outPlayer) {
              outPlayer.src = url;
              safePlayVideo(outPlayer);
            }
            if (outDl) {
              outDl.href = url;
              outDl.setAttribute('download', data.result.video_filename);
            }
            if (outBox) outBox.style.display = 'flex';
            loadRecentVideos();
          }
        } else if (data.status === 'failed') {
          clearInterval(newsPollInterval);
          newsPollInterval = null;
          if (btnRenderNews) {
            btnRenderNews.disabled = false;
            btnRenderNews.textContent = getNewsRenderBtnIdleText();
          }
          alert('Render Error: ' + (data.error || 'Unknown error'));
        }
      } catch (e) {
        console.error('News poll error:', e);
      }
    }, 1000);
  }

  if (btnRenderNews) {
    btnRenderNews.addEventListener('click', async () => {
      if (newsSourceMode === 'video') {
        if (!currentVideoPath) {
          alert('Pehle video select ya upload karein, ya upar "From Link / GitHub Repo" tab select karein.');
          return;
        }
        btnRenderNews.disabled = true;
        btnRenderNews.textContent = '⏳ Rendering HD 1080×1920 Reel...';
        if (progCard) progCard.style.display = 'block';
        if (outBox) outBox.style.display = 'none';
        if (progStep) progStep.textContent = 'Compositing HD News Reel...';
        if (progFill) progFill.style.width = '5%';
        if (progPct) progPct.textContent = '5%';
        try {
          await submitNewsCreatorComposite(currentVideoPath);
        } catch (err) {
          alert('Render failed: ' + (err && err.message ? err.message : err));
          btnRenderNews.disabled = false;
          btnRenderNews.textContent = getNewsRenderBtnIdleText();
        }
        return;
      }

      const rawUrl = (urlInp && urlInp.value ? urlInp.value : '').trim();
      if (!rawUrl) {
        alert('Pehle GitHub repo ya Website URL enter karein (ya Trending hub se select karein).');
        if (urlInp) urlInp.focus();
        return;
      }

      btnRenderNews.disabled = true;
      btnRenderNews.textContent = '⏳ Step 1/2: Building Link Video...';
      if (progCard) progCard.style.display = 'block';
      if (outBox) outBox.style.display = 'none';
      if (progStep) progStep.textContent = 'Step 1/2: Building Base Link Video...';
      if (progFill) progFill.style.width = '6%';
      if (progPct) progPct.textContent = '6%';
      if (progDet) progDet.textContent = `Preparing ${rawUrl}...`;

      try {
        let rData = { repo_name: rawUrl, source_type: activeNewsRepoObj && activeNewsRepoObj.source_type ? activeNewsRepoObj.source_type : null };
        if (lastResearchedUrl !== rawUrl) {
          if (progDet) progDet.textContent = `Researching ${rawUrl} & filling overlays...`;
          rData = await researchNewsUrlIntoOverlays(rawUrl, false);
        }

        const urlEngine = urlEngineSel ? urlEngineSel.value : 'classic';
        const urlLang = urlLangSel ? urlLangSel.value : 'english';
        const wmVal = (wmInp && wmInp.value.trim()) ? wmInp.value.trim() : 'falconspido.com';
        const promoVal = (urlPromoInp && urlPromoInp.value.trim()) ? urlPromoInp.value.trim() : wmVal;
        const customVoScript = (urlScriptInp && urlScriptInp.value.trim()) ? urlScriptInp.value.trim() : null;

        if (progFill) progFill.style.width = '14%';
        if (progPct) progPct.textContent = '14%';
        if (progDet) progDet.textContent = `Rendering ${urlEngine} (${urlVoiceSel ? urlVoiceSel.value : 'Puck'}) for ${rData.repo_name || rawUrl}...`;

        const startRes = await fetch('/api/render', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            ...buildStudioSettingsPayload(),
            repo_name: rData.repo_name || rawUrl,
            source_type: rData.source_type || null,
            visual_engine: urlEngine,
            script_lang: urlLang,
            voice_name: urlVoiceSel ? urlVoiceSel.value : 'Puck',
            emotion_style: urlEmotionSel ? urlEmotionSel.value : 'high-energy viral storytelling',
            mascot_mode: urlMascotSel ? urlMascotSel.value : 'auto',
            fx_preset: urlFxSel ? urlFxSel.value : 'auto',
            bg_theme: urlBgSel ? urlBgSel.value : 'claude-paper',
            caption_style: urlCapStyleSel ? urlCapStyleSel.value : 'hormozi-classic',
            cut_pace: urlCutPaceSel ? urlCutPaceSel.value : 'balanced',
            aspect_ratio: urlRatioSel ? urlRatioSel.value : '9:16',
            scroll_speed: urlScrollInp ? parseFloat(urlScrollInp.value) : 28,
            script_mode: urlScriptModeSel ? urlScriptModeSel.value : (rData.source_type === 'website' ? 'promo' : 'repo'),
            promo_url: promoVal,
            brand_text: wmVal,
            audio_fx: urlAudioFxChk ? Boolean(urlAudioFxChk.checked) : true,
            enhance_assets: urlEnhanceChk ? Boolean(urlEnhanceChk.checked) : true,
            sync_to_downloads: urlSyncDlChk ? Boolean(urlSyncDlChk.checked) : false,
            custom_script: customVoScript,
          })
        });
        const startData = await parseApiJson(startRes);
        if (!startData.success) {
          throw new Error(startData.message || 'Could not start link video render.');
        }

        let generatedPath = '';
        while (true) {
          await new Promise(r => setTimeout(r, 1200));
          const pRes = await fetch(`/api/progress?t=${Date.now()}`, { cache: 'no-store' });
          const pData = await parseApiJson(pRes);
          const rawPct = Number(pData.percentage) || 0;
          const scaledPct = Math.round(14 + (rawPct / 100) * 51);
          if (progFill) progFill.style.width = `${scaledPct}%`;
          if (progPct) progPct.textContent = `${scaledPct}%`;
          if (progDet) progDet.textContent = pData.message || 'Building base link video...';
          if (pData.status === 'completed') {
            const videoFilename = (pData.result && pData.result.video_filename) || '';
            await loadNewsMeta(false);
            if (videoFilename && localSel) {
              const matchedOpt = Array.from(localSel.options).find(o =>
                o.value.endsWith('/' + videoFilename) ||
                o.value.endsWith('\\' + videoFilename) ||
                o.value === videoFilename
              );
              generatedPath = matchedOpt ? matchedOpt.value : `output/${videoFilename}`;
              if (matchedOpt) localSel.value = generatedPath;
            }
            if (!generatedPath && videoFilename) generatedPath = `output/${videoFilename}`;
            if (generatedPath) setSelectedVideo(generatedPath, videoFilename || generatedPath, true, false);
            break;
          }
          if (pData.status === 'failed') {
            throw new Error(pData.error || pData.message || 'Base link video render failed.');
          }
        }

        if (!generatedPath) {
          throw new Error('Base video completed without an output filename.');
        }

        btnRenderNews.textContent = '⏳ Step 2/2: Compositing News Overlays...';
        if (progStep) progStep.textContent = 'Step 2/2: Compositing 1080×1920 News Overlays...';
        if (progFill) progFill.style.width = '68%';
        if (progPct) progPct.textContent = '68%';

        await submitNewsCreatorComposite(generatedPath, 65, 35);
      } catch (err) {
        alert('Render failed: ' + (err && err.message ? err.message : err));
        btnRenderNews.disabled = false;
        btnRenderNews.textContent = getNewsRenderBtnIdleText();
      }
    });
  }

  const newsViewObsTarget = document.getElementById('news-studio-view');
  if (newsViewObsTarget && typeof MutationObserver !== 'undefined') {
    const newsVisObs = new MutationObserver(() => {
      if (newsViewObsTarget.style.display !== 'none') {
        requestAnimationFrame(() => updateLivePreview());
      }
    });
    newsVisObs.observe(newsViewObsTarget, { attributes: true, attributeFilter: ['style'] });
  }
  window.addEventListener('resize', () => {
    if (newsViewObsTarget && newsViewObsTarget.style.display !== 'none') {
      updateLivePreview();
    }
  });

  loadNewsMeta(true);
  applyHashRoute();
  setTimeout(() => {
    if (newsTrendSel && newsTrendSel.options.length <= 1) {
      if (Array.isArray(currentTrendingList) && currentTrendingList.length) {
        populateNewsTrendingSelect(currentTrendingList);
      } else {
        loadNewsTrendingFeed(newsTrendSourceSel ? newsTrendSourceSel.value : 'github', false);
      }
    }
  }, 800);
})();
