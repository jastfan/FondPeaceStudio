"""
Procedural Multi-Rig Animated Character & Sprite Engine for FalconSpido Pro Motion (Phase 3).
Inspired by:
  - stickman-video-director-official (stage-v7 squash/stretch, shockRing, presenter gestures, sketch ink)
  - aseprite/aseprite (discrete quantized frame timing & crispEdges sprite layers)
  - Animate.css (anticipation -> overshoot spring curves)
Supports 5 distinct studio actors driven deterministically by global time `t`, scene time `lt`, and 30fps `voice` amplitude:
  'sketch' | 'zeke' | 'pixel' | 'bot' | 'classic'
"""


def get_character_renderer_js() -> str:
    """
    Returns clean self-contained JavaScript providing `buildCharacterSvg(opts)`
    for both full-stage integrated character acting and compact Corner Reactor PiP badges.
    """
    return r"""
function _charClamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

function _charEaseOutBack(x) {
  x = _charClamp(x, 0, 1);
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
}

function buildCharacterSvg(opts) {
  const t = Number(opts.t || 0);
  const lt = opts.lt !== undefined ? Number(opts.lt) : (t % 3.5);
  const voice = _charClamp(Number(opts.voice || 0), 0, 1);
  const style = String(opts.style || 'sketch');   // 'sketch' | 'zeke' | 'pixel' | 'bot' | 'classic'
  const mood = String(opts.mood || 'explain');    // 'hook' | 'shock' | 'explain' | 'win' | 'type' | 'point' | 'chart'
  const darkBg = Boolean(opts.darkBg);
  const fullStage = Boolean(opts.fullStage);
  const bubbleText = String(opts.bubbleText || '');
  const facing = Number(opts.facing || 1) < 0 ? -1 : 1;

  // Discrete quantized frame clock for Aseprite pixel sprite style (10fps stepped sprite motion)
  const animT = style === 'pixel' ? Math.floor(t * 10) / 10 : t;
  const animLt = style === 'pixel' ? Math.floor(lt * 10) / 10 : lt;

  // Smooth stage walk-in stride & landing squash/stretch physics (Shotcraft + stage-v7)
  const enterP = _charClamp(animLt / 0.30, 0, 1);
  const strideIn = fullStage ? (1 - _charEaseOutBack(_charClamp(animLt / 0.36, 0, 1))) * -22 * facing : 0;
  const landBounce = enterP < 1 ? Math.sin(enterP * Math.PI) : 0;
  const beatSquash = voice > 0.45 ? Math.sin(animT * 14) * 0.035 : 0;
  const sx = (1.0 + landBounce * 0.14 - beatSquash) * facing;
  const sy = 1.0 - landBounce * 0.12 + beatSquash;

  const walkCycle = Math.sin(animT * 5.2);
  const bobY = (mood === 'win'
    ? -Math.abs(Math.sin(animT * 7.5)) * 9
    : Math.sin(animT * 4.6) * (2.6 + voice * 3.0)) - landBounce * 8;
  const headTilt = Math.sin(animT * 2.9) * (3.2 + voice * 4.8);
  const gazeX = mood === 'point' || mood === 'chart' ? 2.4 : Math.sin(animT * 1.35) * 1.8;

  const blinkPhase = (t * 0.44) % 1.0;
  const isBlinking = blinkPhase > 0.945;

  const strokeCol = darkBg ? '#f8fafc' : '#18181b';
  const mutedInk = darkBg ? '#cbd5e1' : '#3f3f46';
  const accent = opts.accent || (
    style === 'zeke' ? '#ef4444'
    : (style === 'bot' ? '#38bdf8'
    : (style === 'pixel' ? '#a855f7'
    : (style === 'sketch' ? '#f59e0b' : '#d95d39')))
  );

  // Expanding ShockRing + Comic Action Lines on scene impact (first 0.48s)
  const ringP = _charClamp(animLt / 0.48, 0, 1);
  let fxBack = '';
  if (fullStage && ringP > 0 && ringP < 0.98) {
    const rRad = 28 + ringP * 76;
    const rOp = (1 - ringP) * 0.58;
    fxBack += `<circle cx="130" cy="118" r="${rRad.toFixed(1)}" fill="none" stroke="${accent}" stroke-width="${(3.2 * (1 - ringP) + 0.6).toFixed(1)}" opacity="${rOp.toFixed(2)}" stroke-dasharray="10 6"/>`;
  }
  if (mood === 'shock' || mood === 'hook' || mood === 'win') {
    const burstOp = mood === 'shock' ? 0.78 : 0.45 + 0.3 * Math.sin(animT * 9);
    const rot = (animT * 16) % 360;
    fxBack += `
      <g opacity="${_charClamp(burstOp, 0.15, 0.9).toFixed(2)}" transform="rotate(${(rot * 0.12).toFixed(1)}, 130, 82)">
        <line x1="64" y1="42" x2="76" y2="54" stroke="${accent}" stroke-width="3" stroke-linecap="round"/>
        <line x1="56" y1="68" x2="70" y2="70" stroke="${accent}" stroke-width="2.6" stroke-linecap="round"/>
        <line x1="196" y1="42" x2="184" y2="54" stroke="${accent}" stroke-width="3" stroke-linecap="round"/>
        <line x1="204" y1="68" x2="190" y2="70" stroke="${accent}" stroke-width="2.6" stroke-linecap="round"/>
      </g>`;
  }

  // Ground shadow scales smoothly with jump height
  const shadowScale = _charClamp(1.0 + bobY * 0.02, 0.62, 1.15);
  const groundShadow = fullStage
    ? `<ellipse cx="130" cy="206" rx="${(44 * shadowScale).toFixed(1)}" ry="${(7.5 * shadowScale).toFixed(1)}" fill="${darkBg ? 'rgba(0,0,0,0.52)' : 'rgba(24,24,27,0.16)'}"/>`
    : '';

  // ===================== STYLE: ASEPRITE PIXEL HERO =====================
  if (style === 'pixel') {
    const pBob = Math.round(bobY * 0.6);
    const pArmLift = (mood === 'win' || mood === 'hook' || voice > 0.35) ? -6 : (mood === 'type' ? Math.round(Math.sin(animT * 18) * 3) : 0);
    const mouthStep = voice > 0.55 ? 3 : (voice > 0.22 ? 2 : 1);
    const visorGlow = mood === 'win' ? '#4ade80' : (mood === 'shock' ? '#fb7185' : '#38bdf8');
    const stepL = mood === 'win' ? -3 : Math.round(walkCycle * 2.5);
    const stepR = mood === 'win' ? -3 : Math.round(-walkCycle * 2.5);
    const vb = fullStage ? '0 0 260 225' : '38 14 184 196';
    const footProp = mood === 'win'
      ? `<g transform="translate(182, 46)">
           <rect x="0" y="0" width="24" height="18" fill="#f59e0b"/>
           <rect x="6" y="18" width="12" height="8" fill="#d97706"/>
           <rect x="4" y="4" width="6" height="6" fill="#fef3c7"/>
         </g>`
      : (mood === 'hook' || mood === 'shock'
          ? `<g transform="translate(184, 34)">
               <rect x="0" y="0" width="16" height="16" fill="#facc15"/>
               <rect x="4" y="16" width="8" height="6" fill="#94a3b8"/>
               <rect x="4" y="4" width="4" height="4" fill="#ffffff"/>
             </g>`
          : (mood === 'type'
              ? `<g transform="translate(76, 146)">
                   <rect x="0" y="0" width="108" height="10" fill="#334155"/>
                   <rect x="14" y="-18" width="80" height="20" fill="#0f172a"/>
                   <rect x="20" y="-12" width="42" height="4" fill="#38bdf8"/>
                   <rect x="20" y="-4" width="28" height="4" fill="#4ade80"/>
                 </g>`
              : ''));

    return `
      <svg viewBox="${vb}" width="100%" height="100%" shape-rendering="crispEdges" xmlns="http://www.w3.org/2000/svg">
        ${groundShadow}
        ${fxBack}
        <g transform="translate(0, ${pBob})">
          <!-- Pixel Antenna + Crown Hair -->
          <rect x="126" y="20" width="8" height="10" fill="#a855f7"/>
          <rect x="122" y="12" width="16" height="8" fill="#38bdf8"/>
          <rect x="98" y="30" width="64" height="10" fill="#7c3aed"/>
          <rect x="90" y="38" width="80" height="10" fill="#8b5cf6"/>
          <!-- Pixel Head -->
          <rect x="94" y="48" width="72" height="54" fill="#fde68a"/>
          <rect x="90" y="48" width="6" height="48" fill="#18181b"/>
          <rect x="164" y="48" width="6" height="48" fill="#18181b"/>
          <rect x="94" y="100" width="72" height="6" fill="#18181b"/>
          <!-- Crisp Cyborg/Gamer Visor & Eyes -->
          <rect x="98" y="60" width="64" height="20" fill="#0f172a"/>
          ${isBlinking
            ? `<rect x="106" y="68" width="16" height="4" fill="${visorGlow}"/><rect x="138" y="68" width="16" height="4" fill="${visorGlow}"/>`
            : `<rect x="108" y="64" width="14" height="12" fill="${visorGlow}"/><rect x="138" y="64" width="14" height="12" fill="${visorGlow}"/>
               <rect x="110" y="66" width="5" height="5" fill="#ffffff"/><rect x="140" y="66" width="5" height="5" fill="#ffffff"/>`}
          <!-- Pixel Mouth (Audio Stepped) -->
          ${mouthStep === 3
            ? `<rect x="118" y="86" width="24" height="10" fill="#ef4444"/><rect x="122" y="86" width="16" height="3" fill="#ffffff"/>`
            : (mouthStep === 2
                ? `<rect x="120" y="88" width="20" height="6" fill="#ef4444"/>`
                : `<rect x="122" y="90" width="16" height="4" fill="#18181b"/>`)}
          <!-- Pixel Hoodie Torso -->
          <rect x="98" y="106" width="64" height="54" fill="#6366f1"/>
          <rect x="110" y="114" width="40" height="28" fill="#4f46e5"/>
          <rect x="118" y="122" width="24" height="12" fill="#38bdf8"/>
          <!-- Pixel Arms -->
          <rect x="74" y="${108 + (mood === 'win' ? -18 : 0)}" width="24" height="16" fill="#818cf8"/>
          <rect x="74" y="${124 + (mood === 'win' ? -18 : 0)}" width="16" height="18" fill="#fde68a"/>
          <rect x="162" y="${108 + pArmLift}" width="26" height="16" fill="#818cf8"/>
          <rect x="174" y="${116 + pArmLift}" width="18" height="18" fill="#fde68a"/>
          <!-- Pixel Legs + Chunky Sneakers -->
          <rect x="104" y="${160 + stepL}" width="18" height="28" fill="#1e293b"/>
          <rect x="96" y="${186 + stepL}" width="28" height="14" fill="#ef4444"/>
          <rect x="96" y="${196 + stepL}" width="28" height="4" fill="#ffffff"/>
          <rect x="138" y="${160 + stepR}" width="18" height="28" fill="#1e293b"/>
          <rect x="136" y="${186 + stepR}" width="28" height="14" fill="#ef4444"/>
          <rect x="136" y="${196 + stepR}" width="28" height="4" fill="#ffffff"/>
          ${footProp}
        </g>
        ${bubbleText ? `<g transform="translate(12, 16)"><rect x="0" y="0" width="84" height="28" fill="#ffffff" stroke="#18181b" stroke-width="3"/><text x="42" y="19" font-family="monospace" font-size="13" font-weight="900" fill="#18181b" text-anchor="middle">${bubbleText}</text></g>` : ''}
      </svg>`;
  }

  // ===================== RIGGED ARTICULATED VECTOR ACTORS =====================
  // Compute articulated joint coordinates (hips, knees, sneakers, shoulders, elbows, hands)
  const shoulderL = { x: 110, y: 116 };
  const shoulderR = { x: 150, y: 116 };

  // Dynamic bent knees & grounded sneakers
  const kneeOffset = Math.sin(animT * 5.2) * 5;
  const footLiftL = mood === 'win' ? -10 : Math.max(0, Math.sin(animT * 5.2)) * -7;
  const footLiftR = mood === 'win' ? -10 : Math.max(0, -Math.sin(animT * 5.2)) * -7;

  const legL = `M 118 158 Q ${104 + kneeOffset * 0.5} 178 106 ${197 + footLiftL}`;
  const legR = `M 142 158 Q ${156 - kneeOffset * 0.5} 178 154 ${197 + footLiftR}`;
  const shoeLX = 104, shoeLY = 198 + footLiftL;
  const shoeRX = 156, shoeRY = 198 + footLiftR;

  // Expressive gesture arm choreography (anticipation + gesture arc + open cartoon hand)
  const sway = Math.sin(animT * 6.2) * (6 + voice * 13);
  let lElbow = { x: 84, y: 132 }, lHand = { x: 76, y: 146 + sway * 0.25 };
  let rElbow = { x: 176, y: 124 }, rHand = { x: 194, y: 102 - sway * 0.45 };
  let propHtml = '';

  if (mood === 'hook') {
    lElbow = { x: 86, y: 138 }; lHand = { x: 96, y: 150 };
    rElbow = { x: 178, y: 92 }; rHand = { x: 194, y: 64 - voice * 7 };
    propHtml = `
      <g transform="translate(204, 46)">
        <circle cx="0" cy="0" r="14" fill="#fef08a" stroke="${strokeCol}" stroke-width="2.6"/>
        <path d="M -5 10 L 5 10 L 4 17 L -4 17 Z" fill="#94a3b8" stroke="${strokeCol}" stroke-width="2"/>
        <path d="M 0 -22 L 0 -28 M -16 -14 L -22 -19 M 16 -14 L 22 -19" stroke="#facc15" stroke-width="2.8" stroke-linecap="round"/>
      </g>`;
  } else if (mood === 'shock') {
    lElbow = { x: 76, y: 102 }; lHand = { x: 90, y: 74 + bobY * 0.4 };
    rElbow = { x: 184, y: 102 }; rHand = { x: 170, y: 74 + bobY * 0.4 };
    propHtml = `
      <g transform="translate(204, 44) rotate(${(Math.sin(animT * 18) * 8).toFixed(1)})">
        <rect x="-18" y="-14" width="36" height="24" rx="10" fill="#ef4444" stroke="${strokeCol}" stroke-width="2.4"/>
        <text x="0" y="4" font-size="16" font-weight="900" fill="#ffffff" text-anchor="middle">?!</text>
      </g>`;
  } else if (mood === 'win') {
    lElbow = { x: 80, y: 88 }; lHand = { x: 68, y: 56 };
    rElbow = { x: 180, y: 88 }; rHand = { x: 192, y: 56 };
    propHtml = `
      <g transform="translate(204, 42)">
        <path d="M -12 -10 L 12 -10 L 8 6 Q 0 12 -8 6 Z" fill="#f59e0b" stroke="${strokeCol}" stroke-width="2.4"/>
        <rect x="-3" y="9" width="6" height="8" fill="#d97706"/>
        <rect x="-10" y="16" width="20" height="5" rx="2" fill="#b45309"/>
        <polygon points="-24,-14 -21,-8 -15,-7 -20,-3 -18,3 -24,0 -30,3 -28,-3 -33,-7 -27,-8" fill="#facc15"/>
      </g>`;
  } else if (mood === 'type') {
    const tapL = Math.sin(animT * 24) * 5;
    const tapR = Math.cos(animT * 24) * 5;
    lElbow = { x: 88, y: 132 }; lHand = { x: 102, y: 142 + tapL };
    rElbow = { x: 172, y: 132 }; rHand = { x: 158, y: 142 + tapR };
    propHtml = `
      <g transform="translate(92, 138)">
        <rect x="0" y="10" width="76" height="8" rx="3" fill="#475569" stroke="${strokeCol}" stroke-width="2"/>
        <rect x="8" y="-14" width="60" height="24" rx="4" fill="#0f172a" stroke="${accent}" stroke-width="2.2"/>
        <line x1="16" y1="-6" x2="46" y2="-6" stroke="#38bdf8" stroke-width="2.6" stroke-linecap="round"/>
        <line x1="16" y1="1" x2="56" y2="1" stroke="#4ade80" stroke-width="2.6" stroke-linecap="round"/>
      </g>`;
  } else if (mood === 'point' || mood === 'chart') {
    lElbow = { x: 86, y: 138 }; lHand = { x: 96, y: 152 };
    rElbow = { x: 184, y: 104 }; rHand = { x: 222, y: 84 - sway * 0.3 };
    propHtml = `
      <g>
        <line x1="224" y1="82" x2="246" y2="66" stroke="${accent}" stroke-width="3" stroke-dasharray="4 3" stroke-linecap="round"/>
        <circle cx="248" cy="64" r="5" fill="${accent}"/>
      </g>`;
  }

  const headFill = style === 'bot' ? (darkBg ? '#0f172a' : '#e2e8f0') : (darkBg ? '#fffbeb' : '#ffffff');
  const mouthOpen = 2.0 + voice * 11.0;
  const eyeScaleY = isBlinking ? 0.14 : (mood === 'shock' ? 1.28 : 1.0);
  const browLift = mood === 'shock' ? -5 : (mood === 'hook' ? -3 : (mood === 'win' ? -2.5 : 0));

  const leftArmPath = `M ${shoulderL.x} ${shoulderL.y} Q ${lElbow.x} ${lElbow.y} ${lHand.x} ${lHand.y}`;
  const rightArmPath = `M ${shoulderR.x} ${shoulderR.y} Q ${rElbow.x} ${rElbow.y} ${rHand.x} ${rHand.y}`;

  // Cartoon Hands (open rounded mittens/palms so arms feel alive, not bare sticks)
  const handsSvg = style === 'bot'
    ? `<circle cx="${lHand.x}" cy="${lHand.y}" r="6.5" fill="${accent}" stroke="${strokeCol}" stroke-width="2.2"/>
       <circle cx="${rHand.x}" cy="${rHand.y}" r="6.5" fill="${accent}" stroke="${strokeCol}" stroke-width="2.2"/>`
    : `<circle cx="${lHand.x}" cy="${lHand.y}" r="6.2" fill="${headFill}" stroke="${strokeCol}" stroke-width="2.6"/>
       <circle cx="${rHand.x}" cy="${rHand.y}" r="6.2" fill="${headFill}" stroke="${strokeCol}" stroke-width="2.6"/>`;

  // Sneakers / Servo Thrusters
  const feetSvg = style === 'bot'
    ? `<path d="M 110 162 L 150 162 L 142 182 L 118 182 Z" fill="#1e293b" stroke="${accent}" stroke-width="2.5"/>
       <polygon points="122,183 138,183 130,${(198 + Math.sin(animT * 28) * 5).toFixed(1)}" fill="#38bdf8"/>`
    : `<g>
         <path d="${legL}" fill="none" stroke="${strokeCol}" stroke-width="${style === 'classic' ? 4.8 : 5.6}" stroke-linecap="round"/>
         <path d="${legR}" fill="none" stroke="${strokeCol}" stroke-width="${style === 'classic' ? 4.8 : 5.6}" stroke-linecap="round"/>
         <!-- Left Sneaker -->
         <path d="M ${shoeLX - 13} ${shoeLY + 4} Q ${shoeLX - 12} ${shoeLY - 7} ${shoeLX + 6} ${shoeLY - 4} L ${shoeLX + 8} ${shoeLY + 4} Z" fill="${accent}" stroke="${strokeCol}" stroke-width="2.5"/>
         <line x1="${shoeLX - 13}" y1="${shoeLY + 4}" x2="${shoeLX + 9}" y2="${shoeLY + 4}" stroke="#ffffff" stroke-width="2.5" stroke-linecap="round"/>
         <!-- Right Sneaker -->
         <path d="M ${shoeRX - 8} ${shoeRY + 4} L ${shoeRX - 6} ${shoeRY - 4} Q ${shoeRX + 12} ${shoeRY - 7} ${shoeRX + 13} ${shoeRY + 4} Z" fill="${accent}" stroke="${strokeCol}" stroke-width="2.5"/>
         <line x1="${shoeRX - 9}" y1="${shoeRY + 4}" x2="${shoeRX + 13}" y2="${shoeRY + 4}" stroke="#ffffff" stroke-width="2.5" stroke-linecap="round"/>
       </g>`;

  // Torso Silhouette per actor
  let torsoSvg = '';
  if (style === 'zeke') {
    torsoSvg = `
      <path d="M 106 106 L 154 106 L 160 162 Q 130 167 100 162 Z" fill="#f59e0b" stroke="${strokeCol}" stroke-width="3.4" stroke-linejoin="round"/>
      <rect x="116" y="132" width="28" height="20" rx="5" fill="#d97706" stroke="${strokeCol}" stroke-width="2"/>
      <line x1="124" y1="108" x2="124" y2="124" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round"/>
      <line x1="136" y1="108" x2="136" y2="124" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round"/>`;
  } else if (style === 'sketch') {
    torsoSvg = `
      <path d="M 108 106 L 152 106 L 157 160 Q 130 165 103 160 Z" fill="${darkBg ? '#334155' : '#fef3c7'}" stroke="${strokeCol}" stroke-width="3.8" stroke-linejoin="round"/>
      <path d="M 122 106 L 130 118 L 138 106" fill="none" stroke="${accent}" stroke-width="3" stroke-linecap="round"/>`;
  } else if (style === 'bot') {
    torsoSvg = `
      <rect x="106" y="106" width="48" height="54" rx="13" fill="#0f172a" stroke="${accent}" stroke-width="3"/>
      <circle cx="130" cy="130" r="10" fill="${accent}" fill-opacity="0.25" stroke="${accent}" stroke-width="2.2"/>
      <circle cx="130" cy="130" r="${(4 + voice * 4).toFixed(1)}" fill="${accent}"/>`;
  } else {
    // Classic Director with crisp suit collar / tie
    torsoSvg = `
      <line x1="130" y1="104" x2="130" y2="160" stroke="${strokeCol}" stroke-width="5.2" stroke-linecap="round"/>
      <polygon points="130,110 124,132 130,140 136,132" fill="${accent}" stroke="${strokeCol}" stroke-width="1.8"/>`;
  }

  // Headgear per actor
  let hatSvg = '';
  const pomLag = -bobY * 0.45;
  if (style === 'zeke') {
    hatSvg = `
      <path d="M 96 62 C 96 28, 164 28, 164 62 Z" fill="#ef4444" stroke="${strokeCol}" stroke-width="3.2"/>
      <rect x="92" y="57" width="76" height="12" rx="6" fill="#dc2626" stroke="${strokeCol}" stroke-width="3"/>
      <circle cx="130" cy="${(32 + pomLag).toFixed(1)}" r="8" fill="#ffffff" stroke="${strokeCol}" stroke-width="2.6"/>`;
  } else if (style === 'sketch') {
    hatSvg = `
      <path d="M 106 46 Q 118 28 134 38 Q 146 26 154 44 Q 162 40 158 50" fill="none" stroke="${strokeCol}" stroke-width="3.6" stroke-linecap="round"/>`;
  } else if (style === 'bot') {
    hatSvg = `
      <line x1="130" y1="42" x2="130" y2="25" stroke="${accent}" stroke-width="3.5" stroke-linecap="round"/>
      <circle cx="130" cy="21" r="6" fill="${accent}"/>`;
  } else {
    hatSvg = `<path d="M 116 47 Q 126 32 138 40 Q 146 33 150 46" fill="none" stroke="${strokeCol}" stroke-width="3.2" stroke-linecap="round"/>`;
  }

  // Eyes / Cyber Visor EQ + Mouth synced cleanly to audio voice energy
  let faceInner = '';
  if (style === 'bot') {
    const bars = [0.45, 0.85, 1.0, 0.8, 0.5].map((w, idx) => {
      const h = Math.max(3, Math.round((3 + voice * 13) * w * (0.7 + 0.3 * Math.sin(animT * 18 + idx))));
      const bx = 109 + idx * 9;
      return `<rect x="${bx}" y="${78 - h / 2}" width="6" height="${h}" rx="2" fill="${accent}"/>`;
    }).join('');
    faceInner = `
      <rect x="102" y="64" width="56" height="28" rx="12" fill="#020617" stroke="${accent}" stroke-width="2.4"/>
      ${bars}`;
  } else {
    const eyeW = mood === 'shock' ? 6.2 : 5.4;
    const eyeH = (6.4 * eyeScaleY).toFixed(2);
    const mouthSvg = voice > 0.16
      ? `<ellipse cx="130" cy="91" rx="8.5" ry="${mouthOpen.toFixed(1)}" fill="#ef4444" stroke="${strokeCol}" stroke-width="2.3"/>
         ${voice > 0.42 ? `<path d="M 124 ${87 + mouthOpen * 0.2} Q 130 85 136 ${87 + mouthOpen * 0.2}" stroke="#ffffff" stroke-width="2" fill="none"/>` : ''}`
      : (mood === 'shock'
          ? `<circle cx="130" cy="91" r="5.4" fill="#ef4444" stroke="${strokeCol}" stroke-width="2.2"/>`
          : `<path d="M 118 88 Q 130 ${mood === 'win' ? 99 : 95} 142 88" fill="none" stroke="${strokeCol}" stroke-width="2.8" stroke-linecap="round"/>`);
    faceInner = `
      <!-- Brows -->
      <path d="M 110 ${59 + browLift} Q 118 ${55 + browLift} 124 ${58 + browLift}" fill="none" stroke="${strokeCol}" stroke-width="2.8" stroke-linecap="round"/>
      <path d="M 136 ${58 + browLift} Q 142 ${55 + browLift} 150 ${59 + browLift}" fill="none" stroke="${strokeCol}" stroke-width="2.8" stroke-linecap="round"/>
      <!-- Expressive Cartoon Eyes with white catchlight -->
      <ellipse cx="${117 + gazeX}" cy="72" rx="${eyeW}" ry="${eyeH}" fill="${strokeCol}"/>
      <ellipse cx="${143 + gazeX}" cy="72" rx="${eyeW}" ry="${eyeH}" fill="${strokeCol}"/>
      ${!isBlinking ? `<circle cx="${118.5 + gazeX}" cy="70" r="1.8" fill="#ffffff"/><circle cx="${144.5 + gazeX}" cy="70" r="1.8" fill="#ffffff"/>` : ''}
      ${mood === 'win' ? `<circle cx="107" cy="82" r="4" fill="#fca5a5" opacity="0.65"/><circle cx="153" cy="82" r="4" fill="#fca5a5" opacity="0.65"/>` : ''}
      ${mood === 'shock' ? `<path d="M 157 52 Q 163 60 159 64 Q 155 64 157 52 Z" fill="#38bdf8" stroke="${strokeCol}" stroke-width="1.6"/>` : ''}
      ${mouthSvg}`;
  }

  const speechBubbleSvg = bubbleText
    ? `<g transform="translate(8, 12)">
         <rect x="0" y="0" width="84" height="30" rx="12" fill="#ffffff" stroke="${strokeCol}" stroke-width="2.5"/>
         <polygon points="62,29 74,29 78,39" fill="#ffffff" stroke="${strokeCol}" stroke-width="2.2"/>
         <text x="42" y="20" font-family="'Segoe UI',sans-serif" font-size="12" font-weight="900" fill="#18181b" text-anchor="middle">${bubbleText}</text>
       </g>`
    : '';

  const vb = fullStage ? '0 0 260 225' : '46 14 168 196';
  const charTransform = `translate(${strideIn.toFixed(1)}, ${bobY.toFixed(1)}) translate(130, 204) scale(${sx.toFixed(3)}, ${sy.toFixed(3)}) translate(-130, -204)`;

  return `
    <svg viewBox="${vb}" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">
      ${groundShadow}
      ${fxBack}
      <g transform="${charTransform}">
        ${feetSvg}
        <path d="${leftArmPath}" fill="none" stroke="${strokeCol}" stroke-width="4.6" stroke-linecap="round"/>
        <path d="${rightArmPath}" fill="none" stroke="${strokeCol}" stroke-width="4.6" stroke-linecap="round"/>
        ${torsoSvg}
        ${handsSvg}
        <g transform="rotate(${headTilt.toFixed(1)}, 130, 96)">
          <circle cx="130" cy="75" r="32" fill="${headFill}" stroke="${strokeCol}" stroke-width="3.8"/>
          ${hatSvg}
          ${faceInner}
        </g>
        ${propHtml}
      </g>
      ${speechBubbleSvg}
    </svg>`;
}

function buildDeskVignetteSvg(opts) {
  const t = Number(opts.t || 0);
  const voice = _charClamp(Number(opts.voice || 0), 0, 1);
  const phase = String(opts.phase || 'struggle'); // 'struggle' | 'solve'
  const darkBg = Boolean(opts.darkBg);
  const ink = darkBg ? '#f8fafc' : '#191715';
  const accent = opts.accent || '#d96236';
  const deskWood = darkBg ? '#334155' : '#ead9bd';
  const cardBg = darkBg ? '#1e293b' : '#ffffff';

  if (phase === 'struggle') {
    const wob = Math.sin(t * 9.5) * 3.4;
    const dropY = (t * 28) % 14;
    const cards = [0, 1, 2, 3, 4].map(i => {
      const rot = wob * (0.4 + i * 0.28);
      const y = 134 - i * 24;
      const x = 44 + Math.sin(t * 7 + i) * 2.5;
      return `
        <g transform="translate(${x.toFixed(1)}, ${y}) rotate(${rot.toFixed(1)}, 42, 11)">
          <rect x="0" y="0" width="84" height="20" rx="4" fill="${cardBg}" stroke="${ink}" stroke-width="2.4"/>
          <rect x="6" y="4" width="16" height="12" rx="2" fill="#dc2626"/>
          <line x1="28" y1="7" x2="74" y2="7" stroke="${ink}" stroke-width="2" opacity="0.5"/>
          <line x1="28" y1="13" x2="62" y2="13" stroke="${ink}" stroke-width="2" opacity="0.35"/>
        </g>`;
    }).join('');
    return `
      <svg viewBox="0 0 260 190" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">
        <!-- Red Struggle Bench -->
        <rect x="30" y="154" width="112" height="10" rx="3" fill="#dc2626" stroke="${ink}" stroke-width="2.4"/>
        <line x1="42" y1="164" x2="42" y2="184" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>
        <line x1="128" y1="164" x2="128" y2="184" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>
        ${cards}
        <!-- Straining Stickman Character pushing stack -->
        <g transform="translate(0, ${(Math.sin(t * 8) * 1.6).toFixed(1)})">
          <path d="M 164 114 L 188 158 L 218 182" fill="none" stroke="${ink}" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M 164 114 L 154 156 L 146 182" fill="none" stroke="${ink}" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>
          <ellipse cx="144" cy="183" rx="8" ry="3.5" fill="${accent}" stroke="${ink}" stroke-width="1.8"/>
          <ellipse cx="220" cy="183" rx="8" ry="3.5" fill="${accent}" stroke="${ink}" stroke-width="1.8"/>
          <path d="M 164 116 Q 160 88 156 76" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>
          <path d="M 158 84 L 130 62" fill="none" stroke="${ink}" stroke-width="3.4" stroke-linecap="round"/>
          <path d="M 160 96 L 128 106" fill="none" stroke="${ink}" stroke-width="3.4" stroke-linecap="round"/>
          <circle cx="155" cy="54" r="20" fill="${cardBg}" stroke="${ink}" stroke-width="3.2"/>
          <!-- Straining squinted > < eyes + sweatdrop -->
          <path d="M 144 49 L 150 53 L 144 57 M 164 49 L 158 53 L 164 57" fill="none" stroke="${ink}" stroke-width="2.2" stroke-linecap="round"/>
          <path d="M 148 63 Q 154 59 160 63" fill="none" stroke="#dc2626" stroke-width="2.2" stroke-linecap="round"/>
          <path d="M 182 ${42 + dropY} Q 186 ${48 + dropY} 183 ${51 + dropY} Q 180 ${51 + dropY} 182 ${42 + dropY} Z" fill="#38bdf8" stroke="${ink}" stroke-width="1.3"/>
        </g>
      </svg>`;
  }

  // Phase: 'solve' — Happy Studio Creator at Desk with Glowing Monitor, Plant, Coffee Mug & Lightbulb!
  const bob = Math.sin(t * 4.2) * (1.8 + voice * 2.2);
  const pulseW = 18 + Math.sin(t * 7) * 10;
  return `
    <svg viewBox="0 0 260 190" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">
      <!-- Studio Desk -->
      <rect x="26" y="136" width="152" height="10" rx="3" fill="${deskWood}" stroke="${ink}" stroke-width="2.4"/>
      <line x1="36" y1="146" x2="36" y2="184" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>
      <line x1="164" y1="146" x2="164" y2="184" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>
      <!-- Plant & Mug -->
      <path d="M 38 136 L 42 118 L 54 118 L 58 136 Z" fill="#15803d" stroke="${ink}" stroke-width="1.8"/>
      <path d="M 48 118 Q 38 102 46 98 Q 52 106 48 118 Q 58 104 60 112 Q 52 118 48 118 Z" fill="#22c55e" stroke="${ink}" stroke-width="1.5"/>
      <rect x="132" y="120" width="14" height="16" rx="2" fill="#f59e0b" stroke="${ink}" stroke-width="1.8"/>
      <!-- Widescreen Monitor with animated progress bars -->
      <rect x="76" y="128" width="44" height="8" rx="2" fill="${ink}"/>
      <rect x="93" y="114" width="10" height="14" fill="${ink}"/>
      <rect x="58" y="54" width="80" height="62" rx="7" fill="${cardBg}" stroke="${ink}" stroke-width="2.8"/>
      <rect x="64" y="60" width="68" height="44" rx="4" fill="#16a34a" fill-opacity="0.12" stroke="#16a34a" stroke-width="1.5"/>
      <line x1="70" y1="72" x2="${70 + 36}" y2="72" stroke="${accent}" stroke-width="4" stroke-linecap="round"/>
      <line x1="70" y1="84" x2="${70 + 20 + pulseW}" y2="84" stroke="#16a34a" stroke-width="4" stroke-linecap="round"/>
      <circle cx="116" cy="96" r="5" fill="#16a34a"/>
      <!-- Rolling Chair & Happy Stickman pointing up with idea -->
      <path d="M 192 126 Q 214 126 212 102" fill="none" stroke="${ink}" stroke-width="3.2" stroke-linecap="round"/>
      <line x1="202" y1="126" x2="202" y2="178" stroke="${ink}" stroke-width="2.8"/>
      <line x1="186" y1="180" x2="218" y2="180" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>
      <g transform="translate(0, ${bob.toFixed(1)})">
        <path d="M 186 124 L 160 156 L 160 182" fill="none" stroke="${ink}" stroke-width="3.5" stroke-linecap="round"/>
        <path d="M 194 124 L 190 92" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>
        <path d="M 190 98 L 154 128" fill="none" stroke="${ink}" stroke-width="3.4" stroke-linecap="round"/>
        <path d="M 192 96 L 222 66" fill="none" stroke="${ink}" stroke-width="3.4" stroke-linecap="round"/>
        <circle cx="192" cy="68" r="20" fill="${cardBg}" stroke="${ink}" stroke-width="3.2"/>
        <path d="M 182 65 Q 186 62 189 65 M 196 65 Q 200 62 203 65" fill="none" stroke="${ink}" stroke-width="2.4" stroke-linecap="round"/>
        <path d="M 184 74 Q 192 ${(78 + voice * 7).toFixed(1)} 200 74" fill="${voice > 0.25 ? '#ef4444' : 'none'}" stroke="${ink}" stroke-width="2.4" stroke-linecap="round"/>
        <!-- Lightbulb Idea Overhead -->
        <circle cx="226" cy="36" r="10" fill="#fef08a" stroke="${ink}" stroke-width="2"/>
        <line x1="226" y1="18" x2="226" y2="23" stroke="${accent}" stroke-width="2.4" stroke-linecap="round"/>
        <line x1="212" y1="24" x2="216" y2="28" stroke="${accent}" stroke-width="2.4" stroke-linecap="round"/>
        <line x1="240" y1="24" x2="236" y2="28" stroke="${accent}" stroke-width="2.4" stroke-linecap="round"/>
      </g>
    </svg>`;
}
"""
