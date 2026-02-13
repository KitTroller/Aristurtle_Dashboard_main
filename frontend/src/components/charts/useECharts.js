/**
 * Custom hook for ECharts lifecycle management.
 *
 * Uses useLayoutEffect so the instance is available before any useEffect
 * in the consuming component (needed for event binding).
 */

import { useRef, useLayoutEffect, useEffect, useCallback } from 'react';
import * as echarts from 'echarts';

/**
 * @param {Object}  opts
 * @param {string}  [opts.group] - echarts.connect group id for linked charts
 * @returns {{ containerRef, instanceRef, setOption }}
 */
export default function useECharts({ group } = {}) {
  const containerRef = useRef(null);
  const instanceRef = useRef(null);

  // Create instance synchronously after DOM commit
  useLayoutEffect(() => {
    if (!containerRef.current) return;

    const instance = echarts.init(containerRef.current, null, {
      renderer: 'canvas',
    });
    instanceRef.current = instance;

    if (group) {
      instance.group = group;
      echarts.connect(group);
    }

    const ro = new ResizeObserver(() => {
      // Suppress animation during resize for instant feel
      instance.resize({ animation: { duration: 0 } });
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      instance.dispose();
      instanceRef.current = null;
    };
  }, [group]);

  // Stable setter: callers pass a full option object
  const setOption = useCallback((option, notMerge = true) => {
    instanceRef.current?.setOption(option, { notMerge, lazyUpdate: true });
  }, []);

  return { containerRef, instanceRef, setOption };
}
