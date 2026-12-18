import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "NexaDesk — AI Service Operations",
  description: "Human-in-the-loop enterprise service desk powered by LangGraph",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
