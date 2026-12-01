import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';
import Pagination from './Pagination';

afterEach(cleanup);

test('moves between pages', () => {
  const onChange = vi.fn();
  render(<Pagination label="资料分页" page={2} pages={3} onChange={onChange} />);

  fireEvent.click(screen.getByRole('button', { name: '下一页' }));
  fireEvent.click(screen.getByRole('button', { name: '上一页' }));

  expect(onChange.mock.calls).toEqual([[3], [1]]);
});

test('disables navigation at both ends', () => {
  const { rerender } = render(<Pagination label="资料分页" page={1} pages={3} onChange={() => undefined} />);
  expect(screen.getByRole('button', { name: '上一页' })).toHaveProperty('disabled', true);

  rerender(<Pagination label="资料分页" page={3} pages={3} onChange={() => undefined} />);
  expect(screen.getByRole('button', { name: '下一页' })).toHaveProperty('disabled', true);
});
