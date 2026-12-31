// Page side of the alerts panel. Loaded only when a reader opens it. Never asks by itself.
export const state = () => {
  const ios = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const app = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  if (ios && !app) return 'add-to-home-screen';
  if (!('serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window)) return 'not-supported';
  return Notification.permission === 'denied' ? 'blocked' : 'ready';
};
export const words = { 'add-to-home-screen': 'On an iPhone or iPad, press Share, then “Add to Home Screen”. Open the site from there and switch alerts on.', 'not-supported': 'This browser can’t show alerts. The newsletter brings the news by email.', blocked: 'Alerts are blocked for this site in your browser’s settings. Allow them there first.' };
const post = async (api, path, b) => { const r = await fetch(api + path, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify(b) }), j = await r.json(); if (!r.ok) throw new Error(j.error); return j; };
// topics: ['all'] or ['writer:slug', 'reply:123', 'section:politics']. Call it straight from the button press.
export async function on(api, topics) {
  if (state() !== 'ready') throw new Error(words[state()]);
  if (await Notification.requestPermission() !== 'granted') throw new Error('No alerts, then. You can switch them on here at any time.');
  const reg = await navigator.serviceWorker.ready, { key } = await (await fetch(api + '/alerts/key')).json();
  const s = await reg.pushManager.getSubscription() || await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
  return post(api, '/alerts/on', { endpoint: s.endpoint, topics });
}
export async function off(api) { const s = await (await navigator.serviceWorker.ready).pushManager.getSubscription(); if (s) { await post(api, '/alerts/off', { endpoint: s.endpoint }); await s.unsubscribe(); } }
