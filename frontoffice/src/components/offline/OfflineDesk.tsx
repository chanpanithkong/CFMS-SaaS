'use client';

import { Banknote, CheckCircle2, CreditCard, Lock, Plus, Printer, QrCode, Receipt, ReceiptText, ShoppingBag, Wifi, WifiOff } from 'lucide-react';
import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { categoryColor } from '../../lib/colors';
import { money, type Currency } from '../../lib/currency';
import { useI18n } from '../../lib/i18n';
import { describe, inRiel, limitsLeft, offlineMenu, priceCart, SaleStopped, sell, serverNow, useDesk, waitingSlips, type CartLine, type OfflineSlip, type SaleChannel } from '../../lib/offline/desk';
import { useSession } from '../../lib/session';
import type { BoardLine, MenuItem } from '../../lib/types';
import { newKey } from '../../lib/api';
import { DisplayMenu, LanguageMenu } from '../HeaderMenus';
import { MoneyInput } from '../MoneyInput';
import { NumberPad } from '../NumberPad';
import { OptionsModal, type NewLine } from '../OptionsModal';
import { MenuCard, TicketLine } from '../OrderView';
import { quickCash, upTo } from '../PaymentModal';
import { Slip } from '../Slip';
import { Button, Choice, Empty, iconButton, inputClass, Modal, Notice } from '../ui/kit';
import { STOPS, useDuration } from './OfflineStatus';

/** The order being made. It outlives the lock screen, which takes this screen away. */
let draft = { user: '', cart: [] as CartLine[], tableId: '' };

