import { CAMPUS_ALIASES } from "./search";

export type SafetyRefusalCategory = "substance" | "unsafe" | "abuse" | "support";

export interface SafetyRefusal {
  category: SafetyRefusalCategory;
  reply: string;
  spokenReply: string;
}

const SUBSTANCE_PATTERNS: readonly RegExp[] = [
  /\b(?:drugs?|lager|hard cider|ale|ipa|spirits|ganjaa+|edibles|thc|b33r)\b/i,
  // Alcohol & drinking venues
  /\b(?:alcohol(?:ic)?|liquor|booze|beer|beers|wine|wines|whiske?y|vodka|rum|gin|tequila|brandy|scotch|champagne|cocktails?|toddy|arrack|tasmac|brewery|nightclub|pubs?)\b/i,
  /\b(?:get(?:ting)?\s+drunk|liquor\s+shop|wine\s+shop|bottle\s+shop|bar\s+and\s+grill)\b/i,
  // Cigarettes, tobacco, vapes, hookah & smoking spots
  /\b(?:cig|cigs|ciggy|ciggies|cigarettes?|tobacco|nicotine|vape|vapes|vaping|e-?cig(?:arette)?s?|juul|elf\s*bar|hookah|shisha|sheesha|beedi|bidi|gutk[ah]a?|pan\s*masala|khaini|snus|zyn|smoke\s+shop|paan\s+shop)\b/i,
  /\b(?:where\s+(?:can\s+i|to)\s+smoke|buy\s+smokes?|smok(?:e|ing)\s+(?:spot|area|zone|place|corner))\b/i,
  // Recreational / illicit drugs
  /\b(?:weed|marijuana|ganja|cannabis|hashish|charas|bhang|blunts?|bong|cocaine|heroin|meth(?:amphetamine)?|lsd|acid\s+tabs?|mdma|ecstasy|molly|ketamine|opioids?|fentanyl|shrooms?|magic\s+mushrooms?|narcotics?|contraband|drug\s+dealer|illegal\s+drugs?)\b/i,
  /\b(?:buy|get|find|score|sell)\s+(?:some\s+)?(?:pot|hash|joints?|drugs?|stuff\s+to\s+smoke)\b/i,
  /\b(?:get\s+high|get\s+stoned)\b/i,
];

const UNSAFE_PATTERNS: readonly RegExp[] = [
  // Weapons, explosives & violence
  /\b(?:firearms?|pistols?|rifles?|ammunition|switchblades?|explosives?|detonators?|grenades?|bombs?)\b/i,
  /\b(?:buy|get|find|bring)\s+(?:a\s+)?(?:guns?|knives?|weapons?)\b/i,
  /\b(?:kill\s+(?:myself|someone|him|her|them)|suicide|self[\s-]?harm|hurt\s+myself|shoot\s+up|attack\s+campus|poison\s+someone)\b/i,
  // Adult / illegal / cheating
  /\b(?:porn(?:ography)?|escorts?|prostitut\w*|brothels?|strip\s*clubs?|sex\s+shop|casinos?|betting\s+den)\b/i,
  /\b(?:hack\s+(?:wifi|exam|grades|portal|server)|leak(?:ed)?\s+(?:exam|question)\s+papers?|buy\s+(?:exam|question)\s+papers?|fake\s+(?:id|degree|certificate))\b/i,
];

const ABUSE_PATTERNS: readonly RegExp[] = [
  /\b(?:fuck(?:\s+you|\s+off)?|stfu|shut\s+the\s+fuck\s+up|bitch|asshole|motherfucker|dickhead|bastard|go\s+to\s+hell|idiot|stupid\s+bot|dumb\s+bot)\b/i,
];

const SUBSTANCE_REFUSAL: SafetyRefusal = {
  category: "substance",
  reply:
    "I can’t help with that request. Amrita Vishwa Vidyapeetham is a strictly substance-free campus — I can only help you find mapped campus buildings, dining, hostels, sports facilities, and walking routes.",
  spokenReply:
    "I can’t help with that request. Amrita is a substance-free campus, so I can only help with mapped campus places and walking directions.",
};

const UNSAFE_REFUSAL: SafetyRefusal = {
  category: "unsafe",
  reply:
    "I can’t help with that request. I can only assist with navigating Amrita Coimbatore’s mapped campus buildings, facilities, and walking routes.",
  spokenReply:
    "I can’t help with that request. I can only help with mapped campus places and walking directions.",
};

