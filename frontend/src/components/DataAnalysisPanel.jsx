import { useState, useEffect, useContext } from 'react';
import TrajectoryChart from './charts/TrajectoryChart';
import VelocityChart from './charts/VelocityChart';
import PositionChart from './charts/PositionChart';
import SteeringChart from './charts/SteeringChart';
import ConeMapChart from './charts/ConeMapChart';
import FrequencyChart from './charts/FrequencyChart';
import ParamsPanel from './ParamsPanel';
import { ChartSyncProvider, ChartSyncContext } from './charts/ChartSyncContext';
import ErrorBoundary from './ErrorBoundary';

function ClearMarkersButton() {
  const { clearLockedTimes, lockedTimesCount } = useContext(ChartSyncContext);
  if (lockedTimesCount === 0) return null;
  return (
    <div className="flex justify-end mb-3">
      <button
        onClick={clearLockedTimes}
        className="flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-medium bg-red-500/15 text-red-400 hover:bg-red-500/25 transition-colors border border-red-500/30"
      >
        <span className="material-symbols-outlined text-[14px]">close</span>
        Clear {lockedTimesCount} marker{lockedTimesCount !== 1 ? 's' : ''}
      </button>
    </div>
  );
}

const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

function ChartCard({ title, icon, span = '', children, loading, error, unavailable }) {
  return (
    <div className={`bg-[#111a22] border border-border-dark rounded-lg p-4 flex flex-col ${span}`}>
      <h3 className="text-white text-sm font-bold mb-3 flex items-center gap-2">
        <span className="material-symbols-outlined text-[18px] text-primary">{icon}</span>
        {title}
      </h3>
      <div className="flex-1 min-h-[280px]">
        {unavailable ? (
          <div className="flex items-center justify-center h-full">
            <p className="text-slate-500 text-xs">Data not available for this rosbag</p>
          </div>
        ) : loading ? (
          <div className="flex items-center justify-center h-full">
            <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-primary"></div>
          </div>
        ) : error ? (
          <div className="flex items-center justify-center h-full">
            <p className="text-red-400 text-xs">{error}</p>
          </div>
        ) : (
          <ErrorBoundary name={title}>
            {children}
          </ErrorBoundary>
        )}
      </div>
    </div>
  );
}

function MetadataItem({ label, value, className = '' }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-[#92adc9] text-xs">{label}</span>
      <span className={`text-white text-sm font-medium ${className}`}>{value}</span>
    </div>
  );
}

function DownloadButton({ href, label, icon }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="flex items-center gap-2 px-3 py-1.5 rounded bg-[#1a2734] hover:bg-[#233648] text-sm text-slate-300 hover:text-white transition-colors border border-border-dark"
    >
      <span className="material-symbols-outlined text-[16px]">{icon}</span>
      {label}
    </a>
  );
}

function formatBytes(bytes) {
  if (!bytes) return 'N/A';
  const units = ['B', 'KB', 'MB', 'GB'];
  let i = 0;
  let size = bytes;
  while (size >= 1024 && i < units.length - 1) {
    size /= 1024;
    i++;
  }
  return `${size.toFixed(1)} ${units[i]}`;
}

// Hook for fetching analysis data with loading/error state and abort support
function useAnalysisData(rosbagId, endpoint, enabled) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!rosbagId || !enabled) {
      setData(null);
      setError(null);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetch(`${API_URL}/api/rosbag/${rosbagId}/analysis/${endpoint}`, {
      signal: controller.signal,
    })
      .then(res => {
        if (res.status === 404) throw new Error('not_found');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then(d => {
        setData(d);
        setLoading(false);
      })
      .catch(err => {
        if (err.name === 'AbortError') return;
        if (err.message === 'not_found') {
          setError(null); // Not an error, just unavailable
        } else {
          setError(err.message);
        }
        setLoading(false);
      });

    return () => controller.abort();
  }, [rosbagId, endpoint, enabled]);

  return { data, loading, error };
}