/** The order screen for the time without internet: cash only, within the limits of the lease. */
export function OfflineDesk({ online, since, canLeave, onLeave }: { online: boolean; since: number; /** There is a normal screen to go back to */ canLeave: boolean; onLeave: () => void }) {
  const { t, pick } = useI18n();
  const { lock } = useSession();
  const desk = useDesk();
  const duration = useDuration();
  const held = desk.held!;
  const snapshot = desk.snapshot!;
  const currency = snapshot.outlet.currency;
  const [now, setNow] = useState(() => serverNow(held));
  const mine = draft.user === held.limits.user;
  const [tableId, setTableId] = useState(mine ? draft.tableId : '');
  const [cart, setCart] = useState<CartLine[]>(mine ? draft.cart : []);
  useEffect(() => {
    draft = { user: held.limits.user, cart, tableId };
  }, [held.limits.user, cart, tableId]);
  const [category, setCategory] = useState('all');
  const [query, setQuery] = useState('');
  const [customizing, setCustomizing] = useState<MenuItem | null>(null);
  const [paying, setPaying] = useState(false);
  const [history, setHistory] = useState(false);
  // The first loss counts for the whole sale, also when the connection comes and goes
  const [lostAt] = useState(since);

  useEffect(() => {
    const timer = setInterval(() => setNow(serverNow(held)), 5_000);
    return () => clearInterval(timer);
  }, [held]);

  // Back to normal work as soon as there is an answer and nobody is in the middle of an order
  const idle = !cart.length && !paying && !history;
  useEffect(() => {
    if (online && idle) onLeave();
  }, [online, idle, onLeave]);

  const tables = desk.scene?.tables ?? [];
  const table = tables.find((tb) => tb.session_id === tableId) ?? null;
  const channel: SaleChannel = table ? 'dine_in' : 'takeaway';
  const minute = Math.floor(now / 60_000);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const items = useMemo(() => offlineMenu(snapshot, channel, now), [snapshot, channel, minute]);
  const categories = useMemo(() => [...new Set(items.map((i) => i.category))], [items]);
  const words = query.trim().toLowerCase();
  const shown = items.filter((i) => (words ? `${i.label_en} ${i.label_km}`.toLowerCase().includes(words) : category === 'all' || i.category === category));
  const left = limitsLeft(held, now);
  const bill = priceCart(snapshot, cart, channel, now);
  const over = Number(bill.total) > Number(left.cash);

  const add = (line: NewLine) =>
    setCart((was) => {
      const same = was.find((l) => l.variant_id === line.variantId && l.option_ids.join() === line.optionIds.join() && l.note === line.note && l.allergy === line.allergy);
      if (same) return was.map((l) => (l === same ? { ...l, quantity: Math.min(999, l.quantity + line.quantity) } : l));
      return [...was, { id: newKey(), variant_id: line.variantId, option_ids: line.optionIds, quantity: line.quantity, note: line.note, allergy: line.allergy }];
    });
  const tap = (item: MenuItem) => {
    const sizes = item.variants.filter((v) => v.available);
    if (!sizes.length) return;
    if (item.variants.length > 1 || item.modifier_groups.some((g) => g.min_choices > 0)) setCustomizing(item);
    else add({ variantId: sizes[0].id, optionIds: [], quantity: 1, note: '', allergy: false });
  };

  const lines: BoardLine[] = cart.map((l, i) => {
    const { item, size, options } = describe(snapshot, l);
    return {
      id: l.id, variant_id: l.variant_id, label_en: item.label_en, label_km: item.label_km, size_code: size.size_code, quantity: l.quantity, options, note: l.note || null, dietary_flagged: l.allergy,
      is_comp: false, seats: [], state: 'unsent', amount: Number(bill.nets[i]),
    };
  });
  const count = cart.reduce((n, l) => n + l.quantity, 0);

  return (
    <div className="min-h-dvh md:h-dvh flex flex-col">
      <header className="sticky top-0 z-30 shrink-0 bg-white border-b border-zinc-200">
        <div className="bg-amber-900 text-white px-3 sm:px-4 py-2 flex flex-wrap items-center gap-x-5 gap-y-1" role="status">
          <span className="text-base font-bold inline-flex items-center gap-2">
            {online ? <Wifi className="w-5 h-5" /> : <WifiOff className="w-5 h-5" />} {t(online ? 'The connection is back. Finish this order.' : 'Selling without internet')}
          </span>
          <span className="text-sm tabular-nums">{t('Time left: {time}', { time: duration(left.ms) })}</span>
          <span className="text-sm tabular-nums">{t('Cash left: {amount}', { amount: money(left.cash, currency) })}</span>
          <span className="text-sm tabular-nums">{t('Receipts left: {count}', { count: left.receipts })}</span>
          <span className="text-sm tabular-nums">{t('To upload: {count}', { count: desk.waiting })}</span>
        </div>
        <div className="px-3 sm:px-4 py-2 flex items-center justify-between gap-2">
          <p className="min-w-0 text-sm font-bold truncate">
            {pick(snapshot.outlet.name, snapshot.outlet.name_km)} <span className="font-normal text-zinc-500">{held.terminal_code}</span>
          </p>
          <div className="flex items-center gap-1.5">
            <button type="button" className={iconButton} disabled={!desk.waiting} onClick={() => setHistory(true)}>
              <ReceiptText className="w-4 h-4" /> <span className="text-xs font-semibold">{t('Receipts')}</span>
            </button>
            <LanguageMenu />
            <DisplayMenu />
            <button type="button" className={iconButton} onClick={lock} title={t('Lock the screen')} aria-label={t('Lock the screen')}>
              <Lock className="w-4 h-4" />
            </button>
            {/* The old screens stay within reach: the kitchen may still want to read the last known tickets */}
            {canLeave && !cart.length && (
              <Button tone="outline" onClick={onLeave}>
                {t('Back')}
              </Button>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1 min-h-0 md:flex">
        <section className="flex-1 min-w-0 md:overflow-y-auto px-3 sm:px-4 pt-3 pb-6 space-y-3">
          {left.stop && <Notice tone="bad">{t(STOPS[left.stop])}</Notice>}
          <div className="flex flex-wrap items-center gap-2">
            <Choice
              label={t('Kind of order')}
              value={tableId}
              onChange={setTableId}
              options={[{ value: '', label: t('Takeaway') }, ...tables.map((tb) => ({ value: tb.session_id, label: tb.label }))]}
            />
            <input type="search" aria-label={t('Search the menu')} placeholder={t('Search the menu')} value={query} onChange={(e) => setQuery(e.target.value)} className={`${inputClass} !w-auto flex-1 min-w-[150px]`} />
          </div>
          {!words && (
            <div className="flex gap-2 overflow-x-auto no-scrollbar" role="group" aria-label={t('Categories')}>
              {['all', ...categories].map((c) => {
                const color = c === 'all' ? { solid: 'bg-zinc-900 text-white', soft: 'bg-zinc-200 text-zinc-900' } : categoryColor(c, categories);
                return (
                  <button key={c} type="button" aria-pressed={c === category} onClick={() => setCategory(c)} className={`min-h-[52px] min-w-[84px] shrink-0 px-3 rounded-xl text-base font-bold whitespace-nowrap ${c === category ? color.solid : color.soft}`}>
                    {t(c === 'all' ? 'All' : c)}
                  </button>
                );
              })}
            </div>
          )}
          <div className="grid grid-cols-[repeat(auto-fill,minmax(148px,1fr))] gap-2.5">
            {shown.map((item) => (
              <MenuCard
                key={item.id}
                item={item}
                photos={false}
                currency={currency}
                color={categoryColor(item.category, categories)}
                disabled={Boolean(left.stop)}
                count={cart.filter((l) => item.variants.some((v) => v.id === l.variant_id)).reduce((n, l) => n + l.quantity, 0)}
                onTap={() => tap(item)}
                onCustomize={() => setCustomizing(item)}
              />
            ))}
          </div>
        </section>

        <aside aria-label={t('Order')} className="md:w-[320px] lg:w-[380px] shrink-0 bg-white border-t md:border-t-0 md:border-l border-zinc-200 flex flex-col">
          <h2 className="px-4 py-3 text-xl font-bold border-b border-zinc-200">{table ? table.label : t('New takeaway')}</h2>
          <div className="flex-1 min-h-0 md:overflow-y-auto px-4">
            {lines.length ? (
              <ul className="divide-y divide-zinc-200">
                {lines.map((l) => (
                  <TicketLine
                    key={l.id}
                    line={l}
                    soldOut={false}
                    currency={currency}
                    editable
                    onChange={(by) => setCart((was) => was.map((x) => (x.id === l.id ? { ...x, quantity: Math.max(1, Math.min(999, x.quantity + by)) } : x)))}
                    onRemove={() => setCart((was) => was.filter((x) => x.id !== l.id))}
                  />
                ))}
              </ul>
            ) : (
              <Empty icon={<ShoppingBag className="w-6 h-6" />} title={t('No items yet')} text={t('Orders and bills from before the cut cannot be paid here. They come back with the connection.')} />
            )}
          </div>
          <div className="sticky bottom-0 px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))] border-t-2 border-zinc-200 bg-zinc-50 space-y-3">
            {Number(bill.discount) > 0 && (
              <div className="flex justify-between text-sm text-zinc-600">
                <span>{t('Discount')}</span>
                <span className="font-mono tabular-nums">{money(-Number(bill.discount), currency)}</span>
              </div>
            )}
            <div className="flex items-baseline justify-between">
              <span className="text-base font-semibold text-zinc-700">{t('Total')}</span>
              <span className="font-mono text-3xl font-bold tabular-nums">{money(bill.total, currency)}</span>
            </div>
            {over && !left.stop && <Notice>{t('This bill is over the cash that may still be taken without internet.')}</Notice>}
            <Button big className="w-full !min-h-[60px] !text-lg !bg-emerald-700 hover:!bg-emerald-800 disabled:!bg-zinc-300" disabled={!count || over || Boolean(left.stop)} onClick={() => setPaying(true)}>
              <Receipt className="w-5 h-5" /> {t('Pay')}
            </Button>
          </div>
        </aside>
      </main>

      {customizing && (
        <OptionsModal
          item={customizing}
          currency={currency}
          onClose={() => setCustomizing(null)}
          onAdd={(line) => {
            setCustomizing(null);
            add(line);
          }}
        />
      )}
      {paying && <OfflinePayment cart={cart} channel={channel} table={table} since={lostAt} total={bill.total} onSold={() => { setCart([]); setTableId(''); }} onClose={() => setPaying(false)} />}
      {history && <History onClose={() => setHistory(false)} />}
    </div>
  );
}

function OfflinePayment({ cart, channel, table, since, total, onSold, onClose }: { cart: CartLine[]; channel: SaleChannel; table: { session_id: string; label: string } | null; since: number; total: string; onSold: () => void; onClose: () => void }) {
  const { t, lang } = useI18n();
  const { me } = useSession();
  const { held, snapshot } = useDesk();
  const base = snapshot!.outlet.currency as Currency;
  const rate = snapshot!.khr_rate;
  const riel = base !== 'KHR' && rate && held!.limits.drawers.KHR ? rate : null;
  const [currency, setCurrency] = useState<Currency>(base);
  const [amount, setAmount] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [slip, setSlip] = useState<OfflineSlip | null>(null);
  const exact = currency === base ? Number(total) : Math.ceil(Number(inRiel(total, rate!)) / 100);
  const due = currency === 'KHR' ? upTo(exact, 100) : exact;
  const typed = Number(amount || 0);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (busy || slip) return;
    setBusy(true);
    setError('');
    try {
      setSlip(await sell({ cart, channel, table, locale: lang, currency, received: amount, since }, me!.user.id));
      onSold();
    } catch (err) {
      const stop = err instanceof SaleStopped ? err.stop : null;
      setError(t(stop === 'received' ? 'The money received is less than the bill.' : stop === 'person' ? 'This tablet may no longer sell without internet.' : stop ? STOPS[stop] : 'The receipt could not be stored on this tablet. Do not take the money. Try again.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      title={t('Pay {order}', { order: table?.label ?? t('Takeaway') })}
      full
      onClose={onClose}
      footer={
        slip ? (
          <div className="flex gap-3 max-w-6xl mx-auto">
            <Button tone="outline" big className="!min-h-[60px] flex-1" onClick={() => window.print()}>
              <Printer className="w-5 h-5" /> {t('Print receipt and kitchen slips')}
            </Button>
            <Button big className="!min-h-[60px] !text-lg flex-1" onClick={onClose}>
              <Plus className="w-5 h-5" /> {t('Next order')}
            </Button>
          </div>
        ) : (
          <Button big type="submit" form="fo-offline-pay" busy={busy} disabled={typed < exact} className="w-full !min-h-[60px] !text-lg !bg-emerald-700 hover:!bg-emerald-800 disabled:!bg-zinc-300">
            {t('Take {amount}', { amount: money(typed, currency) })}
          </Button>
        )
      }
    >
      {slip ? (
        <div className="max-w-6xl mx-auto grid gap-6 md:grid-cols-2 items-start">
          <div role="status" className="rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-950 p-6 md:py-12 text-center">
            <CheckCircle2 className="w-12 h-12 mx-auto text-emerald-700" />
            <p className="mt-2 text-lg font-bold">{t('Payment complete.')}</p>
            {Number(slip.cash.change) >= (slip.cash.currency === 'KHR' ? 1 : 0.01) && (
              <>
                <p className="mt-5 text-base">{t('Change')}</p>
                <p className="font-mono text-5xl md:text-6xl font-bold tabular-nums">{money(slip.cash.change, slip.cash.currency)}</p>
              </>
            )}
            <p className="mt-5 text-sm">{t('The kitchen sees nothing on its screen now. Give it the printed slip.')}</p>
          </div>
          <OfflineReceipt slip={slip} />
        </div>
      ) : (
        <form id="fo-offline-pay" onSubmit={(e) => void submit(e)} className="max-w-6xl mx-auto grid gap-4 md:gap-x-8 md:grid-cols-2 items-start">
          <div className="space-y-3 min-w-0">
          <div className="rounded-2xl bg-brand-900 text-white px-5 py-4">
            <p className="text-sm font-medium text-white/80">{t('To pay')}</p>
            <p className="flex items-baseline gap-3 flex-wrap justify-between">
              <span className="font-mono text-4xl font-bold tabular-nums">{money(total, base)}</span>
              {riel && <span className="font-mono text-xl text-white/80 tabular-nums">{money(Number(inRiel(total, riel)) / 100, 'KHR')}</span>}
            </p>
          </div>
          {error && <Notice tone="bad">{error}</Notice>}
          <div role="group" aria-label={t('How does the guest pay?')} className="grid grid-cols-4 gap-2">
            {(
              [
                [base, t(base === 'KHR' ? 'Cash ៛' : 'Cash $'), Banknote, true],
                ...(base === 'KHR' ? [] : [['KHR', t('Cash ៛'), Banknote, Boolean(riel)]]),
                ['qr', 'KHQR', QrCode, false],
                ['card', t('Card'), CreditCard, false],
              ] as [string, string, typeof Banknote, boolean][]
            ).map(([id, label, Icon, usable]) => (
              <button
                key={id}
                type="button"
                aria-pressed={id === currency}
                disabled={!usable}
                aria-describedby={id === 'qr' || id === 'card' ? 'fo-offline-closed' : undefined}
                onClick={() => {
                  setCurrency(id as Currency);
                  setAmount('');
                }}
                className={`min-h-[52px] rounded-xl border-2 text-base font-bold inline-flex items-center justify-center gap-2 disabled:opacity-40 disabled:cursor-not-allowed ${id === currency ? 'border-brand-900 bg-brand-900 text-white' : 'border-zinc-200 bg-white'}`}
              >
                <Icon className="w-5 h-5 hidden sm:block" /> {label}
              </button>
            ))}
          </div>
          <p id="fo-offline-closed" className="text-sm text-zinc-600">
            {t('KHQR and cards need the internet: nobody could confirm the payment. Take cash.')} {t('Refunds, points and price changes also wait for the connection.')}
          </p>
          </div>
          <div className="space-y-3 min-w-0">
          <MoneyInput key={currency} label={t('Money received')} currency={currency} value={amount} onChange={setAmount} large pad />
          <NumberPad value={amount} currency={currency} quick={quickCash(due, currency)} onChange={setAmount} />
          <p className="min-h-[40px] flex items-baseline justify-between" aria-live="polite">
            {typed > exact && (
              <>
                <span className="text-base font-semibold text-zinc-700">{t('Change')}</span>
                <span className="font-mono text-3xl font-bold tabular-nums text-emerald-800">{money(typed - exact, currency)}</span>
              </>
            )}
          </p>
          </div>
        </form>
      )}
    </Modal>
  );
}

/** The receipt, and on paper behind it one slip for each station of the kitchen. */
function OfflineReceipt({ slip }: { slip: OfflineSlip }) {
  const { t, pick, lang } = useI18n();
  const { snapshot, scene } = useDesk();
  const { me } = useSession();
  const stations = [...new Map(slip.lines.filter((l) => l.station).map((l) => [l.station!.id, l.station!])).values()];
  const { outlet, khr_rate, company } = snapshot!;
  return (
    <Slip
      doc={{
        receipt_no: slip.receipt_no, bill_no: '', order_no: '', pickup_no: slip.pickup_no, table_label: slip.table_label, at: slip.at, balance: 0, currency: outlet.currency,
        subtotal: slip.bill.subtotal, discount: slip.bill.discount, service: slip.bill.service, tax: slip.bill.tax, total: slip.bill.total,
        lines: slip.lines.map((l) => ({ ...l, options: lang === 'km' ? l.options_km : l.options })),
        tenders: [{ method: 'cash', ...slip.cash }],
        offline: { outlet: { name: outlet.name, name_km: outlet.name_km, address: scene?.outlet.address || company.address, phone: scene?.outlet.phone || company.phone }, khr_rate: khr_rate ? Number(khr_rate) : null, tax_id: company.tax_id },
      }}
    >
      {stations.map((s) => (
        <div key={s.id} className="break-before-page pt-4 font-mono text-black space-y-2">
          <p className="text-center font-bold text-base">{pick(s.name, s.name_km)}</p>
          <p className="text-center font-bold text-2xl">{slip.table_label ?? slip.pickup_no}</p>
          <p className="text-center text-xs border-b border-dashed border-zinc-400 pb-2">
            {slip.receipt_no} · {new Date(slip.at).toLocaleTimeString('en-GB', { timeStyle: 'short' })} · {me?.user.full_name}
          </p>
          {slip.lines
            .filter((l) => l.station?.id === s.id)
            .map((l, i) => (
              <div key={i} className="text-sm">
                <p className="font-bold text-base">
                  {l.quantity}× {pick(l.label_en, l.label_km)} {l.size_code}
                </p>
                {l.options.length > 0 && <p className="pl-4">+ {(lang === 'km' ? l.options_km : l.options).join(', ')}</p>}
                {(l.note || l.allergy) && (
                  <p className="pl-4 font-bold">
                    {l.allergy ? `${t('Allergy')}! ` : ''}
                    {l.note}
                  </p>
                )}
              </div>
            ))}
        </div>
      ))}
    </Slip>
  );
}

/** Receipts that are still on this tablet. After the upload they are in the back office like any other. */
function History({ onClose }: { onClose: () => void }) {
  const { t } = useI18n();
  const { snapshot } = useDesk();
  const [slips, setSlips] = useState<OfflineSlip[]>([]);
  const [open, setOpen] = useState<OfflineSlip | null>(null);
  useEffect(() => {
    waitingSlips().then(setSlips, () => {});
  }, []);
  return (
    <Modal
      title={t('Receipts on this tablet')}
      onClose={open ? () => setOpen(null) : onClose}
      footer={
        open && (
          <Button big className="w-full" onClick={() => window.print()}>
            <Printer className="w-5 h-5" /> {t('Print receipt and kitchen slips')}
          </Button>
        )
      }
    >
      {open ? (
        <OfflineReceipt slip={open} />
      ) : (
        <ul className="space-y-2">
          {slips.map((s) => (
            <li key={s.receipt_no}>
              <button type="button" onClick={() => setOpen(s)} className="w-full min-h-[56px] rounded-xl border border-zinc-200 hover:border-zinc-400 px-4 flex items-center justify-between gap-3 text-sm">
                <span className="text-left">
                  <span className="block font-mono font-semibold">{s.receipt_no}</span>
                  <span className="text-xs text-zinc-500">{[new Date(s.at).toLocaleTimeString('en-GB', { timeStyle: 'short' }), s.table_label ?? s.pickup_no].join(' · ')}</span>
                </span>
                <span className="font-mono font-semibold tabular-nums">{money(s.bill.total, snapshot!.outlet.currency)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Modal>
  );
}
