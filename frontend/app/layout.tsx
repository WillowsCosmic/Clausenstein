import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Contract Compiler",
  description: "Contract Linter - Not Legal Advice",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="font-serif">
      <body className="bg-gray-900 text-gray-100 min-h-screen">
        {children}
      </body>
    </html>
  );
}