/**
 * The real page's entry (index.html): the game with the systems listed in systems.ts.
 * Everything else is in start.ts, which lab pages call too.
 */
import { startApp } from './start';

// A start that fails has already told the player and the console (start.ts); nothing more to do here.
startApp().catch(() => {});
