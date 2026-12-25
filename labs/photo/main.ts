/**
 * The game with the photo layer of one area on the ground: /labs/photo/?area=campus&pos=...&look=...
 * `?area=test` lays numbered tiles there, to see that the grid sits right. The numbers behind it: window.__photo.
 */
import { startApp } from '../../src/app/start';
import { createPhotoGroundSystem, photoGround } from '../../src/nature/photo';

(window as unknown as { __photo: typeof photoGround }).__photo = photoGround;
const area = new URLSearchParams(location.search).get('area') ?? 'campus';
void startApp({ add: [createPhotoGroundSystem(area, true)] });
