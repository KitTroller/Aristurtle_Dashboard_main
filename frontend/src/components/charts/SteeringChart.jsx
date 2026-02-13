import { useEffect, useMemo, useContext, memo } from 'react';
import useECharts from './useECharts';
import { ChartSyncContext } from './ChartSyncContext';
import {
  SERIES_COLORS, tooltipStyle, axisStyle, gridStyle, legendStyle, axisPointerStyle,
  nearestValue,
} from './chartTheme';

const CHART_GROUP = 'timeseries';
const LOCKED_MARKERS_ID = 'locked-markers';

const SteeringChart = memo(function SteeringChart({ data }) {
  const { containerRef, instanceRef, setOption } = useECharts({ group: CHART_GROUP });
  const { setHoverTime, addLockedTime, subscribeLocked } = useContext(ChartSyncContext);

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

  // Click to lock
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

  // Receive locked times → red vertical markLines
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
              data: times.map((t) => ({ xAxis: t })),
              lineStyle: { color: '#ef4444', width: 1.5 },
              label: { show: false },
            },
          }],
        },
        { notMerge: false, lazyUpdate: true },
      );
    });
  }, [subscribeLocked, instanceRef]);

  const option = useMemo(() => {
    const actual = data?.actual || [];
    const desired = data?.desired || [];
    const allSeries = [
      ...actual.map((s) => ({ ...s, group: 'actual' })),
      ...desired.map((s) => ({ ...s, group: 'desired' })),
    ];

    if (!allSeries.length) return null;

    // Use the longest series' timestamps as the common time base
    let baseSeries = allSeries[0];
    for (const s of allSeries) {
      if (s.data.length > baseSeries.data.length) baseSeries = s;
    }
    const baseTimestamps = baseSeries.data.map((d) => d.t);

    // Pre-sort each series' data for binary-search lookup
    const lookups = allSeries.map((s) => s.data.map((d) => [d.t, d.v]));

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
            html += `<div>${p.marker} ${p.seriesName}: ${val != null ? val.toFixed(4) : '-'}</div>`;
          });
          return html;
        },
      },
      grid: gridStyle,
      xAxis: {
        type: 'value',
        name: 'Time (s)',
        ...axisStyle,
      },
      yAxis: {
        type: 'value',
        ...axisStyle,
      },
      series: [
        ...allSeries.map((s, idx) => ({
          name: s.field,
          type: 'line',
          // Align every series onto the common timestamps
          data: s === baseSeries
            ? baseTimestamps.map((t, i) => [t, s.data[i].v])
            : baseTimestamps.map((t) => [t, nearestValue(lookups[idx], t)]),
          showSymbol: false,
          lineStyle: {
            width: 1.5,
            type: s.group === 'desired' ? 'dashed' : 'solid',
          },
          itemStyle: { color: SERIES_COLORS[idx % SERIES_COLORS.length] },
        })),
        // Invisible series for locked-time markLines (avoids touching data series)
        {
          id: LOCKED_MARKERS_ID,
          type: 'line',
          data: [],
          showSymbol: false,
          lineStyle: { width: 0 },
          silent: true,
        },
      ],
      legend: {
        ...legendStyle,
        type: 'scroll',
        textStyle: { ...legendStyle.textStyle, fontSize: 10 },
      },
      animation: false,
    };
  }, [data]);

  useEffect(() => {
    if (option) setOption(option);
  }, [option, setOption]);

  const hasData = (data?.actual?.length || 0) + (data?.desired?.length || 0) > 0;

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative' }}>
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
      {!hasData && (
        <div className="absolute inset-0 flex items-center justify-center text-slate-500 text-sm bg-[#111a22]">
          No steering data
        </div>
      )}
    </div>
  );
});

export default SteeringChart;
