import { useEffect, useMemo, useContext, memo } from 'react';
import useECharts from './useECharts';
import { ChartSyncContext } from './ChartSyncContext';
import {
  SERIES_COLORS, tooltipStyle, axisStyle, gridStyle, legendStyle, axisPointerStyle,
  nearestValue,
} from './chartTheme';

const CHART_GROUP = 'timeseries';
const LOCKED_MARKERS_ID = 'locked-markers';

const VelocityChart = memo(function VelocityChart({ data, velocityControl }) {
  const { containerRef, instanceRef, setOption } = useECharts({ group: CHART_GROUP });
  const { setHoverTime, timeSeriesInstanceRef, addLockedTime, subscribeLocked } =
    useContext(ChartSyncContext);

  // Register as a time-series instance for spatial→timeseries dispatch
  useEffect(() => {
    const inst = instanceRef.current;
    if (inst) timeSeriesInstanceRef.current = inst;
  }, [instanceRef, timeSeriesInstanceRef]);

  // Sync events (hover)
  useEffect(() => {
    const instance = instanceRef.current;
    if (!instance) return;

    const onAxisPointer = (params) => {
      const val = params.axesInfo?.[0]?.value;
      if (val != null) setHoverTime(val);
    };
    const onGlobalOut = () => setHoverTime(null);

    instance.on('updateAxisPointer', onAxisPointer);
    instance.on('globalout', onGlobalOut);
    return () => {
      instance.off('updateAxisPointer', onAxisPointer);
      instance.off('globalout', onGlobalOut);
    };
  }, [instanceRef, setHoverTime]);

  // Click to lock a time marker
  useEffect(() => {
    const instance = instanceRef.current;
    if (!instance) return;

    const onClick = (params) => {
      const point = [params.offsetX, params.offsetY];
      if (instance.containPixel('grid', point)) {
        const dataPoint = instance.convertFromPixel('grid', point);
        if (dataPoint?.[0] != null) addLockedTime(dataPoint[0]);
      }
    };

    instance.getZr().on('click', onClick);
    return () => instance.getZr()?.off('click', onClick);
  }, [instanceRef, addLockedTime]);

  // Receive locked times → red vertical markLines on dedicated series
  useEffect(() => {
    return subscribeLocked((times) => {
      const instance = instanceRef.current;
      if (!instance) return;

      instance.setOption(
        {
          series: [{
            id: LOCKED_MARKERS_ID,
            markLine: {
              silent: true,
              symbol: 'none',
              data: times.map((t) => ({
                xAxis: t,
                lineStyle: { color: '#ef4444', width: 1.5 },
                label: { show: false },
              })),
              lineStyle: { color: '#ef4444', width: 1.5 },
              label: { show: false },
            },
          }],
        },
        { notMerge: false, lazyUpdate: true },
      );
    });
  }, [subscribeLocked, instanceRef]);

  // Build option
  const option = useMemo(() => {
    if (!data?.velocities?.length) return null;

    const meanVx = data.stats?.mean_velocity ?? 0;

    const desired = velocityControl?.desired || [];
    const desiredPairs = desired.map((d) => [d.t, d.v]);
    const hasDesired = desiredPairs.length > 0;

    const actualData = data.velocities.map((v) => [v.t, v.vx]);
    const desiredData = hasDesired
      ? data.velocities.map((v) => [v.t, nearestValue(desiredPairs, v.t)])
      : [];

    const series = [
      {
        name: 'Actual',
        type: 'line',
        data: actualData,
        showSymbol: false,
        lineStyle: { width: 1.5 },
        itemStyle: { color: SERIES_COLORS[0] },
        markLine: {
          silent: true,
          symbol: 'none',
          data: [{ yAxis: meanVx }],
          label: {
            formatter: `Mean: ${meanVx.toFixed(2)} m/s`,
            color: '#ef4444',
            fontSize: 11,
            position: 'end',
          },
          lineStyle: { color: '#ef4444', type: 'dashed' },
        },
      },
    ];

    if (hasDesired) {
      series.push({
        name: 'Desired',
        type: 'line',
        data: desiredData,
        showSymbol: false,
        lineStyle: { width: 1.5, type: 'dashed' },
        itemStyle: { color: SERIES_COLORS[2] },
      });
    }

    // Invisible series for locked-time markLines (avoids touching data series)
    series.push({
      id: LOCKED_MARKERS_ID,
      type: 'line',
      data: [],
      showSymbol: false,
      lineStyle: { width: 0 },
      silent: true,
    });

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'line', ...axisPointerStyle },
        ...tooltipStyle,
        formatter: (params) => {
          if (!Array.isArray(params) || !params.length) return '';
          let html = `<div style="margin-bottom:4px;color:#92adc9">Time: ${Number(params[0].axisValue).toFixed(2)}s</div>`;
          params.forEach((p) => {
            const val = p.value?.[1];
            html += `<div>${p.marker} ${p.seriesName}: ${val != null ? val.toFixed(3) : '-'} m/s</div>`;
          });
          return html;
        },
      },
      grid: { ...gridStyle, right: 120 },
      xAxis: {
        type: 'value',
        name: 'Time (s)',
        ...axisStyle,
      },
      yAxis: {
        type: 'value',
        name: 'm/s',
        ...axisStyle,
      },
      series,
      legend: legendStyle,
      animation: false,
    };
  }, [data, velocityControl]);

  useEffect(() => {
    if (option) setOption(option);
  }, [option, setOption]);

  const hasData = data?.velocities?.length > 0;

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative' }}>
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
      {!hasData && (
        <div className="absolute inset-0 flex items-center justify-center text-slate-500 text-sm bg-[#111a22]">
          No velocity data
        </div>
      )}
    </div>
  );
});

export default VelocityChart;
