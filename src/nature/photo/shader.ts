/**
 * The layer's part of the ground shader (hook: ../ground/layer.ts). One texture lookup per pixel at every level: the
 * sharp tile where one lies, else the picture of the whole area. Both hold the same tone, so the switch does not show.
 */

/** Meters: nothing finer than this is taken from the photo close up. Our own grain, joints and blades carry the detail. */
export const SOFT = 0.22;

export function photoPars(slots: number, surfaces: number): string {
  return /* glsl */ `
uniform highp sampler2DArray uPhNear;
uniform sampler2D uPhFar;
uniform vec4 uPhSlot[ ${slots * slots} ];   // tile x, tile z, extra blur while it fades in, used
uniform vec4 uPhGrid;                       // meters per tile, texture share of the border, of the ground, texels per meter
uniform vec4 uPhBox;                        // far picture: west and north edge, 1 / width, 1 / height in meters
uniform vec3 uPhTint[ ${surfaces} ];        // the photo's own color of each surface against ours, for the view from the air
uniform vec3 uPhView;                       // how much of that color, strength of the layer, softest detail in meters

vec2 phAtLeast( vec2 v, float n ) {
	float l = length( v );
	return l > n ? v : ( l > 1e-5 ? v * ( n / l ) : vec2( n, 0.0 ) );
}
/** Lighter, darker or warmer than our material, 1 = the same. dx and dy: meters of ground from pixel to pixel. */
vec3 phTone( vec2 p, vec2 dx, vec2 dy ) {
	vec2 cell = floor( p / uPhGrid.x );
	ivec2 at = ivec2( cell - ${slots}.0 * floor( cell / ${slots}.0 ) );
	vec4 slot = uPhSlot[ at.y * ${slots} + at.x ];
	vec3 t;
	float fine = min( length( dx ), length( dy ) );
	if ( slot.w > 0.5 && slot.x == cell.x && slot.y == cell.y && fine < 0.3 ) {
		float soft = max( uPhView.z, slot.z );
		vec2 uv = uPhGrid.y + ( p / uPhGrid.x - cell ) * uPhGrid.z;
		float s = uPhGrid.z / uPhGrid.x;
		t = textureGrad( uPhNear, vec3( uv, float( at.y * ${slots} + at.x ) ), phAtLeast( dx, soft ) * s, phAtLeast( dy, soft ) * s ).rgb;
	} else {
		vec2 uv = ( p - uPhBox.xy ) * uPhBox.zw;
		t = textureGrad( uPhFar, uv, dx * uPhBox.zw, dy * uPhBox.zw ).rgb;
		if ( any( lessThan( uv, vec2( 0.0 ) ) ) || any( greaterThan( uv, vec2( 1.0 ) ) ) ) t = vec3( 0.5 );
	}
	return pow( t * t * 4.0, vec3( uPhView.y ) );
}
`;
}

export const PHOTO_MAIN = /* glsl */ `
if ( ! gWall ) gAlbedo *= phTone( vGPos.xz, dFdx( vGPos.xz ), dFdy( vGPos.xz ) ) * mix( vec3( 1.0 ), uPhTint[ gId ], uPhView.x );
`;
