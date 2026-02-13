import { useEffect, useMemo, useContext, useRef, useState, memo } from 'react';
import useECharts from './useECharts';
import { ChartSyncContext } from './ChartSyncContext';
import { tooltipStyle, axisStyle } from './chartTheme';

// Height per topic row + padding for axes/labels
const ROW_HEIGHT = 24;
const PADDING = 60;

const FrequencyChart = memo(function FrequencyChart({ data }) {
  const { containerRef, instanceRef, setOption } = useECharts();
  const { addLockedTime, subscribeLocked } = useContext(ChartSyncContext);

  // Store bin_width_sec in a ref for the click handler
  const binWidthRef = useRef(0);
  binWidthRef.current = data?.bin_width_sec || 0;

  const topicCount = data?.topics?.length || 0;
  const chartHeight = Math.max(280, topicCount * ROW_HEIGHT + PADDING);

  // Click to lock — convert pixel → bin index → time
  useEffect(() => {
    const instance = instanceRef.current;
    if (!instance) return;

    const onClick = (params) => {
      const point = [params.offsetX, params.offsetY];
      if (instance.containPixel('grid', point)) {
        const dataPoint = instance.convertFromPixel('grid', point);
        const binIdx = Math.round(dataPoint[0]);
        const bw = binWidthRef.current;
        if (bw > 0 && binIdx >= 0) {
          addLockedTime(binIdx * bw);
        }
      }
    };

    instance.getZr().on('click', onClick);
    return () => instance.getZr()?.off('click', onClick);
  }, [instanceRef, addLockedTime]);

  // Locked-time markers rendered as DOM overlays to avoid heatmap repaint.
  // convertToPixel translates bin indices to pixel x positions;
  // the grid y-extent is derived from the first/last category positions.
  const [markerLines, setMarkerLines] = useState([]);

  useEffect(() => {
    return subscribeLocked((times) => {
      const instance = instanceRef.current;
      if (!instance) return;
      const bw = binWidthRef.current;
      const numTopics = data?.topics?.length || 0;
      if (!bw || !numTopics) { setMarkerLines([]); return; }

      try {
        // Grid y-extent from first/last category centre positions
        const topCenter = instance.convertToPixel({ gridIndex: 0 }, [0, numTopics - 1]);
        const bottomCenter = instance.convertToPixel({ gridIndex: 0 }, [0, 0]);
        const cellH = numTopics > 1
          ? (bottomCenter[1] - topCenter[1]) / (numTopics - 1)
          : 20;
        const gridTop = topCenter[1] - cellH / 2;
        const gridHeight = bottomCenter[1] + cellH / 2 - gridTop;

        const lines = times.map((t) => {
          const binIdx = Math.min(
            (data?.num_bins || 1) - 1,
            Math.max(0, Math.round(t / bw)),
          );
          const px = instance.convertToPixel({ gridIndex: 0 }, [binIdx, 0]);
          return { x: px[0], top: gridTop, height: gridHeight };
        });

        setMarkerLines(lines);
      } catch {
        // Chart not yet configured — skip
        setMarkerLines([]);
      }
    });
  }, [subscribeLocked, instanceRef, data?.topics?.length, data?.num_bins]);

  const option = useMemo(() => {
    if (!data?.topics?.length) return null;

    const { topics, num_bins, bin_width_sec } = data;

    // Reverse so highest-frequency topics appear at the top of the chart
    // (ECharts category yAxis renders first item at bottom)
    const ordered = [...topics].reverse();

    const yCategories = ordered.map(
      (t) => `${t.name}   ${t.avg_frequency_hz} Hz`
    );

    // Heatmap data: [bin_idx, topic_idx, count] — only non-zero bins
    const heatmapData = [];
    let maxCount = 1;
    ordered.forEach((topic, tIdx) => {
      topic.bins.forEach((count, bIdx) => {
        if (count > 0) {
          heatmapData.push([bIdx, tIdx, count]);
          if (count > maxCount) maxCount = count;
        }
      });
    });

    // X-axis label interval: show ~8 evenly-spaced time labels
    const xLabelInterval = Math.max(1, Math.floor(num_bins / 8) - 1);

    return {
      tooltip: {
        ...tooltipStyle,
        formatter: (params) => {
          if (!params.data) return '';
          const [binIdx, topicIdx, count] = params.data;
          const topic = ordered[topicIdx];
          const tStart = (binIdx * bin_width_sec).toFixed(2);
          const tEnd = ((binIdx + 1) * bin_width_sec).toFixed(2);
          return (
            `<div style="margin-bottom:4px;color:#92adc9;font-weight:600">${topic.name}</div>` +
            `<div>Time: ${tStart}s – ${tEnd}s</div>` +
            `<div>Messages in bin: ${count}</div>` +
            `<div>Avg frequency: ${topic.avg_frequency_hz} Hz</div>`
          );
        },
      },
      grid: {
        top: 10,
        right: 20,
        bottom: 40,
        left: 10,
        containLabel: true,
      },
      xAxis: {
        type: 'category',
        data: Array.from({ length: num_bins }, (_, i) => i),
        axisLine: axisStyle.axisLine,
        axisTick: { show: false },
        axisLabel: {
          ...axisStyle.axisLabel,
          interval: xLabelInterval,
          formatter: (val) => `${(val * bin_width_sec).toFixed(1)}s`,
        },
        name: 'Time (s)',
        nameTextStyle: axisStyle.nameTextStyle,
        nameLocation: 'center',
        nameGap: 25,
      },
      yAxis: {
        type: 'category',
        data: yCategories,
        axisLine: axisStyle.axisLine,
        axisTick: { show: false },
        axisLabel: {
          ...axisStyle.axisLabel,
          fontSize: 10,
          overflow: 'truncate',
          width: 260,
        },
        splitLine: { show: false },
      },
      visualMap: {
        min: 1,
        max: maxCount,
        show: false,
        inRange: {
          color: ['#7c3aed99', '#7c3aed'],
        },
      },
      series: [
        {
          type: 'heatmap',
          data: heatmapData,
          itemStyle: { borderWidth: 0 },
          emphasis: {
            itemStyle: { borderColor: '#c4b5fd', borderWidth: 1 },
          },
        },
      ],
      animation: false,
    };
  }, [data]);

  useEffect(() => {
    if (option) setOption(option);
  }, [option, setOption]);

  const hasData = data?.topics?.length > 0;

  return (
    <div style={{ width: '100%', height: chartHeight, position: 'relative' }}>
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
      {markerLines.map((m, i) => (
        <div
          key={i}
          style={{
            position: 'absolute',
            left: m.x,
            top: m.top,
            height: m.height,
            width: 2,
            backgroundColor: '#ef4444',
            pointerEvents: 'none',
            zIndex: 10,
          }}
        />
      ))}
      {!hasData && (
        <div className="absolute inset-0 flex items-center justify-center text-slate-500 text-sm bg-[#111a22]">
          No frequency data
        </div>
      )}
    </div>
  );
});

export default FrequencyChart;
