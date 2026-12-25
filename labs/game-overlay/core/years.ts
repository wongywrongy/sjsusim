/**
 * When buildings came, by manifest ID. Only years from pages that were read (NOTES.md has them). In the opened past
 * a building that was not there yet sinks into the ground. One without a year here stays, drawn faintly.
 */
export const BUILT: Record<string, number> = {
  w25774628: 1910, // Tower Hall
  w649334874: 1932, // Uchida Hall, the men's gymnasium
  w25780815: 1952, // Spartan Memorial
  r22601: 1954, // Engineering
  w25774831: 1969, // Student Union
  w411542659: 1981, // Clark Hall, built as the Clark Library
  w25774723: 1989, // Event Center
  w25774796: 2003, // King Library
  w25774741: 2005, // Campus Village A
  w25774742: 2005, // Campus Village B
  w25774740: 2005, // Campus Village C
  w411545037: 2015, // Student Wellness Center
  w594034896: 2016, // Campus Village 2
  w1078136775: 2019, // Spartan Recreation and Aquatic Center
  w1078071070: 2023, // Interdisciplinary Science Building
  // Downtown, tall enough to stand on the skyline.
  w356876850: 2005, // City Hall tower
  r5325236: 2005, // City Hall
  w44317053: 2008, // The 88
  w496389304: 2020, // The Grad
  w936575130: 2021, // Miro, east tower
};

export const notYet = (id: string, year: number): boolean => (BUILT[id] ?? 0) > year;
