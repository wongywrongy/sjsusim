// Written by blender/cars/catalog.py from spec.py and designs.py. Don't edit.
/** The finished types. rims: their own wheel designs; kit: swappable parts the model has. Meters, mirrors not counted. */
export const TYPES = {
  compact_sedan: { file: 'sedan', name: 'Compact sedan', make: 'Toyoga', length: 4.56, width: 1.79, height: 1.44, rims: ['vane', 'fork'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
  compact_crossover: { file: 'crossover', name: 'Compact crossover', make: 'Toyoga', length: 4.62, width: 1.84, height: 1.66, rims: ['crest', 'paddle'], kit: [] },
  pickup: { file: 'pickup', name: 'Pickup', make: 'Fjord', length: 5.84, width: 2.02, height: 1.93, rims: ['anvil', 'steelie'], kit: [] },
  electric_sedan: { file: 'esedan', name: 'Electric sedan', make: 'Tezla', length: 4.79, width: 1.88, height: 1.465, rims: ['petal', 'sickle'], kit: [] },
  rear_drive_coupe: { file: 'coupe', name: 'Rear drive coupe', make: 'Hyunday', length: 4.31, width: 1.82, height: 1.31, rims: ['split', 'disc'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
} as const;
