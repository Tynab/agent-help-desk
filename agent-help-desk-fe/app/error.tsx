"use client";

import { RefreshCw, TriangleAlert } from "lucide-react";

/** Last-resort screen for an unexpected rendering error, so the user is never left with a blank page. */
export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="session-loading session-error" role="alert">
      <TriangleAlert size={26} aria-hidden="true" />
      <div>
        <strong>Đã có lỗi không mong muốn.</strong>
        <p>Bạn có thể thử tải lại phần này. Nếu lỗi lặp lại, hãy tải lại trang.</p>
        <div className="session-actions">
          <button type="button" onClick={reset}><RefreshCw size={15} aria-hidden="true" /> Thử lại</button>
        </div>
      </div>
    </main>
  );
}
