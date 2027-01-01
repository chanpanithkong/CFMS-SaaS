'use client';

import { CloudUpload, RefreshCw, WifiOff } from 'lucide-react';
import { money } from '../../lib/currency';
import { useI18n } from '../../lib/i18n';
import { limitsLeft, tryNow, useDesk, type Stop } from '../../lib/offline/desk';
import { useSession } from '../../lib/session';
import { Button, Notice } from '../ui/kit';

export const STOPS: Record<Stop, string> = {
  time: 'The time for selling without internet is over. Connect this tablet to go on.',
  cash: 'The cash limit for selling without internet is reached. Connect this tablet to go on.',
  receipts: 'All reserved receipt numbers are used. Connect this tablet to go on.',
};

/** "7 h 40 min" */
export function useDuration() {
  const { t } = useI18n();
  return (ms: number) => {
    const minutes = Math.floor(ms / 60_000);
    return minutes >= 60 ? t('{hours} h {minutes} min', { hours: Math.floor(minutes / 60), minutes: minutes % 60 }) : t('{minutes} min', { minutes });
  };
}

/** In the drawer window: what this tablet may do if the internet goes, and what still has to go up. */
export function OfflineStatus() {
  const { t, pick } = useI18n();
  const { me } = useSession();
  const { held, snapshot, waiting, uploading, problem } = useDesk();
  const duration = useDuration();
  // Most outlets do not use it: nothing to show then
  const quiet = !problem || ['OFFLINE_NOT_ENABLED', 'FEATURE_NOT_IN_PLAN', 'PERMISSION_DENIED', 'NOT_SECURE', 'SHIFT_NOT_OPEN'].includes(problem.code);
  if (!held && !waiting && quiet) return null;
  const left = held && limitsLeft(held);
  return (
    <section aria-label={t('Selling without internet')} className="rounded-xl border border-zinc-200 p-3.5 space-y-2 text-sm">
      <p className="font-semibold flex items-center gap-2">
        <WifiOff className="w-4 h-4" /> {t('Selling without internet')}
      </p>
      {held && left && snapshot && (
        <p className="text-zinc-600">
          {left.stop
            ? t(STOPS[left.stop])
            : held.limits.user === me?.user.id
              ? t('This tablet is ready: {time}, {amount} in cash and {count} receipts.', { time: duration(left.ms), amount: money(left.cash, snapshot.outlet.currency), count: left.receipts })
              : t('Only {name} can sell without internet on this tablet now.', { name: pick(held.cashier) })}
        </p>
      )}
      {waiting > 0 && (
        <p className="font-semibold text-amber-800 flex items-center gap-2">
          <CloudUpload className="w-4 h-4" /> {t(uploading ? 'Uploading {count} receipts' : '{count} receipts wait to be uploaded', { count: waiting })}
        </p>
      )}
      {!quiet && (
        <Notice tone={waiting ? 'bad' : 'warn'}>
          <p>{t(problem!.code === 'LEASE_HELD_BY_OTHER_TABLET' ? 'Another tablet is set up to sell without internet on this register.' : waiting ? 'The upload did not go through. Keep this tablet and call a supervisor.' : 'This tablet cannot be set up to sell without internet.')}</p>
          <p className="mt-0.5 font-mono text-xs">{problem!.code}</p>
        </Notice>
      )}
      {(waiting > 0 || !quiet) && (
        <Button tone="outline" busy={uploading} onClick={tryNow}>
          <RefreshCw className="w-4 h-4" /> {t('Try again')}
        </Button>
      )}
    </section>
  );
}
