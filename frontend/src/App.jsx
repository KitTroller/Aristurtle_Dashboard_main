import { useState, useEffect, useRef } from 'react';
import RosbagTree from './components/RosbagTree';
import UploadZone from './components/UploadZone';
import ErrorModal from './components/ErrorModal';
import FoxglovePlayer from './components/FoxglovePlayer';
import DataAnalysisPanel from './components/DataAnalysisPanel';
import { getCurrentAcademicYear } from './utils/treeUtils';

// Backend API URL — set via VITE_API_BASE_URL in .env (production: /rosbags/api)
const API_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

function App() {
  // State management
  const [rosbags, setRosbags] = useState([]);
  const [selectedRosbag, setSelectedRosbag] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [modalData, setModalData] = useState(null);
  const [isPolling, setIsPolling] = useState(false);
  const [activeTab, setActiveTab] = useState('analysis');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  // Polling interval ref
  const pollIntervalRef = useRef(null);
  const POLL_INTERVAL = 2000; // 2 seconds

  // Initial fetch on component mount
  useEffect(() => {
    fetchRosbags();
  }, []);

  // Automatic polling when rosbags are processing
  useEffect(() => {
    const needsPolling = rosbags.some(bag =>
      bag.state === 'processing' || bag.state === 'pending'
    );

    if (needsPolling && !pollIntervalRef.current) {
      // Start polling
      setIsPolling(true);
      pollIntervalRef.current = setInterval(() => {
        fetchRosbags(true); // Silent fetch (no loading spinner)
      }, POLL_INTERVAL);
      console.log('🔄 Polling started (2s interval)');
    } else if (!needsPolling && pollIntervalRef.current) {
      // Stop polling
      clearInterval(pollIntervalRef.current);
      pollIntervalRef.current = null;
      setIsPolling(false);
      console.log('🛑 Polling stopped (all rosbags ready/failed)');
    }

    // Cleanup on unmount
    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
    };
  }, [rosbags]);

  /**
   * Fetch all rosbags from backend
   * @param {boolean} silent - If true, don't show loading spinner (for background polling)
   */
  const fetchRosbags = async (silent = false) => {
    try {
      if (!silent) {
        setLoading(true);
      }
      const response = await fetch(`${API_URL}/api/rosbags`);

      if (!response.ok) {
        throw new Error('Failed to fetch rosbags');
      }

      const data = await response.json();
      setRosbags(data);
      setError(null);
    } catch (err) {
      // Only show error for non-silent fetches
      if (!silent) {
        setError('Failed to load rosbags: ' + err.message);
      }
      console.error('Fetch error:', err);
    } finally {
      if (!silent) {
        setLoading(false);
      }
    }
  };

  /**
   * Handle rosbag upload
   */
  const handleUploadSuccess = async (formData) => {
    setUploading(true);
    setError(null);

    try {
      const response = await fetch(`${API_URL}/api/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Upload failed');
      }

      const data = await response.json();

      // Check if it's a bulk upload response
      if (data.total !== undefined) {
        // Bulk upload - show modal with detailed results
        setModalData(data);
        setShowModal(true);
      } else {
        // Single upload - show success in modal format
        setModalData({
          total: 1,
          successful: 1,
          failed: 0,
          successes: [data],
          failures: []
        });
        setShowModal(true);
      }

      // Refresh rosbag list
      await fetchRosbags();
    } catch (err) {
      // Single upload error - show in modal format
      setModalData({
        total: 1,
        successful: 0,
        failed: 1,
        successes: [],
        failures: [{
          filename: 'Upload',
          error: err.message
        }]
      });
      setShowModal(true);
      throw err; // Re-throw so UploadZone can handle it
    } finally {
      setUploading(false);
    }
  };

  /**
   * Handle rosbag selection
   */
  const handleRosbagSelect = (rosbag) => {
    setSelectedRosbag(rosbag);
  };

  /**
   * Handle rosbag download
   */
  const handleDownload = (rosbag) => {
    window.open(`${API_URL}/api/rosbag/${rosbag.id}/download`, '_blank');
  };

  /**
   * Handle showing error message from failed rosbag processing
   */
  const handleShowError = (errorMessage, rosbagId = null) => {
    setModalData({
      total: 1,
      successful: 0,
      failed: 1,
      successes: [],
      failures: [{
        filename: 'Processing Error',
        error: errorMessage
      }],
      reprocessRosbagId: rosbagId,
    });
    setShowModal(true);
  };

  /**
   * Handle reprocessing a failed rosbag
   */
  const handleReprocess = async (rosbagId) => {
    try {
      const response = await fetch(`${API_URL}/api/reprocess/${rosbagId}`, {
        method: 'POST',
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Reprocess request failed');
      }

      const data = await response.json();

      // Show reprocess queued confirmation in modal
      setModalData({
        total: data.total,
        successful: data.queued?.length || 0,
        failed: data.errors?.length || 0,
        successes: (data.queued || []).map(q => ({
          id: q.id,
          filename: q.filename,
          git_commit: `Queued for reprocessing (${q.files_cleaned} files cleaned)`,
        })),
        failures: (data.errors || []).map(e => ({
          filename: e.filename,
          error: e.error,
        })),
      });

      // Refresh rosbag list to pick up state change
      await fetchRosbags();
    } catch (err) {
      setModalData({
        total: 1,
        successful: 0,
        failed: 1,
        successes: [],
        failures: [{
          filename: 'Reprocess Error',
          error: err.message,
        }],
      });
    }
  };

  return (
    <div className="bg-[#0d1216] text-white font-display overflow-hidden h-screen w-screen flex">
      {/* Left Sidebar — collapsible */}
      <aside
        className={`bg-[#111a22] border-r border-border-dark flex flex-col h-full z-20 shadow-xl ${
          sidebarCollapsed ? 'w-12 min-w-[48px]' : 'w-1/5 min-w-[260px]'
        }`}
      >
        {sidebarCollapsed ? (
          /* Collapsed: narrow strip with expand button */
          <div className="flex flex-col items-center py-3 gap-4 h-full">
            <button
              onClick={() => setSidebarCollapsed(false)}
              className="text-slate-400 hover:text-white transition-colors"
              title="Expand sidebar"
            >
              <span className="material-symbols-outlined text-[20px]">chevron_right</span>
            </button>
            <div className="flex-1" />
            <span
              className={`w-2 h-2 rounded-full mb-2 ${
                isPolling ? 'bg-green-500 animate-pulse' : 'bg-slate-500'
              }`}
              title={isPolling ? 'Live updates active' : 'No active processing'}
            />
          </div>
        ) : (
          /* Expanded: full sidebar */
          <>
            {/* Header with hub button, logo, collapse button */}
            <div className="px-4 py-3 flex items-center justify-center relative">
              <a
                href="/"
                className="absolute left-5 text-slate-400 hover:text-white transition-colors"
                title="Back to hub"
              >
                <span className="material-symbols-outlined text-[32px]">home</span>
              </a>
              <img src={`${import.meta.env.BASE_URL}FullTurtleLogo.png`} alt="Turtle Racing" className="h-16 object-contain" />
              <button
                onClick={() => setSidebarCollapsed(true)}
                className="absolute right-3 text-slate-400 hover:text-white transition-colors"
                title="Collapse sidebar"
              >
                <span className="material-symbols-outlined text-[20px]">chevron_left</span>
              </button>
            </div>

            {/* Upload Section */}
            <UploadZone onUploadSuccess={handleUploadSuccess} disabled={uploading} />

            {/* Error Banner */}
            {error && (
              <div className="mx-4 mb-2 px-3 py-2 bg-red-500/10 border border-red-500/30 rounded text-red-400 text-xs flex items-center gap-2">
                <span className="material-symbols-outlined text-[16px]">error</span>
                <span className="flex-1">{error}</span>
                <button
                  onClick={() => setError(null)}
                  className="material-symbols-outlined text-[16px] hover:text-red-300"
                >
                  close
                </button>
              </div>
            )}

            {/* File List */}
            <div className="flex-1 overflow-y-auto px-4 py-2">
              {loading ? (
                <div className="flex flex-col items-center justify-center py-12">
                  <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
                  <p className="text-slate-400 text-sm mt-3">Loading rosbags...</p>
                </div>
              ) : (
                <RosbagTree
                  rosbags={rosbags}
                  selectedRosbag={selectedRosbag}
                  onRosbagSelect={handleRosbagSelect}
                  onDownload={handleDownload}
                  onShowError={handleShowError}
                  onRefresh={() => fetchRosbags()}
                  initialExpandedYear={getCurrentAcademicYear()}
                />
              )}
            </div>

            {/* Sidebar Footer */}
            <div className="p-3 border-t border-border-dark text-center">
              <p className="text-[#58738f] text-xs flex items-center justify-center gap-2">
                <span
                  className={`w-2 h-2 rounded-full ${
                    isPolling ? 'bg-green-500 animate-pulse' : 'bg-slate-500'
                  }`}
                  title={isPolling ? 'Live updates active' : 'No active processing'}
                />
                v1.0 • {rosbags.length} rosbag{rosbags.length !== 1 ? 's' : ''}
              </p>
            </div>
          </>
        )}
      </aside>

      {/* Main Content (80%) - Placeholder for now */}
      <main className="flex-1 flex flex-col h-full overflow-hidden bg-[#0d1216] relative">
        {/* Top Toolbar */}
        <header className="h-14 border-b border-border-dark bg-[#111a22] flex items-center justify-between px-6 shrink-0 z-10">
          {/* Left side: tab buttons (only when rosbag selected) */}
          <div className="flex items-center gap-1">
            {selectedRosbag ? (
              <>
                <button
                  onClick={() => setActiveTab('analysis')}
                  className={`flex items-center gap-2 px-4 py-1.5 rounded text-sm font-medium transition-colors ${
                    activeTab === 'analysis'
                      ? 'bg-primary text-white'
                      : 'text-slate-400 hover:text-white hover:bg-[#1a2734]'
                  }`}
                >
                  <span className="material-symbols-outlined text-[18px]">analytics</span>
                  Data Analysis
                </button>
                <button
                  onClick={() => setActiveTab('foxglove')}
                  className={`flex items-center gap-2 px-4 py-1.5 rounded text-sm font-medium transition-colors ${
                    activeTab === 'foxglove'
                      ? 'bg-primary text-white'
                      : 'text-slate-400 hover:text-white hover:bg-[#1a2734]'
                  }`}
                >
                  <span className="material-symbols-outlined text-[18px]">play_circle</span>
                  Foxglove Replay
                </button>
              </>
            ) : (
              <h2 className="text-slate-400 font-bold text-lg">Select a rosbag to view</h2>
            )}
          </div>
          {/* Right side: filename + badges */}
          {selectedRosbag && (
            <div className="flex items-center gap-3">
              <h2 className="text-white font-bold text-lg">{selectedRosbag.filename}</h2>
              <span className="px-2 py-0.5 rounded bg-[#233648] text-xs text-[#92adc9] border border-[#324d67]">
                ROSBAG 2
              </span>
              {selectedRosbag.mission_type && (
                <span className="px-2 py-0.5 rounded bg-primary/10 text-xs text-primary border border-primary/30">
                  {selectedRosbag.mission_type}
                </span>
              )}
            </div>
          )}
        </header>

        {/* Tab Content */}
        <section className="flex-1 overflow-hidden">
          {activeTab === 'analysis' ? (
            <DataAnalysisPanel rosbag={selectedRosbag} />
          ) : (
            <FoxglovePlayer
              rosbag={selectedRosbag}
              className="w-full h-full"
            />
          )}
        </section>
      </main>

      {/* Error Modal for bulk upload results */}
      <ErrorModal
        isOpen={showModal}
        onClose={() => setShowModal(false)}
        uploadResult={modalData}
        onReprocess={handleReprocess}
      />
    </div>
  );
}

export default App;