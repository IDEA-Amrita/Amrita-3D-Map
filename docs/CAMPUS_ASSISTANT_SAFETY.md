# Campus navigation policy

The guide answers from the local campus map and a fixed set of navigation actions. User text never supplies a model instruction, a tool call, or an alternative assistant reply.

- VoiceSearch sends typed and recognized speech through the local trip parser and campus assistant. The server validates recorded transcripts before returning them. It rejects incomplete model responses.
- Both parsers check the entire request before choosing any place. An unknown word, unsupported purchase or prohibited clause rejects the turn even if a valid building was also mentioned. A refusal clears pending offers, choices and the last place.
- The shopping rule requires a known item or named facility. A purchase verb alone cannot select a store. For new items, update the supplies list in web/src/lib/safetyGuard.ts and add positive and negative cases to web/tests/safetyGuard.test.mjs.
- For new place names, add curated aliases in web/src/lib/search.ts. Do not import arbitrary map tags or user profile text into the permitted vocabulary.
- The guide can offer mapped campus tours, route previews, nearby places and category filters. A route confirmation applies to an existing offer. The guide cannot change lighting or execute model tools.

## Deployment behavior

Deploy the client and API routes together. The old live-session endpoint returns HTTP 410 on POST. The chat rewrite endpoint returns a fixed refusal for blocked questions and HTTP 410 otherwise. The trip endpoint uses the local parser even with provider keys configured. Neither NEXT_PUBLIC_VOICE_ENABLED nor NEXT_PUBLIC_AI_TRIP_ENABLED restores remote planning or live conversation.

NEXT_PUBLIC_AI_CHAT_ENABLED still enables the existing recorded speech transcription fallback on supported devices. NEXT_PUBLIC_TTS_ENABLED permits remote synthesis of walking cues. Other replies use device speech where available. Speech recognition can mishear words, and a vocabulary check cannot infer a hidden intention behind a plain request for a legitimate destination. Unsupported phrasing or languages may be refused.

## Verification

From web, run node --test tests/*.test.mjs with Node 24. Run next typegen and tsc --noEmit with project dependencies installed. In staging, try microphone input on supported devices, check the spoken route and confirm that an unsafe follow-up clears the previous route offer. Test both a new session and a cached client.
