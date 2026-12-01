type Props = { label: string; page: number; pages: number; onChange: (page: number) => void };

export default function Pagination({ label, page, pages, onChange }: Props) {
  return (
    <nav className="pagination" aria-label={label}>
      <button className="secondary" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        上一页
      </button>
      <span>
        第 {page} / {pages} 页
      </span>
      <button className="secondary" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        下一页
      </button>
    </nav>
  );
}
