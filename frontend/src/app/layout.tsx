import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "InferFlow AI Dashboard",
  description: "Hybrid Token-Efficient Routing Agent & Safety Shield",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable}`}
    >
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html: `
              (function() {
                function createMockStorage() {
                  var store = {};
                  return {
                    getItem: function(key) { return store[key] || null; },
                    setItem: function(key, value) { store[key] = String(value); },
                    removeItem: function(key) { delete store[key]; },
                    clear: function() { store = {}; },
                    key: function(index) { return Object.keys(store)[index] || null; },
                    get length() { return Object.keys(store).length; }
                  };
                }
                try {
                  var test = window.sessionStorage;
                } catch (e) {
                  Object.defineProperty(window, 'sessionStorage', {
                    value: createMockStorage(),
                    configurable: true,
                    writable: true
                  });
                }
                try {
                  var test = window.localStorage;
                } catch (e) {
                  Object.defineProperty(window, 'localStorage', {
                    value: createMockStorage(),
                    configurable: true,
                    writable: true
                  });
                }
              })();
            `
          }}
        />
      </head>
      <body>{children}</body>
    </html>
  );
}
