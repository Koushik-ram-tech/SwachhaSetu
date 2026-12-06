/**
 * Openly licensed photographs from Wikimedia Commons, resized and converted to WebP.
 * Each one is credited where it appears and on the About page, as the licences require.
 * None of them shows SwachhaSetu in use; they illustrate the city and the work.
 */
export type SitePhoto = {
  src: string
  alt: string
  caption: string
  author: string
  license: string
  licenseUrl: string
  source: string
}

const CC_BY_SA_4 = "https://creativecommons.org/licenses/by-sa/4.0/"
const CC_BY_SA_3 = "https://creativecommons.org/licenses/by-sa/3.0/"
const CC_BY_4 = "https://creativecommons.org/licenses/by/4.0/"
const CC_BY_2 = "https://creativecommons.org/licenses/by/2.0/"
const COMMONS = "https://commons.wikimedia.org/wiki/File:"

export const PHOTOS = {
  city: {
    src: "/photos/city.webp",
    alt: "Bengaluru rooftops and trees seen from a tall building on MG Road",
    caption: "Bengaluru from MG Road",
    author: "Gpkp",
    license: "CC BY-SA 4.0",
    licenseUrl: CC_BY_SA_4,
    source: `${COMMONS}Aerial_view_from_Barton_Centre,_MG_Road,_Bangalore_(2024)_03.jpg`,
  },
  mixedWaste: {
    src: "/photos/mixed-waste.webp",
    alt: "A heap of mixed plastic packets, cardboard and food containers on the ground",
    caption: "Unsegregated waste on a Bengaluru street",
    author: "Shyamal",
    license: "CC BY-SA 3.0",
    licenseUrl: CC_BY_SA_3,
    source: `${COMMONS}Garbage_Bangalore.jpg`,
  },
  debris: {
    src: "/photos/debris.webp",
    alt: "Broken tiles and building rubble dumped beside a tree on a residential street",
    caption: "Construction debris dumped on a street in Bengaluru",
    author: "Mallikarjunasj",
    license: "CC BY-SA 3.0",
    licenseUrl: CC_BY_SA_3,
    source: `${COMMONS}Building_construction-demolition-repair_waste_being_dumped_in_streets_in_Bengaluru.jpg`,
  },
  sweeper: {
    src: "/photos/sweeper.webp",
    alt: "A man sweeping the road in front of a small shop early in the morning, a dog resting nearby",
    caption: "Early-morning sweeping in Karnataka",
    author: "John Hoey",
    license: "CC BY 2.0",
    licenseUrl: CC_BY_2,
    source: `${COMMONS}Early_Morning_Clean-Up_(15467567820).jpg`,
  },
  crewVehicle: {
    src: "/photos/crew-vehicle.webp",
    alt: "A sanitation worker in a protective suit beside a small waste collection vehicle",
    caption: "A collection crew with protective gear, Bengaluru",
    author: "Srikanth Ramakrishnan / BESTpedia",
    license: "CC BY-SA 4.0",
    licenseUrl: CC_BY_SA_4,
    source: `${COMMONS}BBMP-Staff-PPE-BESTpedia.jpg`,
  },
  wetWaste: {
    src: "/photos/wet-waste.webp",
    alt: "A worker in a high-visibility vest sorting vegetable waste for composting",
    caption: "Ward-level composting of wet waste, Devanahalli, Bengaluru",
    author: "CDD India",
    license: "CC BY-SA 4.0",
    licenseUrl: CC_BY_SA_4,
    source: `${COMMONS}Composting_at_ward_level,_Devanahalli,_Bengaluru,_India.jpg`,
  },
  bins: {
    src: "/photos/bins.webp",
    alt: "A blue and a green public waste bin standing side by side on a street corner",
    caption: "Separate bins for dry and wet waste",
    author: "MaplesyrupSushi",
    license: "CC BY-SA 4.0",
    licenseUrl: CC_BY_SA_4,
    source: `${COMMONS}Photograph_of_public-waste_segregation_bins,_Amritsar,_Punjab,_India,_8_April_2023.jpg`,
  },
  collectionVan: {
    src: "/photos/collection-van.webp",
    alt: "An electric three-wheeler carrying green and blue waste bins on a city street",
    caption: "A door-to-door collection vehicle with separate bins",
    author: "N. Vivekananthamoorthy",
    license: "CC BY 4.0",
    licenseUrl: CC_BY_4,
    source: `${COMMONS}Three-Wheeled-Garbage-Collecting-Van-Chennai-TamilNadu-India.jpg`,
  },
  lake: {
    src: "/photos/lake.webp",
    alt: "Aerial view of a green lake edged with trees and apartment blocks",
    caption: "Doddabommasandra Lake, Bengaluru",
    author: "Vraj Acharya, WELL Labs",
    license: "CC BY-SA 4.0",
    licenseUrl: CC_BY_SA_4,
    source: `${COMMONS}Doddabommasandra_Lake_urban_interface_Bengaluru_residential_area_aerial.jpg`,
  },
} satisfies Record<string, SitePhoto>

export type PhotoKey = keyof typeof PHOTOS