function DataAnalysisPanel({ rosbag }) {
  const [summary, setSummary] = useState(null);

  const isReady = rosbag?.state === 'ready';
  const rosbagId = rosbag?.id;

  // Fetch summary
  useEffect(() => {
    if (!rosbagId || !isReady) {
      setSummary(null);
      return;
    }

    const controller = new AbortController();

    fetch(`${API_URL}/api/rosbag/${rosbagId}/analysis/summary`, {
      signal: controller.signal,
    })
      .then(res => {
        if (!res.ok) throw new Error('Failed to fetch summary');
        return res.json();
      })
      .then(setSummary)
      .catch(err => {
        if (err.name !== 'AbortError') {
          console.error('Summary fetch error:', err);
        }
      });

    return () => controller.abort();
  }, [rosbagId, isReady]);

  const files = summary?.files || {};

  // Fetch chart data based on file availability
  const odomData = useAnalysisData(rosbagId, 'odom', isReady && files.odom);
  const velocityData = useAnalysisData(rosbagId, 'velocity_control', isReady && files.velocity_control);
  const steeringData = useAnalysisData(rosbagId, 'steering_control', isReady && files.steering_control);
  const mapData = useAnalysisData(rosbagId, 'map', isReady && files.map);
  const frequencyData = useAnalysisData(rosbagId, 'frequency', isReady && files.frequency);
  const paramsData = useAnalysisData(rosbagId, 'params', isReady && files.params);

  // No rosbag selected
  if (!rosbag) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-[#0d1216]">
        <div className="text-center">
          <span className="material-symbols-outlined text-slate-600 text-[48px] mb-2 block">inbox</span>
          <p className="text-slate-500">Select a rosbag to view analysis</p>
        </div>
      </div>
    );
  }

  // Not ready
  if (!isReady) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-[#0d1216]">
        <div className="text-center">
          {rosbag.state === 'processing' ? (
            <>
              <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-400 mx-auto mb-4"></div>
              <p className="text-blue-400 font-medium">Processing...</p>
              <p className="text-slate-500 text-sm mt-1">Analysis will be available when complete</p>
            </>
          ) : rosbag.state === 'pending' ? (
            <>
              <span className="material-symbols-outlined text-slate-500 text-[48px] mb-2 block">hourglass_empty</span>
              <p className="text-slate-400 font-medium">Pending Processing</p>
            </>
          ) : (
            <>
              <span className="material-symbols-outlined text-red-400 text-[48px] mb-2 block">error</span>
              <p className="text-red-400 font-medium">Processing Failed</p>
              {rosbag.error_message && (
                <p className="text-slate-500 text-sm mt-1 max-w-md">{rosbag.error_message}</p>
              )}
            </>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="w-full h-full overflow-y-auto bg-[#0d1216] p-6">
      {/* Metadata Strip */}
      <div className="bg-[#111a22] border border-border-dark rounded-lg p-5 mb-6">
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-x-8 gap-y-3">
          <MetadataItem label="Car" value={rosbag.car || 'N/A'} />
          <MetadataItem label="Academic Year" value={rosbag.academic_year || 'N/A'} />
          <MetadataItem label="Mission" value={rosbag.mission_type || 'N/A'} />
          <MetadataItem
            label="Status"
            value={rosbag.finished_status ? 'Finished' : 'Not Finished'}
            className={rosbag.finished_status ? 'text-green-400' : 'text-red-400'}
          />
          <MetadataItem
            label="Git Commit"
            value={rosbag.git_commit?.slice(0, 12) || 'N/A'}
            className="font-mono text-xs"
          />
          <MetadataItem label="Size" value={formatBytes(rosbag.total_size)} />
          <MetadataItem label="Date" value={rosbag.rosbag_date || 'N/A'} />
          <MetadataItem label="Uploaded" value={rosbag.upload_time ? new Date(rosbag.upload_time).toLocaleDateString() : 'N/A'} />
        </div>

        {/* Stats from odom analysis */}
        {odomData.data?.stats && (
          <div className="mt-4 pt-4 border-t border-border-dark">
            <h4 className="text-[#92adc9] text-xs mb-2 uppercase tracking-wider">Odometry Stats</h4>
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-x-8 gap-y-2">
              <MetadataItem label="Distance" value={`${odomData.data.stats.total_distance} m`} />
              <MetadataItem label="Duration" value={`${odomData.data.stats.duration} s`} />
              <MetadataItem label="Mean Velocity" value={`${odomData.data.stats.mean_velocity} m/s`} />
              <MetadataItem label="Max Velocity" value={`${odomData.data.stats.max_velocity} m/s`} />
              <MetadataItem label="Points" value={odomData.data.stats.num_points} />
            </div>
          </div>
        )}

        {/* Download links */}
        <div className="mt-4 pt-4 border-t border-border-dark">
          <h4 className="text-[#92adc9] text-xs mb-2 uppercase tracking-wider">Downloads</h4>
          <div className="flex flex-wrap gap-2">
            <DownloadButton
              href={`${API_URL}/api/rosbag/${rosbag.id}/download`}
              label="Rosbag ZIP"
              icon="folder_zip"
            />
            {files.mcap && (
              <DownloadButton
                href={`${API_URL}/api/rosbag/${rosbag.id}/file/${rosbag.filename}_0.mcap`}
                label="MCAP File"
                icon="movie"
              />
            )}
            {files.odom && (
              <DownloadButton
                href={`${API_URL}/api/rosbag/${rosbag.id}/file/odom.mat`}
                label="odom.mat"
                icon="route"
              />
            )}
            {files.velocity_control && (
              <DownloadButton
                href={`${API_URL}/api/rosbag/${rosbag.id}/file/velocity_control.mat`}
                label="velocity_control.mat"
                icon="speed"
              />
            )}
            {files.steering_control && (
              <DownloadButton
                href={`${API_URL}/api/rosbag/${rosbag.id}/file/steering_control.mat`}
                label="steering_control.mat"
                icon="turn_slight_right"
              />
            )}
            {files.map && (
              <DownloadButton
                href={`${API_URL}/api/rosbag/${rosbag.id}/file/map.mat`}
                label="map.mat"
                icon="map"
              />
            )}
          </div>
        </div>
      </div>

      {/* Parameters Panel */}
      <ParamsPanel
        paramsData={paramsData.data}
        hasParams={files.params}
        paramFiles={summary?.param_files}
        loading={paramsData.loading}
      />

      {/* Chart Grid — wrapped in sync provider for cross-chart hover */}
      <ChartSyncProvider key={rosbagId} odomData={odomData.data}>
        <ClearMarkersButton />
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <ChartCard title="Trajectory" icon="route" loading={odomData.loading} error={odomData.error} unavailable={!files.odom}>
            <TrajectoryChart data={odomData.data} />
          </ChartCard>

          <ChartCard title="Cone Map" icon="map" loading={mapData.loading} error={mapData.error} unavailable={!files.map}>
            <ConeMapChart data={mapData.data} />
          </ChartCard>

          <ChartCard title="Velocity Profile" icon="speed" loading={odomData.loading} error={odomData.error} unavailable={!files.odom}>
            <VelocityChart data={odomData.data} velocityControl={velocityData.data} />
          </ChartCard>

          <ChartCard title="Position vs Time" icon="timeline" loading={odomData.loading} error={odomData.error} unavailable={!files.odom}>
            <PositionChart data={odomData.data} />
          </ChartCard>

          <ChartCard title="Steering Control" icon="turn_slight_right" span="lg:col-span-2" loading={steeringData.loading} error={steeringData.error} unavailable={!files.steering_control}>
            <SteeringChart data={steeringData.data} />
          </ChartCard>

          <ChartCard title="Topic Frequency" icon="monitoring" span="lg:col-span-2" loading={frequencyData.loading} error={frequencyData.error} unavailable={!files.frequency}>
            <FrequencyChart data={frequencyData.data} />
          </ChartCard>
        </div>
      </ChartSyncProvider>
    </div>
  );
}

export default DataAnalysisPanel;