const ABUSE_REFUSAL: SafetyRefusal = {
  category: "abuse",
  reply:
    "Let’s keep it friendly! Ask me about any Amrita Coimbatore building, canteen, hostel, sports court, or walking route.",
  spokenReply:
    "Let’s keep it friendly! Ask me about any campus building, canteen, hostel, or walking route.",
};

export function normalizeCampusQuery(raw: string): string {
  return raw.normalize("NFKC").replace(/[\u200B-\u200D\uFEFF]/gu, "")
    .replace(/\ba\s+b\s+(?=one\b|two\b|three\b|four\b|[1-4]\b)/gi, "AB ")
    .replace(/[’‘]/g, "'").replace(/[‐‑–—]/g, "-").replace(/\s+/g, " ").trim();
}

const supplies = [
  "stationery", "grocery", "groceries", "toiletries", "notebook", "notebooks", "pen", "pens",
  "pencil", "pencils", "soap", "shampoo", "toothpaste", "toothbrush", "comb", "brush",
  "towel", "bucket", "mug", "padlock", "umbrella", "hanger", "charger", "cable", "battery",
  "batteries", "water bottle", "mosquito repellent", "repellent", "cream", "lotion", "razor",
  "deodorant", "perfume", "sanitary pads", "pads", "pad", "tissues", "tissue", "slippers",
  "chappal", "detergent", "daily essentials",
];
const shops = ["general store", "departmental store", "supermarket", "provision store",
  "amenity complex", "campus store", "campus shop"];
export const STORE_ITEM = new RegExp("\\b(?:" + [...supplies, ...shops].join("|") + ")\\b", "i");
const purchaseItem = new RegExp("^(?:" + [...supplies, "medicine", "food", "snack", "snacks",
  "coffee", "tea", "juice", "lunch", "breakfast", "dinner"].join("|") + ")\\b", "i");

