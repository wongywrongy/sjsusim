/**
 * One setting for the textures of loaded models, set by the shell at start from the quality level and read by the GLB
 * loader. It is a module of its own so that setting it does not pull the loaders into the first download.
 */
export const modelTextures = {
  /** Anisotropic filtering for color textures: 8, or 4 on low. Capped by what the graphics card offers. */
  anisotropy: 8,
};
