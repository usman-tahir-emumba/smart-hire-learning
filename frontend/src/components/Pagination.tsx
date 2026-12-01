import type { Page } from "../api/types";

export function Pagination({ page, onOffsetChange }: { page: Page<unknown>; onOffsetChange: (offset: number) => void }) {
  const firstShown = page.total === 0 ? 0 : page.offset + 1;
  const lastShown = Math.min(page.offset + page.items.length, page.total);
  return (
    <div className="pagination">
      <button className="secondary" disabled={page.offset === 0} onClick={() => onOffsetChange(Math.max(0, page.offset - page.limit))}>
        ← Previous
      </button>
      <span className="muted">
        {firstShown}–{lastShown} of {page.total}
      </span>
      <button className="secondary" disabled={page.offset + page.limit >= page.total} onClick={() => onOffsetChange(page.offset + page.limit)}>
        Next →
      </button>
    </div>
  );
}
