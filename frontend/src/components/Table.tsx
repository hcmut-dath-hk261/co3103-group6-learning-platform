import React from 'react';
import styles from './Table.module.css';

export interface TableProps<T = Record<string, unknown>> {
  columns: Array<{
    key: keyof T;
    label: string;
    render?: (value: unknown, row: T) => React.ReactNode;
  }>;
  data: T[];
  onRowClick?: (row: T) => void;
  loading?: boolean;
  emptyMessage?: string;
  pagination?: {
    currentPage: number;
    totalPages: number;
    onPageChange: (page: number) => void;
  };
}

function Table<T extends Record<string, unknown>>({
  columns,
  data,
  onRowClick,
  loading = false,
  emptyMessage = 'No data available',
  pagination,
}: TableProps<T>) {
  if (loading) {
    return <div className={styles.skeleton} aria-label="Loading table data">Loading...</div>;
  }

  if (data.length === 0) {
    return <p className={styles.empty} aria-label="Empty table">{emptyMessage}</p>;
  }

  const renderCell = (row: T, column: (typeof columns)[0]) => {
    const value = row[column.key];
    if (column.render) {
      return column.render(value, row);
    }
    return String(value ?? '');
  };

  return (
    <div className={styles.wrapper}>
      <table className={styles.table} role="table">
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={String(col.key)} className={styles.header} scope="col">
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((row, rowIndex) => (
            <tr
              key={rowIndex}
              className={onRowClick ? styles.clickableRow : ''}
              onClick={() => onRowClick?.(row)}
              tabIndex={onRowClick ? 0 : undefined}
              onKeyDown={(e) => {
                if (onRowClick && (e.key === 'Enter' || e.key === ' ')) {
                  e.preventDefault();
                  onRowClick(row);
                }
              }}
              role={onRowClick ? 'row' : undefined}
            >
              {columns.map((col) => (
                <td key={String(col.key)} className={styles.cell}>
                  {renderCell(row, col)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>

      {pagination && (
        <nav className={styles.pagination} aria-label="Table pagination">
          <button
            className={styles.pageButton}
            onClick={() => pagination.onPageChange(pagination.currentPage - 1)}
            disabled={pagination.currentPage <= 1}
            aria-label="Previous page"
          >
            ←
          </button>
          {Array.from({ length: pagination.totalPages }, (_, i) => i + 1).map((page) => (
            <button
              key={page}
              className={`${styles.pageButton} ${page === pagination.currentPage ? styles.active : ''}`}
              onClick={() => pagination.onPageChange(page)}
              aria-label={`Page ${page}`}
              aria-current={page === pagination.currentPage ? 'page' : undefined}
            >
              {page}
            </button>
          ))}
          <button
            className={styles.pageButton}
            onClick={() => pagination.onPageChange(pagination.currentPage + 1)}
            disabled={pagination.currentPage >= pagination.totalPages}
            aria-label="Next page"
          >
            →
          </button>
        </nav>
      )}
    </div>
  );
}

export default Table;