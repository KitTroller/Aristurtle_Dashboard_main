import { useEffect, useMemo, useContext, useRef, memo } from 'react';
import useECharts from './useECharts';
import { ChartSyncContext } from './ChartSyncContext';
import {
  VELOCITY_COLORS, tooltipStyle, axisStyle, gridStyle, legendStyle,
} from './chartTheme';

const LOCKED_DOTS_ID = 'locked-dots';

const TrajectoryChart = memo(function TrajectoryChart({ data }) {
  const { containerRef, instanceRef, setOption } = useECharts();
  const { setHoverTime, subscribe, getPositionAtTime, timeSeriesInstanceRef, addLockedTime, subscribeLocked } =
    useContext(ChartSyncContext);

  // Keep a ref to timestamps for the event handler (avoids stale closure)
  const timestampsRef = useRef(data?.timestamps);
  timestampsRef.current = data?.timestamps;

  // Broadcast hover time when user hovers a trajectory point
  useEffect(() => {
    const instance = instanceRef.current;
    if (!instance) return;

    const onMouseOver = (params) => {
      const ts = timestampsRef.current;
      if (!ts?.length) return;

      let t, dataIndex;
      if (params.seriesName === 'Path' && params.dataIndex != null) {
        dataIndex = params.dataIndex;
        t = ts[dataIndex];
      } else if (params.seriesName === 'Start') {
        dataIndex = 0;
        t = ts[0];
      } else if (params.seriesName === 'End') {
        dataIndex = ts.length - 1;
        t = ts[dataIndex];
      } else {
        return;
      }

      if (t == null) return;

      setHoverTime(t);

      // Dispatch to one time-series chart — echarts.connect propagates the rest
      const tsInst = timeSeriesInstanceRef.current;
      if (tsInst) {
        tsInst.dispatchAction({
          type: 'showTip',
          seriesIndex: 0,
          dataIndex,
        });
      }
    };

    const onGlobalOut = () => {
      setHoverTime(null);
      const tsInst = timeSeriesInstanceRef.current;
      if (tsInst) {
        tsInst.dispatchAction({ type: 'hideTip' });
      }
    };

    instance.on('mouseover', onMouseOver);
    instance.on('globalout', onGlobalOut);
    return () => {
      instance.off('mouseover', onMouseOver);
      instance.off('globalout', onGlobalOut);
    };
  }, [instanceRef, setHoverTime, timeSeriesInstanceRef]);

  // Click on a path point to lock a time marker
  useEffect(() => {
    const instance = instanceRef.current;
    if (!instance) return;

    const onClick = (params) => {
      const ts = timestampsRef.current;
      if (!ts?.length) return;

      let t;
      if (params.seriesName === 'Path' && params.dataIndex != null) {
        t = ts[params.dataIndex];
      } else if (params.seriesName === 'Start') {
        t = ts[0];
      } else if (params.seriesName === 'End') {
        t = ts[ts.length - 1];
      }

      if (t != null) addLockedTime(t);
    };

    instance.on('click', onClick);
    return () => instance.off('click', onClick);
  }, [instanceRef, addLockedTime]);

  // Receive hover time from other charts — highlight the corresponding point
  useEffect(() => {
    const unsubscribe = subscribe((t) => {
      const instance = instanceRef.current;
      if (!instance) return;

      if (t == null) {
        instance.dispatchAction({ type: 'downplay', seriesIndex: 0 });
        instance.dispatchAction({ type: 'hideTip' });
        return;
      }

      const pos = getPositionAtTime(t);
      if (!pos) return;

      instance.dispatchAction({ type: 'downplay', seriesIndex: 0 });
      instance.dispatchAction({
        type: 'highlight',
        seriesIndex: 0,
        dataIndex: pos.index,
      });
      instance.dispatchAction({
        type: 'showTip',
        seriesIndex: 0,
        dataIndex: pos.index,
      });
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
    if (!data?.positions?.length || !data?.velocities?.length) return null;

    const pts = data.positions.map((p, i) => [
      p.x,
      p.y,
      data.velocities[i]?.vx ?? 0,
    ]);

    const velocities = pts.map((p) => p[2]);
    const vMin = Math.min(...velocities);
    const vMax = Math.max(...velocities);

    const startPt = pts[0];
    const endPt = pts[pts.length - 1];

    return {
      tooltip: {
        trigger: 'item',
        ...tooltipStyle,
        formatter: (params) => {
          if (params.seriesName === 'Path') {
            const [x, y, v] = params.data;
            return `X: ${x.toFixed(2)} m<br/>Y: ${y.toFixed(2)} m<br/>Velocity: ${v.toFixed(3)} m/s`;
          }
          if (params.seriesId === LOCKED_DOTS_ID) {
            return `Locked marker<br/>X: ${params.data[0].toFixed(2)} m<br/>Y: ${params.data[1].toFixed(2)} m`;
          }
          return params.seriesName;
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
      visualMap: {
        show: false,
        dimension: 2,
        min: vMin,
        max: vMax,
        inRange: { color: VELOCITY_COLORS },
        seriesIndex: 0,
      },
      series: [
        {
          id: 'path',
          name: 'Path',
          type: 'scatter',
          data: pts,
          symbolSize: 4,
          emphasis: {
            itemStyle: { borderColor: '#fff', borderWidth: 2 },
            scale: 3,
          },
        },
        {
          id: 'start',
          name: 'Start',
          type: 'scatter',
          data: startPt ? [startPt] : [],
          symbolSize: 12,
          itemStyle: { color: '#22c55e' },
        },
        {
          id: 'end',
          name: 'End',
          type: 'scatter',
          data: endPt ? [endPt] : [],
          symbolSize: 12,
          itemStyle: { color: '#ef4444' },
        },
        // Locked time markers (initially empty, populated by subscribeLocked)
        {
          id: LOCKED_DOTS_ID,
          name: 'Markers',
          type: 'scatter',
          data: [],
          symbolSize: 12,
          itemStyle: { color: '#ef4444', borderColor: '#fff', borderWidth: 2 },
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

  const hasData = data?.positions?.length > 0;

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative' }}>
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
      {!hasData && (
        <div className="absolute inset-0 flex items-center justify-center text-slate-500 text-sm bg-[#111a22]">
          No odometry data
        </div>
      )}
    </div>
  );
});

export default TrajectoryChart;
