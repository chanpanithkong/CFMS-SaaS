/**
 * Selling without internet (M22). While the server answers, this tablet holds a lease: signed limits, a block of receipt
 * numbers and a copy of the prices. When the connection is gone it sells within those limits, and uploads afterwards.
 */
import { useSyncExternalStore } from 'react';
import { api, ApiError, newKey, post, readStore, writeStore } from '../api';
import type { Board, Me, MenuItem, SlipLine } from '../types';
import { priceBill, text, units, type Bill, type SnapshotCharge, type SnapshotOffer } from './pricing';
import { canStore, dropSales, erase, read, waitingCount, waitingSales, write } from './store';

const DEVICE = 'cfms_fo_offline_device';
/** Well inside the five minutes after which the server calls a tablet silent. */
const RENEW_MS = 120_000;
const RETRY_MS = 20_000;
/** Most outlets do not use offline selling; asking once in a while is enough. */
const REFUSED_MS = 300_000;
const NET_MS = 45_000;
const PER_UPLOAD = 25;
const PIN_ROUNDS = 600_000;
const PIN_TRIES = 5;

export interface SnapshotItem {
  id: string;
  label_en: string;
  label_km: string;
  category: string;
  channels: string[];
  hours: [string, string] | null;
  station: { id: string; code: string; name: string; name_km: string } | null;
  variants: { id: string; size_code: string; label_en: string; label_km: string; sold_out: boolean; price: Record<SaleChannel, string> }[];
  groups: { id: string; name: string; name_km: string; min: number; max: number; options: { id: string; code: string; label_en: string; label_km: string; price_delta: string }[] }[];
}

export interface Snapshot {
  outlet: { code: string; name: string; name_km: string; currency: string; zone: string; cutoff: string };
  company: { name: string; address: string; phone: string; tax_id: string; footer_en: string; footer_km: string };
  khr_rate: string | null;
  items: SnapshotItem[];
  offers: SnapshotOffer[];
  charges: SnapshotCharge[];
}

export type SaleChannel = 'takeaway' | 'dine_in';

interface Limits {
  lease: string;
  user: string;
  expires: string;
  from: number;
  to: number;
  prefix: string;
  max_cash: string;
  drawers: Record<string, string>;
}

export interface Held {
  lease_id: string;
  terminal_code: string;
  cashier: string;
  limits: Limits;
  grant: string;
  snapshot_version: string;
  /** Clock of the server minus the clock of this tablet. */
  gap: number;
  /** The latest time seen. Turning the clock back gives no extra time. */
  seen: number;
  next: number;
  /** Cents sold under this grant. */
  sold: string;
}

/** The last known state of the room, to sell to a table and to open the app without a connection. */
export interface Scene {
  me: Me;
  outlet: Board['outlet'];
  tables: { session_id: string; label: string }[];
}

export interface CartLine {
  id: string;
  variant_id: string;
  option_ids: string[];
  quantity: number;
  note: string;
  allergy: boolean;
}

export interface OfflineSlip {
  receipt_no: string;
  pickup_no: string | null;
  table_label: string | null;
  at: string;
  bill: Bill;
  lines: (SlipLine & { note: string; allergy: boolean; options_km: string[]; station: SnapshotItem['station'] })[];
  cash: { currency: string; received: string; change: string };
}

interface Stored {
  event: string;
  total: string;
  slip: OfflineSlip;
}

export type Stop = 'time' | 'cash' | 'receipts';

interface Desk {
  ready: boolean;
  held: Held | null;
  snapshot: Snapshot | null;
  scene: Scene | null;
  waiting: number;
  uploading: boolean;
  /** Why this tablet cannot sell offline, or why an upload did not go through. */
  problem: { code: string; message: string } | null;
}

let desk: Desk = { ready: false, held: null, snapshot: null, scene: null, waiting: 0, uploading: false, problem: null };
const EMPTY = desk;
const listeners = new Set<() => void>();

function set(change: Partial<Desk>) {
  desk = { ...desk, ...change };
  listeners.forEach((fn) => fn());
}

