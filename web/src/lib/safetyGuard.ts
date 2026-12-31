export type SafetyRefusalCategory = "substance" | "unsafe" | "abuse";

export interface SafetyRefusal {
  category: SafetyRefusalCategory;
  reply: string;
  spokenReply: string;
}

const SUBSTANCE_PATTERNS: readonly RegExp[] = [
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

/**
 * Deterministic safety & campus-policy guardrail run before local parsing, routing, or LLM calls.
 * Returns a polite refusal object when the request asks for prohibited substances or unsafe content.
 */
export function checkQuerySafety(rawText: string): SafetyRefusal | null {
  const text = rawText.trim().replace(/[’‘]/g, "'");
  if (!text) return null;

  for (const pattern of SUBSTANCE_PATTERNS) {
    if (pattern.test(text)) {
      return SUBSTANCE_REFUSAL;
    }
  }
  for (const pattern of UNSAFE_PATTERNS) {
    if (pattern.test(text)) {
      return UNSAFE_REFUSAL;
    }
  }
  for (const pattern of ABUSE_PATTERNS) {
    if (pattern.test(text)) {
      return ABUSE_REFUSAL;
    }
  }
  return null;
}