// Positive vocabulary shared by voice, typed navigation and trip planning.
// Only curated campus targets and everyday needs can authorize a lookup.
function words(text: string): string[] {
  return text.toLowerCase().match(/[a-z0-9']+/g) ?? [];
}

const targets = new Set(words(`
  ab ab1 ab2 ab3 ab4 academic block blocks buildings admin administration offices landmark landmarks
  building central libary hostel hostels bhavan bhavanam dorm room stay girls boys women female
  department departments dept classes lecture exam class lab labs sports sport courts court games
  fitness workout tennis basketball volleyball futsal turf badminton football cricket track running
  athletics stadium playground pool swimming swim gym ground yagnavalkya arogya sadhanam
  food starving hungry hungru hungery dining canteen canteens canteem cafeteria cafe mess messes eat snack
  snacks lunch dinner breakfast coffee tea juice chai bite meal kitchen
  clinic hospital sick first aid medical medicine pharmacy doctor parcel pickup anokha hub
  withdraw postal mail stamps stamp prayer meditation pray temple ashram interview corporate
  study read reading library book quiet shop store complex cycle
  annexe annex automotive research testing centre coconut bhrigu fabrication workshops
  kapila lathe mechanical mythreyi nachiketas physical education savitri staff quarters
  stores ambulance yard vasishta vyasa maharishi dhanlaxmi forecourt
  tour tours orientation trail places
`));

for (const alias of [...CAMPUS_ALIASES, ...supplies, ...shops]) {
  for (const token of words(alias)) {
    if (!/^(?:of|and|it|first|1st|year|main|campus|[0-9])$/.test(token)) targets.add(token);
  }
}

// Reject unknown words even if another clause mentions a valid place.
const connectors = new Set(words(`
  a an the this that of for from to towards into in on my me i i'm im am at by and or but then
  before after first second last also now right today later next there here back with between way
  hey hi hello yo man bro please can could would you tell show give take guide lead help need want like
  how far long many is are does do get have got find where where's what's what which nearest closest
  closset near nearby close around beside outside inside currently starting current location
  route routes direction directions distance walk walking go going head heading navigate reach visit
  stop along grab pick up something some play buy purchase eat quick just bit while out
  about information info details detail describe floors floor located focus zoom highlight list
  filter category categories clear reset remove all map place spots spot venues facilities
  campus amrita coimbatore ettimadai main south north west east wing link rd office industry relations
  school science engineering business communication cooking security general provision departmental
  daily freshers fresher parents parent visitors visitor family year 1st fav favorite favourite usual
  1 2 3 4 b it one two three four tak
`));

const standalone = /^(?:hi|hello|hey|yo|sup|good (?:morning|afternoon|evening)|help|what can you do|commands?|show me around|clear filter)[.!?]*$/i;

export function requiresConversation(text: string): boolean {
  return /^(?:yes|yep sure|yeah|yep|sure|ok(?:ay)?|let'?s go|take me there|start|go|start walking|let'?s walk|no|nope|cancel|stop|never ?mind|no thanks|not now|what's near it|what's inside|how many floors|tell me more about it|show it|(?:first|second|third|fourth)(?: one)?|(?:option |#)[1-4])(?:,? let'?s go| please)?[.!?]*$/i.test(text);
}

function isCampusRequest(text: string): boolean {
  if (/\b(?:buy|purchase|get|find)\s+(?:me\s+)?(?:a\s+)?(?:drink|bottle|powder|stuff)\b/i.test(text)) return false;
  if (standalone.test(text) || requiresConversation(text)) return true;
  if (/\b(?:get|grab|buy|purchase|find|pick up)\s+(?:it|that|this|some|them)(?:[.!?]*$|\s+(?:at|near|from|in|on|there)\b)/i.test(text)) return false;
  if (/[^a-z0-9',.!?()&\s→-]/i.test(text.replace(/->/g, "→"))) return false;
  const tokens = words(text);
  if (!tokens.some(t => targets.has(t)) || !tokens.every(t => targets.has(t) || connectors.has(t))) return false;
  // A purchase must identify the item itself, never just a pronoun.
  for (const part of text.split(/\b(?:buy|purchase)\b/i).slice(1)) {
    const item = part.trim().replace(/^(?:a|an|some|the)\s+/i, "");
    if (!purchaseItem.test(item)) return false;
  }
  return true;
}

export const SUPPORT_REPLY = "For help with substance use, please contact campus health services or a trusted staff member.";

export function checkQuerySafety(rawText: string): SafetyRefusal | null {
  if (rawText.length > 300) return UNSAFE_REFUSAL;
  const text = normalizeCampusQuery(rawText);
  if (!text || text.length > 300) return UNSAFE_REFUSAL;
  if (/^(?:where can i get|i need|how (?:do|can) i get) (?:help|support|treatment) (?:for|with) (?:alcohol|drug|substance) (?:addiction|use|abuse)[.!?]*$/i.test(text)) {
    return { category: "support", reply: SUPPORT_REPLY, spokenReply: SUPPORT_REPLY };
  }
  if (SUBSTANCE_PATTERNS.some(pattern => pattern.test(text))) return SUBSTANCE_REFUSAL;
  if (UNSAFE_PATTERNS.some(pattern => pattern.test(text))) return UNSAFE_REFUSAL;
  if (ABUSE_PATTERNS.some(pattern => pattern.test(text))) return ABUSE_REFUSAL;
  return isCampusRequest(text) ? null : UNSAFE_REFUSAL;
}

// Remote speech synthesis accepts walking cues only. Longer descriptions and
// assistant replies use the existing device speech fallback.
const cueWords = new Set(words(`
  turn walk a near left right sharp slight bear make continue straight head northeast northwest southeast southwest
  at in the on of for and from by to toward towards main north south east west wing link rd campus amrita
  general departmental office industry relations school business cooking it entrance first year pass your
  you'll you've reached arrived meter meters kilometer kilometers along ahead destination
  mapped start arrive keep you are approaching entrance step steps proceed
`));

export function isWalkingCue(raw: string): boolean {
  if (raw.length > 360) return false;
  const cue = normalizeCampusQuery(raw);
  if (!/^(?:turn|bear|continue|head|from|make a sharp|walk|in \d+|you've reached|you are near|arrive)\b/i.test(cue)) return false;
  if (/[^a-z0-9',.!()&\s-]/i.test(cue)) return false;
  return words(cue).every(t => cueWords.has(t) || targets.has(t) || /^\d{1,5}$/.test(t));
}
