import { useState, useRef } from 'react';

/**
 * Upload zone component with two separate buttons
 * - Upload Directory: for rosbag directories
 * - Upload Archive: for .zip and .tar.gz files
 */
function UploadZone({ onUploadSuccess, disabled }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const directoryInputRef = useRef(null);
  const archiveInputRef = useRef(null);

  /**
   * Handle directory selection
   */
  const handleDirectorySelect = (e) => {
    const files = Array.from(e.target.files);
    if (files.length > 0) {
      // Get directory name from first file's path
      const dirName = files[0].webkitRelativePath?.split('/')[0] || 'Unknown directory';
      setSelectedFile({
        type: 'directory',
        files: files,
        name: dirName,
        count: files.length,
      });
    }
  };

  /**
   * Handle archive file selection (.zip or .tar.gz)
   */
  const handleArchiveSelect = (e) => {
    const file = e.target.files[0];
    if (file) {
      setSelectedFile({
        type: 'archive',
        file: file,
        name: file.name,
      });
    }
  };

  /**
   * Clear selection
   */
  const handleClear = () => {
    setSelectedFile(null);
    if (directoryInputRef.current) {
      directoryInputRef.current.value = '';
    }
    if (archiveInputRef.current) {
      archiveInputRef.current.value = '';
    }
  };

  /**
   * Upload selected file/directory
   */
  const handleUpload = async () => {
    if (!selectedFile || disabled) return;

    try {
      const formData = new FormData();

      if (selectedFile.type === 'archive') {
        // Archive file upload
        formData.append('files', selectedFile.file);
      } else {
        // Directory upload - add all files with their relative paths
        selectedFile.files.forEach((file) => {
          const path = file.webkitRelativePath || file.name;
          formData.append('files', file, path);
        });
      }

      // Call success callback
      await onUploadSuccess(formData);

      // Clear selection after successful upload
      handleClear();
    } catch (error) {
      console.error('Upload error:', error);
      // Error handling done in parent component
    }
  };

  return (
    <div className="px-4 pb-4">
      {/* Upload Card */}
      <div className="flex flex-col gap-2 p-3 rounded-lg bg-[#16202a] border border-[#324d67]">

        {/* Header */}
        <div className="flex flex-col items-center gap-1 text-center">
          <span className="material-symbols-outlined text-slate-400" style={{ fontSize: '24px' }}>
            cloud_upload
          </span>
          <p className="text-white text-sm font-bold">Upload Files</p>
        </div>

        {/* Hidden file inputs */}
        <input
          ref={directoryInputRef}
          type="file"
          className="hidden"
          onChange={handleDirectorySelect}
          disabled={disabled}
          multiple
          webkitdirectory=""
          directory=""
        />
        <input
          ref={archiveInputRef}
          type="file"
          className="hidden"
          onChange={handleArchiveSelect}
          disabled={disabled}
          accept=".zip,.tar.gz"
        />

        {/* Selection Display */}
        {selectedFile && (
          <div className="p-2 rounded bg-[#233648] border border-[#324d67]">
            <p className="text-white text-xs font-bold">{selectedFile.name}</p>
            <p className="text-[#92adc9] text-[10px]">
              {selectedFile.type === 'archive'
                ? 'Archive file'
                : `${selectedFile.count} files`}
            </p>
          </div>
        )}

        {/* Action Buttons */}
        {!selectedFile ? (
          <div className="flex flex-col gap-2">
            <button
              type="button"
              className="w-full flex flex-col items-center justify-center gap-1 py-2 rounded-lg bg-[#233648] hover:bg-primary text-white text-xs font-bold transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              onClick={() => directoryInputRef.current?.click()}
              disabled={disabled}
            >
              <div className="flex items-center justify-center gap-1.5">
                <span className="material-symbols-outlined text-[16px]">folder</span>
                Upload Directory
              </div>
              <p className="text-[#92adc9] text-[10px]">
                Tip: Works with single rosbag or folder of rosbags
              </p>
            </button>
            <button
              type="button"
              className="w-full flex items-center justify-center gap-1.5 rounded-lg h-8 bg-[#233648] hover:bg-primary text-white text-xs font-bold transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              onClick={() => archiveInputRef.current?.click()}
              disabled={disabled}
            >
              <span className="material-symbols-outlined text-[16px]">folder_zip</span>
              Upload Archive (.zip, .tar.gz)
            </button>
          </div>
        ) : (
          <div className="flex gap-2">
            <button
              type="button"
              className="flex-1 flex items-center justify-center rounded-lg h-8 bg-primary hover:bg-blue-600 text-white text-xs font-bold transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              onClick={handleUpload}
              disabled={disabled}
            >
              <span className="material-symbols-outlined text-[16px] mr-1">upload</span>
              Upload
            </button>
            <button
              type="button"
              className="flex items-center justify-center rounded-lg h-8 px-3 bg-[#233648] hover:bg-[#2c4257] text-white text-xs font-bold transition-colors"
              onClick={handleClear}
            >
              <span className="material-symbols-outlined text-[16px]">close</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

export default UploadZone;
