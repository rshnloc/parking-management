import type { SlotStatus, SlotType, VehicleCategory } from '../types/parking';

export function formatCurrency(amount: number, currency = 'USD'): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

export function formatDuration(minutes: number): string {
  if (minutes < 60) return `${minutes}m`;
  const hrs = Math.floor(minutes / 60);
  const mins = minutes % 60;
  return mins > 0 ? `${hrs}h ${mins}m` : `${hrs}h`;
}

export function formatTimeAgo(isoString: string | null | undefined): string {
  if (!isoString) return '—';
  const date = new Date(isoString);
  const diffSec = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ${diffMin % 60}m ago`;
  return `${Math.floor(diffHr / 24)}d ago`;
}

export function formatClockTime(isoString: string | null | undefined): string {
  if (!isoString) return '—';
  return new Date(isoString).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function formatShortDateTime(isoString: string | null | undefined): string {
  if (!isoString) return '—';
  return new Date(isoString).toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export const SLOT_STATUS_LABELS: Record<SlotStatus, string> = {
  AVAILABLE: 'Available',
  OCCUPIED: 'Occupied',
  RESERVED: 'Reserved',
  MAINTENANCE: 'Maintenance',
  FAULT: 'Sensor Fault',
};

export const SLOT_TYPE_SHORT: Record<SlotType, string> = {
  COMPACT: 'CMP',
  STANDARD: 'STD',
  LARGE: 'LRG',
  EV_CHARGING: 'EV',
  ACCESSIBLE: 'ACC',
  MOTORCYCLE: '2W',
};

export const VEHICLE_LABELS: Record<VehicleCategory, string> = {
  MOTORCYCLE: 'Motorcycle',
  COMPACT: 'Compact',
  SEDAN: 'Sedan',
  SUV: 'SUV / Crossover',
  VAN: 'Utility Van',
  EV: 'Electric (EV)',
  ACCESSIBLE: 'Accessible',
};

/**
 * Generates a deterministic 9x9 binary barcode matrix for synthetic ticket receipts.
 */
export function buildTicketMatrix(seedText: string): boolean[][] {
  let hash = 2166136261;
  for (let i = 0; i < seedText.length; i += 1) {
    hash ^= seedText.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  const size = 9;
  const grid: boolean[][] = [];
  for (let r = 0; r < size; r += 1) {
    const row: boolean[] = [];
    for (let c = 0; c < size; c += 1) {
      // Corner finder markers
      const isCorner =
        (r < 3 && c < 3) || (r < 3 && c >= size - 3) || (r >= size - 3 && c < 3);
      if (isCorner) {
        const localR = r < 3 ? r : r - (size - 3);
        const localC = c < 3 ? c : c - (size - 3);
        row.push(localR === 0 || localR === 2 || localC === 0 || localC === 2 || (localR === 1 && localC === 1));
      } else {
        hash ^= (r * 31 + c * 17) & 0xff;
        hash = Math.imul(hash, 16777619);
        row.push((hash & 1) === 1);
      }
    }
    grid.push(row);
  }
  return grid;
}
