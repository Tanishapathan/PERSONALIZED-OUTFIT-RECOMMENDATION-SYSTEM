/**
 * Custom SVG garment illustrations tinted to each item's real color_hex and pattern.
 * Renders uploaded photos when present, otherwise crisp editorial flat-lay vectors.
 */

function isLightHex(hex) {
  const clean = (hex || "#888888").replace("#", "");
  if (clean.length !== 6) return false;
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return (r * 299 + g * 587 + b * 114) / 1000 > 200;
}

function getStrokeColor(hex) {
  return isLightHex(hex) ? "rgba(24, 23, 21, 0.28)" : "rgba(24, 23, 21, 0.16)";
}

function buildPatternDef(id, pattern, baseHex, secondaryColor) {
  const sec = secondaryColor ? (secondaryColor === "navy" ? "#24344D" : "rgba(0,0,0,0.22)") : (isLightHex(baseHex) ? "rgba(30,36,48,0.22)" : "rgba(255,255,255,0.18)");
  if (pattern === "striped") {
    return `<pattern id="${id}" width="8" height="10" patternUnits="userSpaceOnUse">
      <rect width="8" height="10" fill="${baseHex}"/>
      <rect y="3" width="8" height="2.4" fill="${sec}"/>
    </pattern>`;
  }
  if (pattern === "plaid") {
    return `<pattern id="${id}" width="14" height="14" patternUnits="userSpaceOnUse">
      <rect width="14" height="14" fill="${baseHex}"/>
      <rect x="6" width="2" height="14" fill="${sec}"/>
      <rect y="6" width="14" height="2" fill="${sec}"/>
    </pattern>`;
  }
  if (pattern === "textured") {
    return `<pattern id="${id}" width="6" height="6" patternUnits="userSpaceOnUse">
      <rect width="6" height="6" fill="${baseHex}"/>
      <circle cx="2" cy="2" r="0.65" fill="${sec}"/>
      <circle cx="5" cy="5" r="0.55" fill="${sec}"/>
    </pattern>`;
  }
  return "";
}

