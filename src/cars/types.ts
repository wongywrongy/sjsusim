// Written by blender/cars/catalog.py from spec.py and designs.py. Don't edit.
/** The finished types. rims: their own wheel designs; kit: swappable parts the model has. Meters, mirrors not counted. */
export const TYPES = {
  compact_sedan: { file: 'sedan', name: 'Compact sedan', make: 'Toyoga', length: 4.56, width: 1.79, height: 1.44, rims: ['vane', 'fork'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
  midsize_sedan: { file: 'msedan', name: 'Midsize sedan', make: 'Hyunday', length: 4.88, width: 1.85, height: 1.46, rims: ['twin', 'blade'], kit: [] },
  hot_hatch: { file: 'hatch', name: 'Hot hatch', make: 'Merced-Benz', length: 4.33, width: 1.855, height: 1.45, rims: ['claw', 'dozen'], kit: ['lip_blade', 'exhaust_quad', 'tape', 'stickers'] },
  compact_crossover: { file: 'crossover', name: 'Compact crossover', make: 'Toyoga', length: 4.62, width: 1.84, height: 1.66, rims: ['crest', 'paddle'], kit: [] },
  boxy_suv: { file: 'bsuv', name: 'Boxy SUV', make: 'Fjord', length: 4.78, width: 1.985, height: 1.87, rims: ['brick', 'round8'], kit: [] },
  pickup: { file: 'pickup', name: 'Pickup', make: 'Fjord', length: 5.84, width: 2.02, height: 1.93, rims: ['anvil', 'steelie'], kit: [] },
  minivan: { file: 'van', name: 'Minivan', make: 'Toyoga', length: 5.16, width: 2.0, height: 1.77, rims: ['swirl', 'seven'], kit: [] },
  electric_sedan: { file: 'esedan', name: 'Electric sedan', make: 'Tezla', length: 4.79, width: 1.88, height: 1.465, rims: ['petal', 'sickle'], kit: [] },
  electric_crossover: { file: 'ecross', name: 'Electric crossover', make: 'Tezla', length: 4.67, width: 1.9, height: 1.625, rims: ['window', 'dash'], kit: [] },
  sport_sedan: { file: 'ssedan', name: 'Sport sedan', make: 'Merced-Benz', length: 4.74, width: 1.88, height: 1.43, rims: ['lattice', 'talon'], kit: ['lip_blade', 'spoiler_wing', 'tape', 'stickers'] },
  rear_drive_coupe: { file: 'coupe', name: 'Rear drive coupe', make: 'Hyunday', length: 4.31, width: 1.82, height: 1.31, rims: ['split', 'disc'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
  muscle_coupe: { file: 'muscle', name: 'Muscle coupe', make: 'Fjord', length: 4.9, width: 1.92, height: 1.4, rims: ['fist', 'tenfold'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
  mid_engine: { file: 'mid', name: 'Mid engine sports car', make: 'Merced-Benz', length: 4.43, width: 1.9, height: 1.235, rims: ['star', 'sickle'], kit: [] },
  tuner_coupe: { file: 'tuner', name: '90s tuner coupe', make: 'Toyoga', length: 4.44, width: 1.7, height: 1.315, rims: ['dial', 'fork'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
  first_car: { file: 'first', name: 'Beat-up first car', make: 'Toyoga', length: 4.4, width: 1.69, height: 1.46, rims: ['cover', 'steel'], kit: ['tape', 'stickers'] },
} as const;
export type CarType = keyof typeof TYPES;
