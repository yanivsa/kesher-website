// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import ConflictCycle from './ConflictCycle';
afterEach(cleanup);
describe('ConflictCycle accessible exercise', () => {
  it('shows feedback only after selection and progresses through all scenarios', () => {
    render(<ConflictCycle />);
    for (let i = 0; i < 5; i++) {
      const next = screen.getByRole('button', { name: i === 4 ? 'סיום התרגול' : 'לתרחיש הבא' }) as HTMLButtonElement;
      expect(next.disabled).toBe(true);
      fireEvent.click(screen.getAllByRole('radio')[0]);
      expect(screen.getByText('ניסוח אפשרי:')).toBeTruthy();
      expect(next.disabled).toBe(false);
      fireEvent.click(next);
    }
    expect(screen.getByRole('heading', { name: 'סיימתם את התרגול' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'התחלה מחדש' }));
    expect(screen.getAllByRole('radio')).toHaveLength(3);
  });
});