export const useDesk = () =>
  useSyncExternalStore(
    (fn) => {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    () => desk,
    () => EMPTY,
  );

/** One change of the stored data at a time, also between windows. */
const alone = <T>(fn: () => Promise<T>) => navigator.locks.request('cfms_fo_offline', fn) as Promise<T>;

async function readAll() {
  const [held, snapshot, scene, waiting] = await Promise.all([read<Held>('held'), read<Snapshot>('snapshot'), read<Scene>('scene'), waitingCount()]);
  set({ held, snapshot, scene, waiting, ready: true });
}

let loading: Promise<void> | null = null;

/** Reads what this tablet already holds. Without encryption there is nothing to read. */
export function loadDesk(): Promise<void> {
  loading ??= canStore()
    ? readAll().catch(async () => {
        // A browser may lose the key or the data; what cannot be read is of no use
        const gone = await erase(true).catch(() => false);
        set({ ready: true, problem: gone ? null : { code: 'UNREADABLE', message: '' } });
      })
    : Promise.resolve(set({ ready: true, problem: { code: 'NOT_SECURE', message: '' } }));
  return loading;
}

function deviceId(): string {
  const known = readStore(DEVICE);
  if (known) return known;
  const made = newKey();
  writeStore(DEVICE, made);
  return made;
}

// ─── Limits ────────────────────────────────────────────────────────────────

export const serverNow = (held: Held) => Math.max(Date.now() + held.gap, held.seen);

export function limitsLeft(held: Held, now = serverNow(held)) {
  const ms = Math.max(0, Date.parse(held.limits.expires) - now);
  const cash = units(held.limits.max_cash, 2) - BigInt(held.sold);
  const receipts = Math.max(0, held.limits.to - held.next + 1);
  const stop: Stop | null = ms <= 0 ? 'time' : cash <= 0n ? 'cash' : receipts <= 0 ? 'receipts' : null;
  return { ms, cash: text(cash < 0n ? 0n : cash), receipts, stop };
}

// ─── While the server answers ──────────────────────────────────────────────

interface Given {
  lease_id: string;
  terminal_code: string;
  cashier: string;
  server_time: string;
  limits: Limits;
  grant: string;
  snapshot_version: string;
  snapshot: Snapshot | null;
  upload_first?: true;
}

let working = false;
let nextTry = 0;
let renewedAt = 0;

/** Takes over a new grant, unless a sale was made under the old one while the answer was on its way. */
async function keep(given: Given, scene: Scene, before: Held | null) {
  await alone(async () => {
    const [now, waiting] = [await read<Held>('held'), await waitingCount()];
    if (waiting || now?.next !== before?.next) return;
    const server = Date.parse(given.server_time);
    const held: Held = {
      lease_id: given.lease_id, terminal_code: given.terminal_code, cashier: given.cashier, limits: given.limits, grant: given.grant, snapshot_version: given.snapshot_version,
      gap: server - Date.now(), seen: server, next: given.limits.from, sold: '0',
    };
    await write({ held, scene, ...(given.snapshot ? { snapshot: given.snapshot } : {}) });
  });
  renewedAt = Date.now();
  await readAll();
  set({ problem: null });
}

/** Sends the sales that wait here, oldest first. They leave the tablet only once the server has confirmed them. */
async function upload() {
  set({ uploading: true });
  try {
    for (;;) {
      const [held, sales] = [await read<Held>('held'), await waitingSales<Stored>(PER_UPLOAD)];
      if (!sales.length || !held) break;
      const events = sales.map((s) => s.value.event);
      const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(events.join('\n'))));
      let confirmed: number;
      try {
        const answer = await api<{ accepted_through_sequence: number }>('/offline/batches/submit', { method: 'POST', timeout: NET_MS, body: {
          lease_id: held.lease_id,
          first_sequence: sales[0].sequence,
          last_sequence: sales.at(-1)!.sequence,
          event_count: sales.length,
          cash_total: text(sales.reduce((sum, s) => sum + units(s.value.total, 2), 0n)),
          payload_hash: `sha256:${Array.from(hash, (b) => b.toString(16).padStart(2, '0')).join('')}`,
          events,
        } });
        confirmed = answer.accepted_through_sequence;
      } catch (err) {
        // The server has numbers of its own accord that this tablet still holds: an answer was lost on the way
        if (!(err instanceof ApiError && err.code === 'SEQUENCE_GAP') || Number(err.details.expected) <= sales[0].sequence) throw err;
        confirmed = Number(err.details.expected) - 1;
      }
      if (confirmed < sales[0].sequence) throw new ApiError(409, 'UPLOAD_STUCK', 'The server did not confirm these sales.');
      await dropSales(confirmed);
      set({ waiting: await waitingCount() });
    }
  } finally {
    set({ uploading: false });
  }
}

