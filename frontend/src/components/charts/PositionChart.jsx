import { useEffect, useMemo, useContext, memo } from 'react';
import useECharts from './useECharts';
import { ChartSyncContext } from './ChartSyncContext';
import {
  tooltipStyle, axisStyle, gridStyle, legendStyle, axisPointerStyle,
} from './chartTheme';

const CHART_GROUP = 'timeseries';
const LOCKED_MARKERS_ID = 'locked-markers';

const PositionChart = memo(function PositionChart({ data }) {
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
    if (!data?.positions?.length || !data?.timestamps?.length) return null;

    const xData = data.positions.map((p, i) => [data.timestamps[i], p.x]);
    const yData = data.positions.map((p, i) => [data.timestamps[i], p.y]);

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'line', ...axisPointerStyle },
        ...tooltipStyle,
      },
      grid: gridStyle,
      xAxis: {
        type: 'value',
        name: 'Time (s)',
        ...axisStyle,
      },
      yAxis: {
        type: 'value',
        name: 'm',
        ...axisStyle,
      },
      series: [
        {
          name: 'X position',
          type: 'line',
          data: xData,
          showSymbol: false,
          lineStyle: { width: 1.5 },
          itemStyle: { color: '#ef4444' },
        },
        {
          name: 'Y position',
          type: 'line',
          data: yData,
          showSymbol: false,
          lineStyle: { width: 1.5 },
          itemStyle: { color: '#3b82f6' },
        },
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
      legend: legendStyle,
      animation: false,
    };
  }, [data]);

  useEffect(() => {
    if (option) setOption(option);
  }, [option, setOption]);

  const hasData = data?.positions?.length > 0 && data?.timestamps?.length > 0;

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative' }}>
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
      {!hasData && (
        <div className="absolute inset-0 flex items-center justify-center text-slate-500 text-sm bg-[#111a22]">
          No position data
        </div>
      )}
    </div>
  );
});

export default PositionChart;
