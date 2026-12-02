export interface TourStop {
  id: string;
  /** Building to highlight; optional for outdoor stops that only have a camera target. */
  buildingId?: string;
  title: string;
  subtitle: string;
  narration: string;
  targetOverride?: [number, number, number];
  cameraOffset?: [number, number, number];
}

export type TourIcon = "compass" | "users" | "trophy" | "utensils";

export interface Tour {
  id: string;
  title: string;
  description: string;
  icon: TourIcon;
  stops: TourStop[];
}

const MAIN_GATE: TourStop = {
  id: "main-gate",
  buildingId: "hero/main-gate",
  title: "Main Gate & Campus Entrance",
  subtitle: "Ettimadai Railway Crossing & Security Checkpoint",
  narration:
    "Welcome to Amrita Vishwa Vidyapeetham, Ettimadai. Crossing north over the broad-gauge railway tracks brings you through the Main Gate checkpoint and compound wall, past the 2-story Security Office gatehouse alongside Student's Parking and Visitor Car Parking.",
  targetOverride: [-36, 2, 378],
  cameraOffset: [95, 78, 110],
};

const AB1: TourStop = {
  id: "ab1",
  buildingId: "way/380925364",
  title: "Academic Block 1 (AB-1)",
  subtitle: "School of Engineering",
  narration:
    "The flagship engineering quadrangle on the eastern side of campus, housing core labs, lecture halls, and Amriteshwari Hall right beside its courtyard.",
  cameraOffset: [120, 108, 128],
};

const AB2: TourStop = {
  id: "ab2",
  buildingId: "way/380702789",
  title: "Academic Block 2 (AB-2)",
  subtitle: "Computing, Sciences & Central Library",
  narration:
    "Rising into the central terrace, AB-2 wraps around landscaped inner courts with the Central Library and IT Canteen steps away to the east and west.",
  cameraOffset: [155, 138, 165],
};

const AB3: TourStop = {
  id: "ab3",
  buildingId: "way/380829415",
  title: "Academic Block 3 (AB-3)",
  subtitle: "School of Computing & International School of Law",
  narration:
    "Perched higher along the foothills at the north-west end of campus, AB-3 overlooks the valley and connects back to AB-2 via the tree-lined ridge road.",
  cameraOffset: [115, 102, 125],
};

const MAIN_CANTEEN: TourStop = {
  id: "main-canteen",
  buildingId: "way/546394562",
  title: "Main Canteen",
  subtitle: "Primary student dining hub",
  narration:
    "Tucked just south of AB-1 and Amriteshwari Hall, Main Canteen is the busiest mid-day stop for meals, snacks, and coffee between lectures.",
  cameraOffset: [78, 72, 86],
};

const MAIN_GROUND: TourStop = {
  id: "main-ground",
  title: "Main Sports Ground",
  subtitle: "400 m track, football and cricket",
  narration:
    "The Main Playground has a 400 m athletics track around a natural-grass football field, with the cricket field on its west side. Annual sports meets and athletics events are held here.",
  targetOverride: [310.6, -2.6, -10.7],
  cameraOffset: [150, 135, 175],
};

export const FRESHERS_TOUR: Tour = {
  id: "freshers",
  title: "Freshers' orientation",
  description: "The essentials for your first week: gate, academic blocks, food and hostels.",
  icon: "compass",
  stops: [
    MAIN_GATE,
    AB1,
    AB2,
    AB3,
    MAIN_CANTEEN,
    {
      id: "hostels-sports",
      buildingId: "way/380925366",
      title: "Hostels & Sports Ground",
      subtitle: "Bhavanams & Amrita Playground",
      narration:
        "On the eastern slope sit Yagnavalkya, Nachiketas, and Vyasa Maharishi Bhavanams, overlooking the Main Sports Ground, the roadside basketball and futsal courts, and the aerospace labs.",
      targetOverride: [340, 0, 90],
      cameraOffset: [175, 165, 225],
    },
  ],
};

