# TODO: Frontend Chart Performance & Cross-Chart Synchronization

## TL;DR

Overhaul the frontend charting system to (1) achieve real-time rendering performance during resize and rosbag switching, and (2) add synchronized crosshairs/cursors across all 5 charts so temporal data feels connected.

## Requirements

> "The frontend charts are too slow, and I think they're slowing down the entire website. When the browser's size changes, when the user changes from rosbag to rosbag, it has to feel like real time."

> "I want all the charts to feel like they're connected, meaning that when I hover on top of a chart, lets say the velocity profile one, and I hover on top of a point in time, a vertical line appears that should show all the values of the chart (the desired and actual velocity values). I want this logic to simultaneously apply to all charts, meaning that when I hover on top of that point in the velocity profile chart, the vertical line also appears in the steering control chart and the trajectory chart (as a crosshair on the specific point at that time, also in the Cone Map as well and Position vs time), and vice versa."

## Facts (Current State Analysis)

### Current Stack
- **Library**: Recharts v3.7.0 (SVG-based rendering)
- **Charts**: 5 charts, all using `ResponsiveContainer` for resize
- **Data scale**: Backend downsamples to max ~2000 points per dataset

### Chart Inventory

| Chart | Type | Component | Recharts Type | Data Source | Optimized? |
|-------|------|-----------|---------------|-------------|------------|
| Trajectory | Spatial (X,Y) | `TrajectoryChart.jsx` | ScatterChart | `/odom` | Partial (`useMemo`) |
| Cone Map | Spatial (X,Y) | `ConeMapChart.jsx` | ScatterChart | `/map` | Partial (`useMemo`) |
| Velocity Profile | Time-series | `VelocityChart.jsx` | LineChart | `/odom` + `/velocity_control` | None |
| Position vs Time | Time-series | `PositionChart.jsx` | LineChart | `/odom` | None |
| Steering Control | Time-series | `SteeringChart.jsx` | LineChart | `/steering_control` | None |

### Performance Bottlenecks (Evidence)

1. **SVG DOM overhead**: All 5 charts render SVG. With ~2000 points × 5 charts = ~10,000 SVG elements in the DOM simultaneously. SVG re-layout is triggered on every browser resize.
   - `TrajectoryChart.jsx:64-67`: Renders a `<Cell>` SVG element for each of ~2000 points
   - `ConeMapChart.jsx:62-64`: Same pattern for cone map points
   - Line charts render SVG `<path>` elements which are lighter, but still SVG

2. **No memoization**: 3 of 5 chart components (`VelocityChart`, `PositionChart`, `SteeringChart`) have zero `useMemo`, `useCallback`, or `React.memo`. Every parent re-render cascades through.
   - `PositionChart.jsx:12-16`: Creates new `chartData` array on every render
   - `SteeringChart.jsx:16-19`: Rebuilds `allSeries` array on every render
   - `VelocityChart.jsx:11-12`: Recalculates on every render

3. **ResponsiveContainer**: Recharts' `ResponsiveContainer` uses a `ResizeObserver` that triggers full SVG re-render on each resize frame. With 5 charts, this is 5 full SVG re-layouts per resize frame.

4. **No request cancellation**: `DataAnalysisPanel.jsx:79-107` - `useAnalysisData` hook has no `AbortController`. Rapid rosbag switching can cause race conditions.

### Cross-Chart Sync (Current: None)

- **Zero shared state** between charts
- Each chart has its own independent Recharts `Tooltip`
- No mechanism to propagate hover position from one chart to another

### Data Structure Analysis (Critical for Sync Design)

**Odom endpoint** (`analysis.py:53-114`) returns aligned arrays:
```
positions[i], velocities[i], timestamps[i], orientations[i]
```
All share the same index → we can map `time T → position (x(T), y(T))`.

**Time-series charts** (Velocity, Position, Steering) all have a `t` (time) axis.

**Spatial charts** (Trajectory, ConeMap):
- Trajectory: positions from odom → **has matching timestamps** (same indices)
- ConeMap: static cone positions → **NO timestamps**, no temporal relationship

**This means:**
- Syncing time-series charts via a shared `hoverTime` is straightforward
- Syncing spatial charts requires mapping `hoverTime → position via odom data`
- ConeMap can show the vehicle position at `hoverTime` overlaid on the cone map (vehicle position dot)

## User-Made Decisions

1. Charts must feel real-time during resize and rosbag switching
2. All charts must be visually connected via synchronized crosshairs
3. Backend communication speed is not the issue (confirmed by user)
4. **Charting Library**: Migrate to ECharts (via `echarts-for-react`) — Canvas-based, native chart linking via `echarts.connect()`, supports scatter + line
5. **ConeMap Sync**: Vehicle position dot overlay — show the car's position at hovered time T on the ConeMap, derived from odom data
6. **Tooltip Style**: Per-chart tooltips — each chart shows its own values at the crosshair position

## Implied Decisions

1. ~~The chart library may need to change~~ → Decided: ECharts
2. A shared hover/cursor state management layer is needed
3. ~~The ConeMap will need a vehicle position indicator~~ → Decided: vehicle position dot

## Resolved Decisions

### Decision 1: Charting Library → **ECharts (Option B)**
Chosen for: Canvas rendering (performance), `echarts.connect()` (native sync), single library for all chart types.

### Decision 2: ConeMap Synchronization → **Vehicle Position Dot (Option A)**
When hovering at time T on any chart, a dot appears on the ConeMap at the vehicle's position `(x(T), y(T))` derived from odom data.

### Decision 3: Tooltip Content → **Per-Chart Tooltips (Option A)**
Each chart shows its own tooltip near the crosshair with relevant values. ECharts `connect()` handles this natively for time-series charts.

## Plan

### Phase 1: Library Setup & Migration Foundation
- Install ECharts + echarts-for-react
- Create shared chart configuration (theme, colors, dark mode)
- Create shared hover state context (React Context for synchronized cursor time)

### Phase 2: Migrate Time-Series Charts
- Migrate VelocityChart to ECharts (line chart, actual + desired + reference line)
- Migrate PositionChart to ECharts (dual-line chart, X + Y positions)
- Migrate SteeringChart to ECharts (multi-series line chart)
- Wire up `echarts.connect()` for time-axis sync
- Verify crosshair sync across all three

### Phase 3: Migrate Spatial Charts
- Migrate TrajectoryChart to ECharts (scatter with velocity coloring, start/end markers)
- Migrate ConeMapChart to ECharts (scatter with categorical coloring)
- Implement time→position mapping for spatial crosshair sync
- Add vehicle position indicator on ConeMap

### Phase 4: Polish & Cleanup
- Remove Recharts dependency from `package.json`
- Add `React.memo` to all chart components
- Add `AbortController` to `useAnalysisData` for request cancellation
- Verify resize performance
- Test rosbag switching performance
- Match existing dark theme styling

## Testing Requirements

- Visual regression: all 5 charts render correctly with same data
- Performance: resize should be smooth (no perceptible lag)
- Rosbag switching: charts update without stale data or flicker
- Cross-chart sync: hover on any chart shows crosshair on all others
- Tooltip values match expected data
- Edge cases: empty data, single point, missing endpoints

## Documentation Updates Required

- `agent-info/PIPELINE.md`: May need update if chart data flow changes
- Inline code comments on the shared cursor state architecture
