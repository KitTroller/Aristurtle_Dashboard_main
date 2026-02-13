import { useEffect, useMemo, useContext, memo } from 'react';
import useECharts from './useECharts';
import { ChartSyncContext } from './ChartSyncContext';
import { CONE_COLORS, tooltipStyle, axisStyle, gridStyle, legendStyle } from './chartTheme';

const VEHICLE_SERIES_ID = 'vehicle';
const LOCKED_DOTS_ID = 'locked-dots';

const ConeMapChart = memo(function ConeMapChart({ data }) {
  const { containerRef, instanceRef, setOption } = useECharts();
  const { subscribe, getPositionAtTime, subscribeLocked } = useContext(ChartSyncContext);

  // Receive hover time — show vehicle position dot
  useEffect(() => {
    const unsubscribe = subscribe((t) => {
      const instance = instanceRef.current;
      if (!instance) return;

      if (t == null) {
        // Hide vehicle dot via merge update
        instance.setOption(
          { series: [{ id: VEHICLE_SERIES_ID, data: [] }] },
          { notMerge: false, lazyUpdate: true },
        );
        return;
      }

      const pos = getPositionAtTime(t);
      if (!pos) return;

      instance.setOption(
        {
          series: [
            {
              id: VEHICLE_SERIES_ID,
              data: [[pos.x, pos.y]],
            },
          ],
        },
        { notMerge: false, lazyUpdate: true },
      );
    });
    return unsubscribe;
  }, [subscribe, getPositionAtTime, instanceRef]);

  // Receive locked times → show red dots at locked positions
  useEffect(() => {
    return subscribeLocked((times) => {
      const instance = instanceRef.current;
      if (!instance) return;

      const positions = times
        .map((t) => getPositionAtTime(t))
        .filter(Boolean)
        .map((p) => [p.x, p.y]);

      instance.setOption(
        {
          series: [{
            id: LOCKED_DOTS_ID,
            data: positions,
          }],
        },
        { notMerge: false, lazyUpdate: true },
      );
    });
  }, [subscribeLocked, getPositionAtTime, instanceRef]);

  // Build option
  const option = useMemo(() => {
    if (!data?.points?.length) return null;

    // Group points by color
    const groups = {};
    for (const pt of data.points) {
      const c = pt.color || 'unknown';
      if (!groups[c]) groups[c] = [];
      groups[c].push([pt.x, pt.y]);
    }

    const coneSeries = Object.entries(groups).map(([colorName, pts]) => ({
      name: colorName,
      type: 'scatter',
      data: pts,
      symbolSize: 8,
      itemStyle: { color: CONE_COLORS[colorName] || '#6b7280' },
    }));

    return {
      tooltip: {
        trigger: 'item',
        ...tooltipStyle,
        formatter: (params) => {
          if (params.seriesId === VEHICLE_SERIES_ID) {
            return `Vehicle<br/>X: ${params.data[0].toFixed(2)} m<br/>Y: ${params.data[1].toFixed(2)} m`;
          }
          if (params.seriesId === LOCKED_DOTS_ID) {
            return `Locked marker<br/>X: ${params.data[0].toFixed(2)} m<br/>Y: ${params.data[1].toFixed(2)} m`;
          }
          return `${params.seriesName}<br/>X: ${params.data[0].toFixed(2)} m<br/>Y: ${params.data[1].toFixed(2)} m`;
        },
      },
      grid: gridStyle,
      xAxis: {
        type: 'value',
        name: 'X (m)',
        ...axisStyle,
      },
      yAxis: {
        type: 'value',
        name: 'Y (m)',
        ...axisStyle,
      },
      series: [
        ...coneSeries,
        // Vehicle position indicator (initially empty, populated by hover sync)
        {
          id: VEHICLE_SERIES_ID,
          name: 'Vehicle',
          type: 'effectScatter',
          data: [],
          symbolSize: 14,
          itemStyle: { color: '#ffffff', borderColor: '#137fec', borderWidth: 2 },
          rippleEffect: { brushType: 'stroke', scale: 3 },
          zlevel: 1,
        },
        // Locked time markers (initially empty, populated by subscribeLocked)
        {
          id: LOCKED_DOTS_ID,
          name: 'Markers',
          type: 'effectScatter',
          data: [],
          symbolSize: 14,
          itemStyle: { color: '#ef4444', borderColor: '#fff', borderWidth: 2 },
          rippleEffect: { brushType: 'stroke', scale: 3 },
          zlevel: 1,
        },
      ],
      legend: legendStyle,
      animation: false,
    };
  }, [data]);

  useEffect(() => {
    if (option) setOption(option);
  }, [option, setOption]);

  const hasData = data?.points?.length > 0;

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative' }}>
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
      {!hasData && (
        <div className="absolute inset-0 flex items-center justify-center text-slate-500 text-sm bg-[#111a22]">
          No map data
        </div>
      )}
    </div>
  );
});

export default ConeMapChart;
