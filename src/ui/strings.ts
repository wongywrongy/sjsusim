/**
 * Every word the menus show. To translate, call `setStrings({ ... }, 'es')` before the UI is made; anything left out
 * stays English. {braces} are filled in by `fill`. Building names come from the map data and are not translated.
 */
export const en = {
  title: 'SJSU Campus Walk',
  lead: 'San José State University, on foot.',
  note: 'Unofficial student project. Not affiliated with San José State University.',
  osm: '© {OpenStreetMap} contributors',

  // Opening screen
  loading: 'Loading',
  stageData: 'Loading the plan',
  stageBuild: 'Building the campus',
  stageGround: 'Laying the ground',
  stageBuildings: 'Raising the buildings',
  stageLight: 'Setting the light',
  stageTrees: 'Planting the trees',
  stageSound: 'Loading the sound',
  stageWaiting: 'Waiting for the network',
  armed: 'Starting when ready',
  start: 'Start walking',
  fatal: 'The campus could not start',
  reload: 'Reload the page',

  // Pause
  paused: 'Paused',
  facing: 'Facing {direction}, {time}',
  headings: 'north,north-east,east,south-east,south,south-west,west,north-west',
  near: 'Near {place}',
  onCampus: 'On campus',
  resume: 'Continue',
  map: 'Map',
  settings: 'Settings',
  credits: 'Credits',
  back: 'Back',
  menu: 'Menu',

  // Map
  mapHere: 'You are here',
  mapWhole: 'Whole campus',
  mapCanvas: 'Map of the campus. Arrow keys move it, plus and minus zoom.',
  mapLoading: 'Drawing the map',
  mapFailed: 'The map did not load. Check your connection.',
  mapAgain: 'Try again',
  mapMove: 'Move',
  mapZoom: 'Zoom',
  zoomIn: 'Zoom in',
  zoomOut: 'Zoom out',
  north: 'N',
  directions: 'ahead,ahead to the right,to the right,behind to the right,behind you,behind to the left,to the left,ahead to the left',
  feet: '{n} ft',
  miles: '{n} mi',
  meters: '{n} m',

  // Settings
  time: 'Time of day',
  timeLocked: 'The game is setting the time right now.',
  follow: 'Follow the clock in San José',
  followNow: 'It is {time} there now.',
  groupPicture: 'Picture',
  quality: 'Quality',
  low: 'Low',
  medium: 'Medium',
  high: 'High',
  max: 'Max',
  maxHint: 'Max is for strong laptops, such as a MacBook Pro with a Pro or Max chip. It needs 2 GB of graphics memory.',
  qualityLater: 'The picture has changed. Shadows, models and textures follow when the campus loads again.',
  qualityNow: 'Load again, right here',
  textures: 'Texture detail',
  auto: 'Automatic',
  standard: 'Standard',
  sharp: 'Sharp',
  autoHint: 'Close surfaces get sharper once the game runs smoothly.',
  standardHint: 'Uses the least memory.',
  sharpHint: 'Always the sharpest. Choose Standard if the game stutters.',
  fov: 'Field of view',
  thirdPerson: 'See yourself from behind',
  sway: 'Camera sway',
  swayHint: 'Turn this off if movement makes you queasy.',
  groupLook: 'Looking around',
  lookSpeed: 'Look speed',
  invertY: 'Invert up and down',
  groupSound: 'Sound',
  volume_master: 'All sound',
  volume_ambience: 'Birds, wind and traffic',
  volume_places: 'Fountains and machines',
  volume_steps: 'Footsteps',
  volume_ride: 'Bike',
  volume_ui: 'Menus and signals',
  on: 'On',
  off: 'Off',
  reset: 'Reset all settings',
  resetDone: 'All settings are back to normal',

  // Controls
  walk: 'Walk',
  look: 'Look',
  run: 'Run',
  jump: 'Jump',
  switchView: 'Change view',
  thumbWalk: 'Left thumb walks. Push far to run.',
  thumbLook: 'Right thumb looks around.',
  clickToLook: 'Click the view to look around',
  keySpace: 'Space',
  keyShift: 'Shift',
  keyEsc: 'Esc',
  sign_mouse: 'Mouse',
  sign_stick: 'Stick',
  sign_drag: 'Drag',
  sign_menu: 'Menu button',
  sign_view: 'View button',

  creditsLead: 'The people and projects whose open work this campus is made from.',
  creditsFailed: 'The credits did not load. Check your connection.',
};

export type Strings = typeof en;

/** The table in use. Read it when you draw, not at import time. */
export let S: Strings = en;

export function setStrings(table: Partial<Strings>, lang: string): void {
  S = { ...en, ...table };
  document.documentElement.lang = lang;
}

export const fill = (text: string, values: Record<string, string | number>): string => text.replace(/\{(\w+)\}/g, (all, key: string) => String(values[key] ?? all));
