import type { Metadata, Viewport } from 'next';
import { Geist, Geist_Mono, Noto_Sans_Khmer } from 'next/font/google';
import { I18nProvider } from '../lib/i18n';
import { ThemeProvider } from '../lib/theme';
import './globals.css';

// The same fonts as the back office. They are built into the app, so tablets load nothing from outside.
const geist = Geist({ subsets: ['latin'], variable: '--font-geist-sans', display: 'swap' });
const geistMono = Geist_Mono({ subsets: ['latin'], variable: '--font-geist-mono', display: 'swap' });
const notoKhmer = Noto_Sans_Khmer({ subsets: ['khmer'], variable: '--font-khmer', weight: ['400', '500', '600', '700'], display: 'swap' });

const base = process.env.NEXT_PUBLIC_BASE_PATH ?? '';

export const metadata: Metadata = {
  title: 'CFMS-BMC Front Office',
  description: 'Tables, orders, kitchen queue and payments on a tablet or phone.',
  icons: { icon: `${base}/icon.svg`, apple: `${base}/icon-192.png` },
  appleWebApp: { capable: true, statusBarStyle: 'default', title: 'Front Office' },
};

export const viewport: Viewport = { width: 'device-width', initialScale: 1, viewportFit: 'cover', themeColor: '#134E4A' };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${geist.variable} ${geistMono.variable} ${notoKhmer.variable}`} suppressHydrationWarning>
      <body className="min-h-dvh bg-[var(--pos-bg)] text-zinc-950 antialiased selection:bg-brand-900 selection:text-white">
        <I18nProvider>
          <ThemeProvider>{children}</ThemeProvider>
        </I18nProvider>
      </body>
    </html>
  );
}
