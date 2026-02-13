import { useState } from 'react';

/**
 * Modal dialog for displaying bulk upload results and failed rosbag errors.
 * Shows successful uploads, detailed failure information, and
 * a Reprocess button for failed rosbag processing errors.
 */
function ErrorModal({ isOpen, onClose, uploadResult, onReprocess }) {
  const [reprocessing, setReprocessing] = useState(false);

  if (!isOpen || !uploadResult) return null;

  const { total, successful, failed, successes, failures, reprocessRosbagId } = uploadResult;

  const handleReprocess = async () => {
    if (!reprocessRosbagId || !onReprocess) return;
    setReprocessing(true);
    try {
      await onReprocess(reprocessRosbagId);
    } finally {
      setReprocessing(false);
    }
  };

  return (
    <>
      {/* Modal Overlay */}
      <div
        className="fixed inset-0 bg-black/60 flex items-center justify-center z-50"
        onClick={onClose}
      >
        {/* Modal Content */}
        <div
          className="bg-[#111a22] border border-[#324d67] rounded-lg w-full max-w-2xl max-h-[80vh] flex flex-col"
          onClick={(e) => e.stopPropagation()}
        >
          {/* Header */}
          <div className="flex items-center justify-between p-6 border-b border-[#324d67]">
            <h2 className="text-white text-xl font-bold">Upload Results</h2>
            <button
              onClick={onClose}
              className="text-slate-400 hover:text-white transition-colors"
            >
              <span className="material-symbols-outlined">close</span>
            </button>
          </div>

          {/* Summary */}
          <div className="px-6 py-4 border-b border-[#324d67] bg-[#16202a]">
            <div className="flex gap-6 text-sm">
              <div>
                <span className="text-slate-400">Total: </span>
                <span className="text-white font-bold">{total}</span>
              </div>
              <div>
                <span className="text-slate-400">Successful: </span>
                <span className="text-green-400 font-bold">{successful}</span>
              </div>
              <div>
                <span className="text-slate-400">Failed: </span>
                <span className="text-red-400 font-bold">{failed}</span>
              </div>
            </div>
          </div>

          {/* Scrollable Content */}
          <div className="flex-1 overflow-y-auto p-6 space-y-4">
            {/* Successful Uploads */}
            {successes && successes.length > 0 && (
              <div>
                <h3 className="text-green-400 text-sm font-bold mb-3 flex items-center gap-2">
                  <span className="material-symbols-outlined text-[18px]">check_circle</span>
                  Successful ({successes.length})
                </h3>
                <div className="space-y-2">
                  {successes.map((success) => (
                    <div
                      key={success.id}
                      className="p-3 rounded bg-green-500/10 border border-green-500/30"
                    >
                      <div className="text-white text-sm font-medium">{success.filename}</div>
                      <div className="text-slate-400 text-xs mt-1">
                        Commit: {success.git_commit}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Failed Uploads */}
            {failures && failures.length > 0 && (
              <div>
                <h3 className="text-red-400 text-sm font-bold mb-3 flex items-center gap-2">
                  <span className="material-symbols-outlined text-[18px]">error</span>
                  Failed ({failures.length})
                </h3>
                <div className="space-y-2 max-h-96 overflow-y-auto">
                  {failures.map((failure, idx) => (
                    <div
                      key={idx}
                      className="p-4 rounded bg-red-500/10 border border-red-500/30"
                    >
                      <div className="text-white text-base font-bold mb-3">{failure.filename}</div>
                      <div className="text-red-200 text-sm whitespace-pre-line leading-relaxed">
                        {failure.error}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Footer */}
          <div className="p-6 border-t border-[#324d67] flex gap-3">
            {reprocessRosbagId && onReprocess && (
              <button
                onClick={handleReprocess}
                disabled={reprocessing}
                className="flex-1 py-2 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-sm font-bold transition-colors flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <span className="material-symbols-outlined text-[18px]">
                  {reprocessing ? 'sync' : 'refresh'}
                </span>
                {reprocessing ? 'Reprocessing...' : 'Reprocess'}
              </button>
            )}
            <button
              onClick={onClose}
              className={`py-2 rounded-lg bg-primary hover:bg-blue-600 text-white text-sm font-bold transition-colors ${
                reprocessRosbagId && onReprocess ? 'flex-1' : 'w-full'
              }`}
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </>
  );
}

export default ErrorModal;