/**
 * Called after every answer of the server. Uploads first, then keeps the lease fresh.
 * What goes wrong here never disturbs normal selling; the cashier sees it in the drawer window.
 */
export async function keepReady(board: Board, me: Me, may: { take: boolean; renew: boolean }) {
  if (!canStore() || working || Date.now() < nextTry || !may.renew) return;
  working = true;
  try {
    await loadDesk();
    await navigator.locks.request('cfms_fo_offline_net', { ifAvailable: true }, async (mine) => {
      if (!mine) return;
      const held = await read<Held>('held');
      if (await waitingCount()) {
        if (!held) return;
        // Tells the server how many receipts are here, so nobody counts the drawer without them. A lease that ended still uploads.
        await api(`/offline/leases/${held.lease_id}/renew`, { method: 'POST', timeout: NET_MS, body: { device_id: deviceId(), pending_events: await waitingCount() } }).catch((err) => {
          if (!(err instanceof ApiError) || err.code !== 'LEASE_ENDED') throw err;
        });
        await upload();
        renewedAt = 0;
      }
      const scene: Scene = {
        me,
        outlet: board.outlet,
        tables: board.tables.flatMap((tb) => (tb.session ? [{ session_id: tb.session.id, label: tb.label }] : [])),
      };
      const ask = { device_id: deviceId(), pending_events: 0, have_version: held?.snapshot_version ?? null };
      const current = held && Date.parse(held.limits.expires) > serverNow(held);
      if (held) {
        if (current && held.limits.user === me.user.id && Date.now() - renewedAt < RENEW_MS) {
          if (JSON.stringify(scene) !== JSON.stringify(desk.scene)) {
            await write({ scene });
            set({ scene });
          }
          return;
        }
        try {
          await keep(await api<Given>(`/offline/leases/${held.lease_id}/renew`, { method: 'POST', body: ask, timeout: NET_MS }), scene, held);
          return;
        } catch (err) {
          if (!(err instanceof ApiError) || err.status === 0 || err.status >= 500) throw err;
          // Ended, or no longer ours: with everything uploaded the data goes off this tablet
          if (!['LEASE_ENDED', 'LEASE_HELD_BY_OTHER_TABLET', 'NOT_FOUND'].includes(err.code)) throw err;
          await alone(() => erase(false));
          await readAll();
          ask.have_version = null;
        }
      }
      const shift = board.shifts.find((s) => s.status === 'open' && s.cashier_id === me.user.id && (me.terminals ?? []).some((x) => x.id === s.terminal_id));
      if (!shift || !may.take) return;
      await keep(await api<Given>('/offline/leases', { method: 'POST', timeout: NET_MS, body: { ...ask, terminal_id: shift.terminal_id } }), scene, null);
      void navigator.storage?.persist?.().catch(() => false);
    });
  } catch (err) {
    const known = err instanceof ApiError;
    nextTry = Date.now() + (known && err.status >= 400 && err.status < 500 && !desk.waiting ? REFUSED_MS : RETRY_MS);
    if (!known || err.status !== 0) set({ problem: { code: known ? err.code : 'UNKNOWN', message: known ? err.message : '' } });
  } finally {
    working = false;
  }
}

/** After a drawer was opened, or when somebody asks: do not wait for the next turn. */
export const tryNow = () => {
  nextTry = 0;
  renewedAt = 0;
};

/** Before somebody signs out. False while receipts are still here: then the person has to stay until they are uploaded. */
export async function letGo(): Promise<boolean> {
  if (!canStore()) return true;
  await loadDesk();
  if (await waitingCount()) return false;
  const held = await read<Held>('held');
  if (held) await post(`/offline/leases/${held.lease_id}/revoke`, { reason: 'Signed out on the tablet' }).catch(() => {});
  await alone(() => erase(true));
  renewedAt = 0;
  await readAll();
  return true;
}

