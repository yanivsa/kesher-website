import { describe, expect, it } from 'vitest';
import { CONTACT_SERVICE_OPTIONS, resolveContactService } from '../src/lib/contactServices';

describe('contact service selection', () => {
  it('supports lecture and workshop inquiries as a first-class service', () => {
    expect(CONTACT_SERVICE_OPTIONS).toContainEqual({
      value: 'lectures',
      label: 'הזמנת הרצאה או סדנה',
    });
    expect(resolveContactService('lectures')).toBe('lectures');
  });

  it('supports mediation as a first-class contact service option', () => {
    expect(CONTACT_SERVICE_OPTIONS).toContainEqual({
      value: 'mediation',
      label: 'גישור',
    });
    expect(resolveContactService('mediation')).toBe('mediation');
  });

  it('falls back to a neutral general option for unknown or missing service values', () => {
    expect(resolveContactService('unknown')).toBe('general');
    expect(resolveContactService(null)).toBe('general');
  });
});
