/** The lab page: the normal game, started where today's schedule begins, with Passing Period added to it. */
import { startApp } from '../../src/app/start';
import { daySchedule, isKey, todayKey } from './day';
import { PassingPeriod, START_VIEW } from './game';
import './style.css';

const asked = new URLSearchParams(location.search).get('day') ?? '';
const day = daySchedule(isKey(asked) ? asked : todayKey());
const system = new PassingPeriod(day);

declare global {
  interface Window {
    /** For scripts and the curious. */
    __pp: PassingPeriod;
  }
}
window.__pp = system;
// The shell has already shown what went wrong.
startApp({ add: [system], view: START_VIEW(day) }).catch(() => {});
