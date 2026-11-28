export const statusLevels = {
  1: { label: 'empty', title: 'Boş', color: '#15803D' },
  2: { label: 'low', title: 'Az Dolu', color: '#65A30D' },
  3: { label: 'medium', title: 'Orta', color: '#EAB308' },
  4: { label: 'risky', title: 'Riskli', color: '#F97316' },
  5: { label: 'critical', title: 'Kritik', color: '#DC2626' },
} as const;

export type FillLevel = keyof typeof statusLevels;
export type StatusLabel = (typeof statusLevels)[FillLevel]['label'];
export const fillLevels = [1, 2, 3, 4, 5] as const satisfies readonly FillLevel[];
