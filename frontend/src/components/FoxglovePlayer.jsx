import { useState, useCallback, useMemo, useEffect, useRef } from 'react';
import { FoxgloveViewer } from '@foxglove/embed-react';

// Backend API URL — set via VITE_API_BASE_URL in .env (production: /rosbags/api)
const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

/**
 * Foxglove MCAP player component.
 * Displays embedded Foxglove viewer for replaying rosbag MCAP files.
 *
 * Fetches the MCAP file in the parent page context to avoid mixed content
 * blocking (the Foxglove iframe runs on HTTPS at embed.foxglove.dev and
 * cannot fetch from our HTTP backend directly).
 *
 * The FoxgloveViewer is only mounted after the file is ready, so the iframe
 * always receives a data source during its initial handshake.
 */
function FoxglovePlayer({ rosbag, className = '' }) {
  const [error, setError] = useState(null);
  const [mcapFile, setMcapFile] = useState(null);
  const [downloading, setDownloading] = useState(false);
  const abortControllerRef = useRef(null);

  // Construct MCAP URL from rosbag
  const mcapUrl = useMemo(() => {
    if (!rosbag || rosbag.state !== 'ready') return null;

    // MCAP filename follows pattern: {rosbag_name}_0.mcap
    const mcapFilename = `${rosbag.filename}_0.mcap`;
    return `${API_URL}/api/rosbag/${rosbag.id}/file/${mcapFilename}`;
  }, [rosbag]);

  // Fetch MCAP file in parent page context, then pass as File to Foxglove
  useEffect(() => {
    if (!mcapUrl) {
      setMcapFile(null);
      return;
    }

    // Abort any in-flight download
    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;

    setDownloading(true);
    setMcapFile(null);
    setError(null);

    fetch(mcapUrl, { signal: controller.signal })
      .then(response => {
        if (!response.ok) {
          throw new Error(`Failed to download MCAP file (${response.status})`);
        }
        return response.blob();
      })
      .then(blob => {
        const file = new File([blob], `${rosbag.filename}_0.mcap`, {
          type: 'application/octet-stream',
        });
        setMcapFile(file);
        setDownloading(false);
      })
      .catch(err => {
        if (err.name === 'AbortError') return;
        console.error('MCAP download error:', err);
        setError(err.message || 'Failed to download MCAP file');
        setDownloading(false);
      });

    return () => {
      controller.abort();
    };
  }, [mcapUrl, rosbag?.filename]);

  // Data source: only defined when file is ready
  const dataSource = useMemo(() => {
    if (!mcapFile) return undefined;
    return {
      type: 'file',
      file: mcapFile,
    };
  }, [mcapFile]);

  // Memoize layout prop
  const layoutConfig = useMemo(() => ({
    storageKey: 'rosbag-manager-foxglove-layout',
  }), []);

  // onError receives a string, not an Error object
  const handleError = useCallback((err) => {
    console.error('Foxglove error:', err);
    setError(typeof err === 'string' ? err : String(err));
  }, []);

  // No rosbag selected
  if (!rosbag) {
    return (
      <div className={`flex items-center justify-center bg-[#0d1216] ${className}`}>
        <div className="text-center">
          <span className="material-symbols-outlined text-slate-600 text-[48px] mb-2 block">
            inbox
          </span>
          <p className="text-slate-500">Select a rosbag to view replay</p>
        </div>
      </div>
    );
  }

  // Rosbag not ready (pending/processing/failed)
  if (rosbag.state !== 'ready') {
    return (
      <div className={`flex items-center justify-center bg-[#0d1216] ${className}`}>
        <div className="text-center">
          {rosbag.state === 'processing' ? (
            <>
              <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-400 mx-auto mb-4"></div>
              <p className="text-blue-400 font-medium">Processing...</p>
              <p className="text-slate-500 text-sm mt-1">MCAP replay will be available when complete</p>
            </>
          ) : rosbag.state === 'pending' ? (
            <>
              <span className="material-symbols-outlined text-slate-500 text-[48px] mb-2 block">
                hourglass_empty
              </span>
              <p className="text-slate-400 font-medium">Pending Processing</p>
              <p className="text-slate-500 text-sm mt-1">MCAP replay will be available when processing completes</p>
            </>
          ) : (
            <>
              <span className="material-symbols-outlined text-red-400 text-[48px] mb-2 block">
                error
              </span>
              <p className="text-red-400 font-medium">Processing Failed</p>
              <p className="text-slate-500 text-sm mt-1">MCAP file not available</p>
            </>
          )}
        </div>
      </div>
    );
  }

  // Downloading or error — don't mount FoxgloveViewer yet
  if (!mcapFile) {
    return (
      <div className={`flex items-center justify-center bg-[#0d1216] ${className}`}>
        <div className="text-center">
          {error ? (
            <>
              <span className="material-symbols-outlined text-red-400 text-[48px] mb-2 block">
                error
              </span>
              <p className="text-red-400 font-medium">Failed to load viewer</p>
              <p className="text-slate-500 text-sm mt-1">{error}</p>
            </>
          ) : (
            <>
              <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-primary mx-auto mb-4"></div>
              <p className="text-slate-400">Downloading MCAP file...</p>
            </>
          )}
        </div>
      </div>
    );
  }

  // File ready — mount FoxgloveViewer with data source available immediately
  return (
    <div className={`relative bg-[#0d1216] ${className}`}>
      {/* Error overlay */}
      {error && (
        <div className="absolute inset-0 flex items-center justify-center bg-[#0d1216] z-10">
          <div className="text-center">
            <span className="material-symbols-outlined text-red-400 text-[48px] mb-2 block">
              error
            </span>
            <p className="text-red-400 font-medium">Failed to load viewer</p>
            <p className="text-slate-500 text-sm mt-1">{error}</p>
          </div>
        </div>
      )}

      {/* Foxglove Viewer — only mounted when mcapFile is available */}
      <FoxgloveViewer
        data={dataSource}
        layout={layoutConfig}
        colorScheme="dark"
        onError={handleError}
        style={{ width: '100%', height: '100%' }}
      />
    </div>
  );
}

export default FoxglovePlayer;