export const TOURS: Tour[] = [
  FRESHERS_TOUR,
  {
    id: "parents",
    title: "Parents' visit",
    description: "Arrival, parking, academics, library, food and where students stay.",
    icon: "users",
    stops: [
      MAIN_GATE,
      {
        id: "visitor-parking",
        buildingId: "way/531088187",
        title: "Campus Office, Bank & Post Office",
        subtitle: "Amrita Nagar Post Office & Dhanlaxmi Bank inside Main Gate",
        narration: "Just past the Security Office sit the 2-storey Campus Office, Dhanlaxmi Bank, and Amrita Nagar Post Office opening onto the shaded forecourt.",
        cameraOffset: [65, 55, 72],
      },
      AB1,
      {
        id: "library",
        buildingId: "way/380702790",
        title: "Central Library",
        subtitle: "Beside Academic Block 2",
        narration: "The Central Library sits on the central terrace next to AB-2, a short walk from the IT Canteen.",
        cameraOffset: [85, 78, 95],
      },
      {
        id: "amriteshwari",
        buildingId: "way/380925370",
        title: "Amriteshwari Hall",
        subtitle: "Auditorium beside AB-1",
        narration: "Amriteshwari Hall hosts seminars and events, right next to the AB-1 courtyard and the Main Canteen.",
        cameraOffset: [80, 72, 92],
      },
      MAIN_CANTEEN,
      {
        id: "kashyapa",
        buildingId: "custom/kashyapa-bhavanam-north-wing-1",
        title: "Kashyapa Bhavan",
        subtitle: "First-year UG boys' hostel",
        narration: "Kashyapa Bhavan and its annexe blocks house first-year undergraduate boys.",
        cameraOffset: [120, 110, 135],
      },
      {
        id: "guest-house",
        buildingId: "way/380829427",
        title: "Amrita Guest House",
        subtitle: "Accommodation for visitors",
        narration: "The campus guest house hosts visiting guests.",
        cameraOffset: [75, 68, 85],
      },
    ],
  },
  {
    id: "sports",
    title: "Sports & fitness",
    description: "Ground, courts, pool and gyms around campus.",
    icon: "trophy",
    stops: [
      MAIN_GROUND,
      {
        id: "yagnavalkya-courts",
        title: "Yagnavalkya Courts",
        subtitle: "Basketball, volleyball & futsal",
        narration:
          "Along Yagnavalkiya Bhavanam Road: an acrylic basketball court, a dirt court and a futsal turf to the south, and a renovated volleyball court with an earth basketball court to the north.",
        targetOverride: [393.5, 0.1, 191.5],
        cameraOffset: [75, 70, 90],
      },
      {
        id: "boys-gym",
        buildingId: "way/531088134",
        title: "Amrita Boys Gym",
        subtitle: "Fitness centre",
        narration: "A campus gym for strength and fitness training.",
        cameraOffset: [65, 60, 75],
      },
      {
        id: "tennis",
        title: "Tennis Courts",
        subtitle: "Twin floodlit hard courts",
        narration: "Two hard courts side by side west of AB-1, resurfaced with a synthetic finish and floodlit for evening play.",
        targetOverride: [124.4, -4.5, 349.3],
        cameraOffset: [60, 55, 70],
      },
      {
        id: "pool",
        title: "Swimming Pool",
        subtitle: "Olympic-standard pool",
        narration: "The campus swimming pool sits on the north-west side, near AB-3.",
        targetOverride: [-215.0, 13.6, -365.0],
        cameraOffset: [70, 62, 80],
      },
      {
        id: "arogya",
        buildingId: "way/380829426",
        title: "Aroyga Sadhanam",
        subtitle: "Boys' gym & indoor badminton",
        narration: "Aroyga Sadhanam houses a boys' gym and the campus indoor badminton complex.",
        cameraOffset: [70, 64, 82],
      },
    ],
  },
  {
    id: "food",
    title: "Food trail",
    description: "Where to eat between classes.",
    icon: "utensils",
    stops: [
      MAIN_CANTEEN,
      {
        id: "it-canteen",
        buildingId: "way/1080744354",
        title: "IT Canteen",
        subtitle: "Single-storey dining hall by AB-2",
        narration: "The IT Canteen is the go-to stop for students in AB-2 and the Central Library.",
        cameraOffset: [60, 56, 70],
      },
      {
        id: "mba-canteen",
        buildingId: "way/380829760",
        title: "MBA Canteen",
        subtitle: "ASB canteen",
        narration: "The MBA (ASB) canteen sits by the Amrita School of Business.",
        cameraOffset: [60, 56, 70],
      },
      {
        id: "mess",
        buildingId: "way/380829422",
        title: "Agastya / Gautama Bhavanam Mess",
        subtitle: "Hostel dining",
        narration: "The hostel mess serves residents of Agasthya and Gauthama Bhavanams.",
        cameraOffset: [70, 64, 82],
      },
      {
        id: "central-kitchen",
        buildingId: "way/380702809",
        title: "Central Kitchen",
        subtitle: "Campus kitchen",
        narration: "The Central Kitchen is the campus's main kitchen block.",
        cameraOffset: [65, 60, 75],
      },
    ],
  },
];

/** Backwards-compatible export (original single tour). */
export const TOUR_STOPS: TourStop[] = FRESHERS_TOUR.stops;

export function getTour(id: string | null | undefined): Tour | null {
  return TOURS.find((t) => t.id === id) ?? null;
}
