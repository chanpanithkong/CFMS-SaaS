/**
 * What the tablet keeps for the time without internet: encrypted, in the database of the browser (SEC-43).
 * The key is made on this tablet and the browser never gives it out, so a copied database cannot be read elsewhere.
 */
const NAME = 'cfms_fo_offline';

/** Every sale is stored under its receipt number; everything else under a name. */
type Box = { iv: Uint8Array<ArrayBuffer>; data: ArrayBuffer };
type Slot = 'held' | 'snapshot' | 'scene' | 'person' | 'secrets';

const wait = <T>(request: IDBRequest<T>) =>
  new Promise<T>((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });

const finished = (tx: IDBTransaction) =>
  new Promise<void>((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onabort = tx.onerror = () => reject(tx.error);
  });

let opening: Promise<IDBDatabase> | null = null;

function open(): Promise<IDBDatabase> {
  opening ??= (async () => {
    const request = indexedDB.open(NAME, 1);
    request.onupgradeneeded = () => ['key', 'slots', 'sales'].forEach((name) => request.result.createObjectStore(name));
    const db = await wait(request);
    db.onclose = db.onversionchange = () => {
      db.close();
      opening = null;
    };
    return db;
  })().catch((err) => {
    opening = null;
    throw err;
  });
  return opening;
}

/** Only on https or localhost does a browser offer encryption and a page that opens without internet. */
export const canStore = () => typeof window !== 'undefined' && window.isSecureContext && Boolean(window.crypto?.subtle && window.indexedDB && navigator.locks);

async function secretKey(): Promise<CryptoKey> {
  const db = await open();
  const known = await wait<CryptoKey | undefined>(db.transaction('key').objectStore('key').get('main'));
  if (known) return known;
  const made = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
  // Two windows may both make one: the first that is stored counts
  const tx = db.transaction('key', 'readwrite');
  const store = tx.objectStore('key');
  const first = await wait<CryptoKey | undefined>(store.get('main'));
  if (!first) store.put(made, 'main');
  await finished(tx);
  return first ?? made;
}

async function lock(name: string, value: unknown): Promise<Box> {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  // The name is part of the seal: a box cannot be passed off as another one
  const data = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: new TextEncoder().encode(name) }, await secretKey(), new TextEncoder().encode(JSON.stringify(value)));
  return { iv, data };
}

async function unlock<T>(name: string, box: Box): Promise<T> {
  const text = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: box.iv, additionalData: new TextEncoder().encode(name) }, await secretKey(), box.data);
  return JSON.parse(new TextDecoder().decode(text));
}

export async function read<T>(slot: Slot): Promise<T | null> {
  const box = await wait<Box | undefined>((await open()).transaction('slots').objectStore('slots').get(slot));
  return box ? unlock<T>(slot, box) : null;
}

/** All or nothing: the sale and the counters it moves are stored together, or neither. */
export async function write(slots: Partial<Record<Slot, unknown>>, sale?: { sequence: number; value: unknown }) {
  const boxes = await Promise.all(Object.entries(slots).map(async ([name, value]) => [name, await lock(name, value)] as const));
  const event = sale && (await lock(`sale:${sale.sequence}`, sale.value));
  const tx = (await open()).transaction(['slots', 'sales'], 'readwrite', { durability: 'strict' });
  for (const [name, box] of boxes) tx.objectStore('slots').put(box, name);
  // add, not put: a receipt number that is in use already stops the sale
  if (sale) tx.objectStore('sales').add(event, sale.sequence);
  await finished(tx);
}

export async function waitingCount(): Promise<number> {
  return wait((await open()).transaction('sales').objectStore('sales').count());
}

/** The oldest sales first, in the order of their receipt numbers. */
export async function waitingSales<T>(limit: number): Promise<{ sequence: number; value: T }[]> {
  const store = (await open()).transaction('sales').objectStore('sales');
  const [keys, boxes] = await Promise.all([wait(store.getAllKeys(null, limit)), wait<Box[]>(store.getAll(null, limit))]);
  return Promise.all(boxes.map(async (box, i) => ({ sequence: Number(keys[i]), value: await unlock<T>(`sale:${keys[i]}`, box) })));
}

/** Only after the server confirmed them. */
export async function dropSales(upTo: number) {
  const tx = (await open()).transaction('sales', 'readwrite');
  tx.objectStore('sales').delete(IDBKeyRange.upperBound(upTo));
  await finished(tx);
}

/** Takes the offline data off this tablet; `all` also forgets the person and the key. Refuses while a sale is still on it. */
export async function erase(all: boolean): Promise<boolean> {
  const tx = (await open()).transaction(['key', 'slots', 'sales'], 'readwrite');
  const left = await wait(tx.objectStore('sales').count());
  if (!left && all) ['key', 'slots'].forEach((name) => tx.objectStore(name).clear());
  else if (!left) (['held', 'snapshot', 'scene'] satisfies Slot[]).forEach((slot) => tx.objectStore('slots').delete(slot));
  await finished(tx);
  return !left;
}
