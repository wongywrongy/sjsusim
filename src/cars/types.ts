// Written by blender/cars/catalog.py from spec.py and designs.py. Don't edit.
/** The finished types. rims: their own wheel designs; kit: swappable parts the model has. seat: the driver's hip point, steering: the middle of the wheel,
 * both x left, y up from the ground, z ahead of the middle. Meters, mirrors not counted. */
export const TYPES = {
  compact_sedan: { file: 'sedan', name: 'Compact sedan', make: 'Toyoga', length: 4.56, width: 1.79, height: 1.44, seat: [0.349, 0.465, 0.01], steering: [0.349, 0.835, 0.39], rims: ['vane', 'fork'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
  midsize_sedan: { file: 'msedan', name: 'Midsize sedan', make: 'Hyunday', length: 4.88, width: 1.85, height: 1.46, seat: [0.361, 0.475, 0.2], steering: [0.361, 0.845, 0.58], rims: ['twin', 'blade'], kit: [] },
  hot_hatch: { file: 'hatch', name: 'Hot hatch', make: 'Merced-Benz', length: 4.33, width: 1.855, height: 1.45, seat: [0.362, 0.48, -0.035], steering: [0.362, 0.85, 0.345], rims: ['claw', 'dozen'], kit: ['lip_blade', 'exhaust_quad', 'tape', 'stickers'] },
  compact_crossover: { file: 'crossover', name: 'Compact crossover', make: 'Toyoga', length: 4.62, width: 1.84, height: 1.66, seat: [0.359, 0.6, -0.01], steering: [0.359, 0.97, 0.37], rims: ['crest', 'paddle'], kit: [] },
  boxy_suv: { file: 'bsuv', name: 'Boxy SUV', make: 'Fjord', length: 4.78, width: 1.985, height: 1.87, seat: [0.387, 0.8, 0.17], steering: [0.387, 1.17, 0.55], rims: ['brick', 'round8'], kit: [] },
  pickup: { file: 'pickup', name: 'Pickup', make: 'Fjord', length: 5.84, width: 2.02, height: 1.93, seat: [0.4, 0.87, 0.58], steering: [0.4, 1.24, 0.96], rims: ['anvil', 'steelie'], kit: [] },
  minivan: { file: 'van', name: 'Minivan', make: 'Toyoga', length: 5.16, width: 2.0, height: 1.77, seat: [0.39, 0.58, 0.32], steering: [0.39, 0.95, 0.7], rims: ['swirl', 'seven'], kit: [] },
  electric_sedan: { file: 'esedan', name: 'Electric sedan', make: 'Tezla', length: 4.79, width: 1.88, height: 1.465, seat: [0.367, 0.47, 0.235], steering: [0.367, 0.84, 0.615], rims: ['petal', 'sickle'], kit: [] },
  electric_crossover: { file: 'ecross', name: 'Electric crossover', make: 'Tezla', length: 4.67, width: 1.9, height: 1.625, seat: [0.371, 0.58, 0.235], steering: [0.371, 0.95, 0.615], rims: ['window', 'dash'], kit: [] },
  sport_sedan: { file: 'ssedan', name: 'Sport sedan', make: 'Merced-Benz', length: 4.74, width: 1.88, height: 1.43, seat: [0.367, 0.45, -0.07], steering: [0.367, 0.82, 0.31], rims: ['lattice', 'talon'], kit: ['lip_blade', 'spoiler_wing', 'tape', 'stickers'] },
  rear_drive_coupe: { file: 'coupe', name: 'Rear drive coupe', make: 'Hyunday', length: 4.31, width: 1.82, height: 1.31, seat: [0.355, 0.42, -0.245], steering: [0.355, 0.79, 0.135], rims: ['split', 'disc'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
  muscle_coupe: { file: 'muscle', name: 'Muscle coupe', make: 'Fjord', length: 4.9, width: 1.92, height: 1.4, seat: [0.374, 0.43, -0.21], steering: [0.374, 0.8, 0.17], rims: ['fist', 'tenfold'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
  mid_engine: { file: 'mid', name: 'Mid engine sports car', make: 'Merced-Benz', length: 4.43, width: 1.9, height: 1.235, seat: [0.371, 0.33, 0.115], steering: [0.371, 0.7, 0.495], rims: ['star', 'sickle'], kit: [] },
  tuner_coupe: { file: 'tuner', name: '90s tuner coupe', make: 'Toyoga', length: 4.44, width: 1.7, height: 1.315, seat: [0.332, 0.4, 0.04], steering: [0.332, 0.77, 0.42], rims: ['dial', 'fork'], kit: ['lip_blade', 'exhaust_quad', 'spoiler_wing', 'tape', 'stickers'] },
  first_car: { file: 'first', name: 'Beat-up first car', make: 'Toyoga', length: 4.4, width: 1.69, height: 1.46, seat: [0.33, 0.5, 0.18], steering: [0.33, 0.87, 0.56], rims: ['cover', 'steel'], kit: ['tape', 'stickers'] },
} as const;
export type CarType = keyof typeof TYPES;
