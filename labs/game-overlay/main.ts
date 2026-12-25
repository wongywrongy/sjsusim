import { startApp } from '../../src/app/start';
import { Overlay } from './game';
import { handle } from './debug';

const overlay = new Overlay();
handle(overlay);
await startApp({ add: [overlay], view: 'time=16.2' }).catch(() => {});