// ─── While it does not ─────────────────────────────────────────────────────

const minutesIn = (zone: string, at: number) => {
  const [h, m] = new Intl.DateTimeFormat('en-GB', { timeZone: zone, hour: '2-digit', minute: '2-digit', hour12: false }).format(at).split(':');
  return (Number(h) % 24) * 60 + Number(m);
};

/** The stored menu in the shape of the normal order screen. */
export function offlineMenu(snapshot: Snapshot, channel: SaleChannel, at: number): MenuItem[] {
  const now = minutesIn(snapshot.outlet.zone, at);
  const open = (hours: SnapshotItem['hours']) => {
    if (!hours) return true;
    const [from, to] = hours.map((h) => Number(h.slice(0, 2)) * 60 + Number(h.slice(3, 5)));
    return from <= to ? from <= now && now <= to : now >= from || now <= to;
  };
  return snapshot.items
    .filter((i) => (!i.channels.length || i.channels.includes(channel)) && open(i.hours))
    .map((i) => ({
      id: i.id, sku: '', photo: null, label_en: i.label_en, label_km: i.label_km, category: i.category, station_code: i.station?.code ?? '',
      variants: i.variants.map((v) => ({ id: v.id, size_code: v.size_code, label_en: v.label_en, label_km: v.label_km, effective_price: Number(v.price[channel]), available: !v.sold_out, sold_out_here: false })),
      modifier_groups: i.groups.map((g) => ({
        id: g.id, group_name: g.name, group_name_km: g.name_km, min_choices: g.min, max_choices: g.max,
        options: g.options.map((o) => ({ id: o.id, label_en: o.label_en, label_km: o.label_km, price_delta: Number(o.price_delta) })),
      })),
    }));
}

function look(snapshot: Snapshot, line: CartLine) {
  const item = snapshot.items.find((i) => i.variants.some((v) => v.id === line.variant_id))!;
  const size = item.variants.find((v) => v.id === line.variant_id)!;
  const all = item.groups.flatMap((g) => g.options);
  return { item, size, options: line.option_ids.map((id) => all.find((o) => o.id === id)!) };
}

export const describe = (snapshot: Snapshot, line: CartLine) => look(snapshot, line);

export function priceCart(snapshot: Snapshot, cart: CartLine[], channel: SaleChannel, at: number): Bill {
  const lines = cart.map((line) => {
    const { item, size, options } = look(snapshot, line);
    return { prices: [size.price[channel], ...options.map((o) => o.price_delta)], quantity: line.quantity, category: item.category };
  });
  return priceBill(lines, snapshot.offers, snapshot.charges, channel, at);
}

/** What the drawer takes for a bill in riel, in cents of riel, as the server counts it. */
export const inRiel = (total: string, rate: string) => (units(total, 2) * units(rate, 8) * 2n + 10n ** 8n) / (2n * 10n ** 8n);

export interface Sale {
  cart: CartLine[];
  channel: SaleChannel;
  table: Scene['tables'][number] | null;
  locale: string;
  currency: 'USD' | 'KHR';
  received: string;
  /** When the connection was lost. */
  since: number;
}

export class SaleStopped extends Error {
  constructor(public stop: Stop | 'person' | 'received') {
    super(stop);
  }
}

