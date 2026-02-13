/**
 * Cross-chart synchronisation context.
 *
 * Uses a pub/sub pattern (ref + subscriber set) so that hover-time updates
 * are delivered directly to chart instances without triggering React
 * re-renders on every mouse-move.
 *
 * Also manages "locked" time markers: persistent red markers placed by
 * clicking on any chart, visible across all charts simultaneously.
 */

import { createContext, useRef, useCallback, useMemo, useState } from 'react';

export const ChartSyncContext = createContext({
  /** Subscribe to hoverTime changes. Returns unsubscribe fn. */
  subscribe: (/** @type {(t: number|null) => void} */ _cb) => () => {},
  /** Set the current hover time (seconds, relative). */
  setHoverTime: (/** @type {number|null} */ _t) => {},
  /** Ref holding the latest hover time (for synchronous reads). */
  hoverTimeRef: { current: null },
  /** Map a time value to the closest odom position. */
  getPositionAtTime: (/** @type {number} */ _t) => null,
  /**
   * Ref to any one time-series ECharts instance.
   * Spatial charts use this to dispatch showTip when they originate sync.
   */
  timeSeriesInstanceRef: { current: null },
  /** Subscribe to locked-time changes. Returns unsubscribe fn. */
  subscribeLocked: (/** @type {(times: number[]) => void} */ _cb) => () => {},
  /** Add a persistent time marker. */
  addLockedTime: (/** @type {number} */ _t) => {},
  /** Remove all locked time markers. */
  clearLockedTimes: () => {},
  /** Number of locked markers (for UI, e.g. clear button). */
  lockedTimesCount: 0,
});

/**
 * Binary search for the index whose value is closest to `target`.
 * `arr` must be sorted ascending.
 */
function closestIndex(arr, target) {
  let lo = 0;
  let hi = arr.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (arr[mid] < target) lo = mid + 1;
    else hi = mid;
  }
  if (lo > 0 && Math.abs(arr[lo - 1] - target) < Math.abs(arr[lo] - target)) {
    return lo - 1;
  }
  return lo;
}

/**
 * Wrap the chart grid with this provider.
 *
 * @param {{ odomData: object|null, children: React.ReactNode }} props
 *   odomData – the response from /api/rosbag/{id}/analysis/odom
 */
export function ChartSyncProvider({ odomData, children }) {
  const hoverTimeRef = useRef(null);
  const subscribersRef = useRef(new Set());
  const timeSeriesInstanceRef = useRef(null);

  // --- Hover pub/sub (existing) ---

  const subscribe = useCallback((cb) => {
    subscribersRef.current.add(cb);
    return () => subscribersRef.current.delete(cb);
  }, []);

  const setHoverTime = useCallback((t) => {
    hoverTimeRef.current = t;
    subscribersRef.current.forEach((cb) => cb(t));
  }, []);

  const getPositionAtTime = useCallback(
    (t) => {
      const ts = odomData?.timestamps;
      const pos = odomData?.positions;
      if (!ts?.length || !pos?.length) return null;

      const idx = closestIndex(ts, t);
      return { x: pos[idx].x, y: pos[idx].y, index: idx };
    },
    [odomData],
  );

  // --- Locked times pub/sub ---

  const lockedTimesRef = useRef([]);
  const lockedSubscribersRef = useRef(new Set());
  const [lockedTimesCount, setLockedTimesCount] = useState(0);

  const subscribeLocked = useCallback((cb) => {
    lockedSubscribersRef.current.add(cb);
    // Immediately notify with current state so late subscribers render existing markers
    if (lockedTimesRef.current.length > 0) cb(lockedTimesRef.current);
    return () => lockedSubscribersRef.current.delete(cb);
  }, []);

  const addLockedTime = useCallback((t) => {
    lockedTimesRef.current = [...lockedTimesRef.current, t];
    setLockedTimesCount(lockedTimesRef.current.length);
    lockedSubscribersRef.current.forEach((cb) => cb(lockedTimesRef.current));
  }, []);

  const clearLockedTimes = useCallback(() => {
    lockedTimesRef.current = [];
    setLockedTimesCount(0);
    lockedSubscribersRef.current.forEach((cb) => cb([]));
  }, []);

  const value = useMemo(
    () => ({
      subscribe,
      setHoverTime,
      hoverTimeRef,
      getPositionAtTime,
      timeSeriesInstanceRef,
      subscribeLocked,
      addLockedTime,
      clearLockedTimes,
      lockedTimesCount,
    }),
    [subscribe, setHoverTime, getPositionAtTime, subscribeLocked, addLockedTime, clearLockedTimes, lockedTimesCount],
  );

  return (
    <ChartSyncContext.Provider value={value}>
      {children}
    </ChartSyncContext.Provider>
  );
}