function pickShape(item, fill, stroke) {
  const cat = (item.category || "top").toLowerCase();
  const sub = (item.subcategory || "").toLowerCase();
  const detail = isLightHex(item.color_hex) ? "rgba(24,23,21,0.25)" : "rgba(255,255,255,0.26)";

  // Outerwear
  if (cat === "outerwear") {
    if (sub === "coat" || sub === "trench") {
      return `
        <path d="M35 16 L47 12 L53 12 L65 16 L80 28 L76 62 L67 60 L66 36 L68 90 L32 90 L34 36 L33 60 L24 62 L20 28 Z"
              fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
        <path d="M44 13 L50 38 L56 13" fill="none" stroke="${detail}" stroke-width="1.3"/>
        <path d="M50 38 L50 90" stroke="${detail}" stroke-width="1.1"/>
        <line x1="33" y1="53" x2="67" y2="53" stroke="${detail}" stroke-width="1.2"/>
        <circle cx="46" cy="46" r="1.4" fill="${detail}"/>
        <circle cx="46" cy="60" r="1.4" fill="${detail}"/>
      `;
    }
    if (sub === "blazer") {
      return `
        <path d="M33 17 L44 13 L50 28 L56 13 L67 17 L82 29 L77 65 L68 63 L66 37 L67 82 L53 82 L50 56 L47 82 L33 82 L34 37 L32 63 L23 65 L18 29 Z"
              fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
        <path d="M42 15 L45 34 L50 40 L55 34 L58 15" fill="none" stroke="${detail}" stroke-width="1.3"/>
        <circle cx="50" cy="49" r="1.5" fill="${detail}"/>
        <line x1="38" y1="62" x2="46" y2="62" stroke="${detail}" stroke-width="1.2"/>
        <line x1="54" y1="62" x2="62" y2="62" stroke="${detail}" stroke-width="1.2"/>
      `;
    }
    return `
      <path d="M32 18 L43 14 L57 14 L68 18 L83 31 L77 65 L68 63 L66 38 L66 78 L34 78 L34 38 L32 63 L23 65 L17 31 Z"
            fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
      <line x1="50" y1="15" x2="50" y2="78" stroke="${detail}" stroke-width="1.2"/>
      <rect x="38" y="34" width="8" height="7" rx="1" fill="none" stroke="${detail}" stroke-width="1.1"/>
      <rect x="54" y="34" width="8" height="7" rx="1" fill="none" stroke="${detail}" stroke-width="1.1"/>
    `;
  }

  // Tops
  if (cat === "top") {
    if (sub === "t-shirt") {
      return `
        <path d="M35 18 Q50 26 65 18 L84 29 L77 45 L67 40 L67 80 L33 80 L33 40 L23 45 L16 29 Z"
              fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
        <path d="M38 19 Q50 29 62 19" fill="none" stroke="${detail}" stroke-width="1.3"/>
      `;
    }
    if (sub === "sweater") {
      return `
        <path d="M36 16 Q50 21 64 16 L80 28 L77 64 L68 62 L66 38 L66 79 L34 79 L34 38 L32 62 L23 64 L20 28 Z"
              fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
        <path d="M37 16 Q50 24 63 16" fill="none" stroke="${detail}" stroke-width="2"/>
        <line x1="34" y1="74" x2="66" y2="74" stroke="${detail}" stroke-width="2.2"/>
      `;
    }
    // Shirt / button-down
    return `
      <path d="M36 18 L43 13 L57 13 L64 18 L81 28 L77 62 L68 60 L66 36 L66 80 L34 80 L34 36 L32 60 L23 62 L19 28 Z"
            fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
      <path d="M43 13 L50 22 L57 13" fill="none" stroke="${detail}" stroke-width="1.3"/>
      <line x1="50" y1="22" x2="50" y2="80" stroke="${detail}" stroke-width="1.1"/>
      <circle cx="50" cy="31" r="1.2" fill="${detail}"/>
      <circle cx="50" cy="43" r="1.2" fill="${detail}"/>
      <circle cx="50" cy="55" r="1.2" fill="${detail}"/>
      <circle cx="50" cy="67" r="1.2" fill="${detail}"/>
    `;
  }

  // Bottoms
  if (cat === "bottom") {
    if (sub === "skirt") {
      return `
        <path d="M33 18 L67 18 L77 78 L23 78 Z" fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
        <line x1="33" y1="24" x2="67" y2="24" stroke="${detail}" stroke-width="1.3"/>
        <line x1="50" y1="24" x2="50" y2="78" stroke="${detail}" stroke-width="1"/>
      `;
    }
    if (sub === "joggers") {
      return `
        <path d="M32 16 L68 16 L71 84 L57 84 L50 42 L43 84 L29 84 Z"
              fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
        <line x1="32" y1="22" x2="68" y2="22" stroke="${detail}" stroke-width="1.4"/>
        <path d="M47 22 L46 31 M53 22 L54 31" stroke="${detail}" stroke-width="1.1"/>
        <line x1="29" y1="79" x2="43" y2="79" stroke="${detail}" stroke-width="2"/>
        <line x1="57" y1="79" x2="71" y2="79" stroke="${detail}" stroke-width="2"/>
      `;
    }
    return `
      <path d="M32 15 L68 15 L70 86 L55 86 L50 40 L45 86 L30 86 Z"
            fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
      <line x1="32" y1="22" x2="68" y2="22" stroke="${detail}" stroke-width="1.3"/>
      <line x1="50" y1="22" x2="50" y2="39" stroke="${detail}" stroke-width="1.1"/>
      <line x1="37" y1="22" x2="37" y2="85" stroke="${detail}" stroke-width="0.6" opacity="0.45"/>
      <line x1="63" y1="22" x2="63" y2="85" stroke="${detail}" stroke-width="0.6" opacity="0.45"/>
    `;
  }

  // Dress / one-piece
  if (cat === "dress" || cat === "one-piece") {
    return `
      <path d="M38 14 L43 14 L46 25 Q50 28 54 25 L57 14 L62 14 L66 30 L59 42 L76 88 L24 88 L41 42 L34 30 Z"
            fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
      <line x1="41" y1="42" x2="59" y2="42" stroke="${detail}" stroke-width="1.3"/>
    `;
  }

  // Footwear
  if (cat === "footwear") {
    if (sub === "boots") {
      return `
        <path d="M27 28 L52 28 L54 55 L75 63 Q81 66 80 73 L24 73 L24 66 Z"
              fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
        <path d="M23 73 L81 73 L81 79 L23 79 Z" fill="#2A2624"/>
        <rect x="35" y="34" width="9" height="17" rx="3" fill="${detail}" opacity="0.5"/>
      `;
    }
    if (sub === "loafers") {
      return `
        <path d="M18 55 Q24 44 38 48 L56 44 Q64 56 79 62 Q85 65 83 72 L18 72 Z"
              fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
        <path d="M17 72 L83 72 L83 77 L17 77 Z" fill="#282320"/>
        <line x1="43" y1="53" x2="60" y2="53" stroke="${detail}" stroke-width="2" stroke-linecap="round"/>
      `;
    }
    // Sneakers / athletic
    return `
      <path d="M18 48 L33 48 Q40 56 49 52 L60 55 Q72 60 82 65 Q85 67 84 73 L17 73 Z"
            fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
      <path d="M16 71 L84 71 L84 78 L16 78 Z" fill="#EFECE6" stroke="${stroke}" stroke-width="1.1"/>
      <line x1="49" y1="53" x2="55" y2="58" stroke="${detail}" stroke-width="1.3"/>
      <line x1="55" y1="55" x2="61" y2="60" stroke="${detail}" stroke-width="1.3"/>
    `;
  }

  // Accessories
  if (sub === "watch") {
    return `
      <rect x="43" y="14" width="14" height="22" rx="2" fill="${fill}" stroke="${stroke}" stroke-width="1.3"/>
      <rect x="43" y="64" width="14" height="22" rx="2" fill="${fill}" stroke="${stroke}" stroke-width="1.3"/>
      <circle cx="50" cy="50" r="17" fill="#F8F7F4" stroke="${stroke}" stroke-width="2.6"/>
      <line x1="50" y1="50" x2="50" y2="39" stroke="#222" stroke-width="1.8" stroke-linecap="round"/>
      <line x1="50" y1="50" x2="59" y2="53" stroke="#222" stroke-width="1.5" stroke-linecap="round"/>
      <circle cx="50" cy="50" r="1.8" fill="#9E5D3B"/>
    `;
  }
  if (sub === "belt") {
    return `
      <path d="M14 43 L76 43 L83 50 L76 57 L14 57 Z" fill="${fill}" stroke="${stroke}" stroke-width="1.4" stroke-linejoin="round"/>
      <rect x="14" y="40" width="16" height="20" rx="2.5" fill="none" stroke="#9EA3A8" stroke-width="3"/>
      <line x1="22" y1="44" x2="22" y2="56" stroke="#9EA3A8" stroke-width="1.8"/>
      <circle cx="62" cy="50" r="1.5" fill="${detail}"/>
      <circle cx="69" cy="50" r="1.5" fill="${detail}"/>
    `;
  }
  if (sub === "scarf") {
    return `
      <path d="M24 24 Q50 18 76 24 L74 41 Q50 35 26 41 Z" fill="${fill}" stroke="${stroke}" stroke-width="1.4"/>
      <path d="M35 39 L48 39 L45 84 L32 84 Z" fill="${fill}" stroke="${stroke}" stroke-width="1.4"/>
      <path d="M52 38 L66 39 L69 78 L56 78 Z" fill="${fill}" stroke="${stroke}" stroke-width="1.4"/>
      <line x1="34" y1="84" x2="34" y2="90" stroke="${fill}" stroke-width="2"/>
      <line x1="39" y1="84" x2="39" y2="90" stroke="${fill}" stroke-width="2"/>
      <line x1="44" y1="84" x2="44" y2="90" stroke="${fill}" stroke-width="2"/>
    `;
  }
  if (sub === "sunglasses") {
    return `
      <rect x="13" y="39" width="31" height="23" rx="9" fill="${fill}" stroke="${stroke}" stroke-width="1.8"/>
      <rect x="56" y="39" width="31" height="23" rx="9" fill="${fill}" stroke="${stroke}" stroke-width="1.8"/>
      <rect x="17" y="43" width="23" height="15" rx="6" fill="rgba(25,25,28,0.68)"/>
      <rect x="60" y="43" width="23" height="15" rx="6" fill="rgba(25,25,28,0.68)"/>
      <path d="M44 46 Q50 41 56 46" fill="none" stroke="${fill}" stroke-width="3.2"/>
    `;
  }
  // Generic accessory / bag
  return `
    <path d="M36 36 Q36 18 50 18 Q64 18 64 36" fill="none" stroke="${stroke}" stroke-width="2.5"/>
    <rect x="24" y="34" width="52" height="48" rx="6" fill="${fill}" stroke="${stroke}" stroke-width="1.4"/>
    <line x1="24" y1="49" x2="76" y2="49" stroke="${detail}" stroke-width="1.2"/>
  `;
}

export function renderGarmentVisual(item, sizeClass = "garment-svg") {
  if (item && item.image_data) {
    return `<img class="garment-photo" src="${item.image_data}" alt="${escapeAttr(item.name)}" />`;
  }
  const baseHex = (item && item.color_hex) || "#7A7D82";
  const pattern = (item && item.pattern) || "solid";
  const patId = `pat-${(item && item.id) || "x"}-${Math.random().toString(36).slice(2, 6)}`;
  const hasPattern = pattern === "striped" || pattern === "plaid" || pattern === "textured";
  const patternDef = hasPattern ? buildPatternDef(patId, pattern, baseHex, item.secondary_color) : "";
  const fill = hasPattern ? `url(#${patId})` : baseHex;
  const stroke = getStrokeColor(baseHex);
  const shape = pickShape(item || {}, fill, stroke);

  return `
    <svg class="${sizeClass}" viewBox="0 0 100 100" role="img" aria-label="${escapeAttr((item && item.name) || "garment")}">
      <defs>${patternDef}</defs>
      ${shape}
    </svg>
  `;
}

function escapeAttr(str) {
  return String(str || "").replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
}