/** Takes the cash and gives the next reserved number. The receipt is stored before it is shown. */
export async function sell(sale: Sale, userId: string): Promise<OfflineSlip> {
  const slip = await alone(async () => {
    const [held, snapshot] = [await read<Held>('held'), await read<Snapshot>('snapshot')];
    if (!held || !snapshot || held.limits.user !== userId) throw new SaleStopped('person');
    const now = serverNow(held);
    const left = limitsLeft(held, now);
    if (left.stop) throw new SaleStopped(left.stop);
    const bill = priceCart(snapshot, sale.cart, sale.channel, now);
    const total = units(bill.total, 2);
    if (total > units(left.cash, 2)) throw new SaleStopped('cash');
    const base = sale.currency === snapshot.outlet.currency;
    if (!base && (!snapshot.khr_rate || !held.limits.drawers[sale.currency])) throw new SaleStopped('received');
    const due = base ? total : inRiel(bill.total, snapshot.khr_rate!);
    const received = units(sale.received, 2);
    if (received < due) throw new SaleStopped('received');

    const sequence = held.next;
    const at = new Date(now).toISOString();
    const event = JSON.stringify({
      sequence, grant: held.grant, occurred_at: at, offline_since: new Date(Math.min(sale.since + held.gap, now)).toISOString(), channel: sale.channel,
      ...(sale.table ? { session_id: sale.table.session_id, table_label: sale.table.label } : {}),
      locale: sale.locale, total: bill.total,
      lines: sale.cart.map((l) => ({ variant_id: l.variant_id, option_ids: l.option_ids, quantity: l.quantity, note: l.note, dietary_flagged: l.allergy })),
      cash: { currency: sale.currency, received: text(received) },
    });
    const made: OfflineSlip = {
      receipt_no: `${held.limits.prefix}${String(sequence).padStart(6, '0')}`,
      pickup_no: sale.channel === 'takeaway' ? `F${String(sequence % 1000).padStart(3, '0')}` : null,
      table_label: sale.table?.label ?? null,
      at,
      bill,
      lines: sale.cart.map((l, i) => {
        const { item, size, options } = look(snapshot, l);
        return {
          label_en: item.label_en, label_km: item.label_km, size_code: size.size_code, quantity: l.quantity, net: bill.nets[i], note: l.note, allergy: l.allergy, station: item.station,
          options: options.map((o) => o.label_en), options_km: options.map((o) => o.label_km || o.label_en),
        };
      }),
      cash: { currency: sale.currency, received: text(received), change: text(received - due) },
    };
    const next: Held = { ...held, next: sequence + 1, sold: String(BigInt(held.sold) + total), seen: now };
    await write({ held: next }, { sequence, value: { event, total: bill.total, slip: made } satisfies Stored });
    return made;
  });
  await readAll();
  return slip;
}

/** The receipts that are still on this tablet, newest first, to print one again. */
export const waitingSlips = async () => (await waitingSales<Stored>(1000)).map((s) => s.value.slip).reverse();

// ─── The person, without the server ────────────────────────────────────────

interface Secrets {
  user: string;
  tries: number;
  salt: string;
  kinds: Record<string, string>;
}

const hex = (bytes: Uint8Array) => Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');

async function stretch(secret: string, salt: string): Promise<string> {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(secret), 'PBKDF2', false, ['deriveBits']);
  return hex(new Uint8Array(await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: new TextEncoder().encode(salt), iterations: PIN_ROUNDS }, key, 256)));
}

/** After the server accepted a PIN or password: remembers how to check it here, in case the screen locks without internet. */
export async function rememberSecret(user: string, kind: 'pin' | 'password', secret: string) {
  if (!canStore()) return;
  const before = await read<Secrets>('secrets').catch(() => null);
  const salt = before?.user === user ? before.salt : newKey();
  const kinds = { ...(before?.user === user ? before.kinds : {}), [kind]: await stretch(secret, salt) };
  await write({ secrets: { user, tries: 0, salt, kinds } satisfies Secrets });
}

/** True when it is right; otherwise how many tries are left. Null: this tablet cannot tell. */
export async function checkSecret(user: string, kind: 'pin' | 'password', secret: string): Promise<true | number | null> {
  if (!canStore()) return null;
  return alone(async () => {
    const known = await read<Secrets>('secrets');
    if (known?.user !== user || !known.kinds[kind]) return null;
    if (known.tries >= PIN_TRIES) return 0;
    // Counted before the check, so closing the app does not give the try back
    await write({ secrets: { ...known, tries: known.tries + 1 } });
    if ((await stretch(secret, known.salt)) !== known.kinds[kind]) return PIN_TRIES - known.tries - 1;
    await write({ secrets: { ...known, tries: 0 } });
    return true;
  });
}

/** The person whose sign-in could not be checked because there is no connection. Only the holder of the lease may go on. */
export async function knownPerson(): Promise<Me | null> {
  await loadDesk();
  return desk.held && desk.scene && desk.scene.me.user.id === desk.held.limits.user ? desk.scene.me : null;
}
