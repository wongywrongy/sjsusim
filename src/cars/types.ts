// Written by blender/cars/catalog.py from spec.py and designs.py. Don't edit.
/** The finished types. rims: their own wheel designs; kit: swappable parts the model has. Meters, mirrors not counted. */
export const TYPES = {
  compact_crossover: { file: 'crossover', name: 'Compact crossover', make: 'Toyoga', length: 4.62, width: 1.84, height: 1.66, rims: ['crest', 'paddle'], kit: [] },
  rear_drive_coupe: { file: 'coupe', name: 'Rear drive coupe', make: 'Hyunday', length: 4.31, width: 1.82, height: 1.31, rims: ['split', 'disc'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
} as const;
