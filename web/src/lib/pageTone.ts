/**
 * Phone browsers paint the strips around the page (behind the clock and the toolbar) with the page
 * background or the theme colour, not with the map. These tones let those strips blend into what is on screen.
 */
export const PAGE_TONE = {
  loading: "#22101a", // the dark maroon edge of the loading art
  day: "#2d4431", // dark hillside green matching the top edge of the day view
  night: "#0c1322",
} as const;
