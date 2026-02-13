import { useState } from 'react';

/**
 * Unwrap ROS2 YAML boilerplate: /node_name → ros__parameters → actual params.
 * Returns { nodeName, params } where params is the flat parameter object.
 */
function unwrapRosParams(content) {
  if (!content || typeof content !== 'object') return { nodeName: null, params: content };

  const keys = Object.keys(content);
  // Single top-level key starting with / is a ROS2 node name
  if (keys.length === 1 && keys[0].startsWith('/')) {
    const nodeName = keys[0];
    const inner = content[nodeName];
    if (inner && typeof inner === 'object' && inner.ros__parameters) {
      return { nodeName, params: inner.ros__parameters };
    }
    return { nodeName, params: inner };
  }
  return { nodeName: null, params: content };
}

function ScalarValue({ value }) {
  if (value === null || value === undefined) {
    return <span className="text-slate-500 italic">null</span>;
  }
  if (typeof value === 'boolean') {
    return <span className={value ? 'text-green-400' : 'text-red-400'}>{value.toString()}</span>;
  }
  if (typeof value === 'number') {
    return <span className="text-amber-300">{value}</span>;
  }
  if (typeof value === 'string') {
    if (value.length > 120) return <LongString value={value} />;
    return <span className="text-emerald-300 break-all">{value}</span>;
  }
  return <span className="text-slate-300">{String(value)}</span>;
}

function LongString({ value }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <span>
      <span className="text-emerald-300 text-xs break-all whitespace-pre-wrap">
        {expanded ? value : value.slice(0, 120) + '…'}
      </span>
      <button
        onClick={() => setExpanded(!expanded)}
        className="ml-1.5 text-primary text-xs hover:underline"
      >
        {expanded ? 'less' : 'more'}
      </button>
    </span>
  );
}

function isScalar(v) {
  return v === null || v === undefined || typeof v !== 'object';
}

/**
 * Renders a parameter object as a compact multi-column grid for scalars,
 * with nested objects rendered full-width below.
 */
function ParamGrid({ obj }) {
  if (!obj || typeof obj !== 'object') {
    return <ScalarValue value={obj} />;
  }

  const entries = Object.entries(obj);
  if (entries.length === 0) return <span className="text-slate-500">{'{}'}</span>;

  // Separate scalars from nested objects/arrays
  const scalars = [];
  const nested = [];
  for (const [key, val] of entries) {
    if (isScalar(val)) {
      scalars.push([key, val]);
    } else {
      nested.push([key, val]);
    }
  }

  return (
    <div className="flex flex-col gap-3">
      {/* Scalar params in a responsive multi-column grid */}
      {scalars.length > 0 && (
        <div className="columns-2 md:columns-3 lg:columns-4 gap-x-6">
          {scalars.map(([key, val]) => (
            <div key={key} className="flex items-baseline gap-2 min-w-0 break-inside-avoid py-[3px]">
              <span className="text-[#92adc9] text-xs shrink-0">{key}:</span>
              <span className="text-xs truncate"><ScalarValue value={val} /></span>
            </div>
          ))}
        </div>
      )}

      {/* Nested objects/arrays rendered full-width */}
      {nested.map(([key, val]) => (
        <NestedSection key={key} label={key} value={val} />
      ))}
    </div>
  );
}

function NestedSection({ label, value }) {
  const [collapsed, setCollapsed] = useState(false);

  if (Array.isArray(value)) {
    return (
      <div>
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="flex items-center gap-1 text-[#92adc9] text-xs font-medium hover:text-white transition-colors"
        >
          <span className="material-symbols-outlined text-[14px]">
            {collapsed ? 'chevron_right' : 'expand_more'}
          </span>
          {label} <span className="text-slate-500 font-normal">[{value.length}]</span>
        </button>
        {!collapsed && (
          <div className="ml-5 mt-1 flex flex-col gap-0.5">
            {value.map((item, i) => (
              <div key={i} className="flex items-baseline gap-2">
                <span className="text-slate-500 text-xs select-none">[{i}]</span>
                <span className="text-xs"><ScalarValue value={item} /></span>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  // Nested object — recurse with ParamGrid
  return (
    <div>
      <button
        onClick={() => setCollapsed(!collapsed)}
        className="flex items-center gap-1 text-[#92adc9] text-xs font-medium hover:text-white transition-colors"
      >
        <span className="material-symbols-outlined text-[14px]">
          {collapsed ? 'chevron_right' : 'expand_more'}
        </span>
        {label}
      </button>
      {!collapsed && (
        <div className="ml-5 mt-1.5 pl-3 border-l border-border-dark">
          <ParamGrid obj={value} />
        </div>
      )}
    </div>
  );
}

function ParamsPanel({ paramsData, hasParams, paramFiles, loading }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [expanded, setExpanded] = useState(false);

  // No params for this rosbag
  if (!hasParams) {
    return (
      <div className="bg-[#111a22] border border-border-dark rounded-lg p-4 mb-6">
        <h3 className="text-white text-sm font-bold flex items-center gap-2">
          <span className="material-symbols-outlined text-[18px] text-primary">tune</span>
          Parameters
        </h3>
        <p className="text-slate-500 text-xs mt-2">No parameters available for this rosbag</p>
      </div>
    );
  }

  const files = paramsData?.files || [];
  const currentFile = files.find(f => f.filename === selectedFile) || files[0] || null;

  // Unwrap ROS2 boilerplate to get the actual params
  const { nodeName, params } = currentFile?.content
    ? unwrapRosParams(currentFile.content)
    : { nodeName: null, params: null };

  return (
    <div className="bg-[#111a22] border border-border-dark rounded-lg p-4 mb-6">
      <div className="flex items-center justify-between">
        <button
          onClick={() => setExpanded(!expanded)}
          className="flex items-center gap-2 text-white text-sm font-bold hover:text-slate-200 transition-colors"
        >
          <span className="material-symbols-outlined text-[18px] text-primary">tune</span>
          <span className="material-symbols-outlined text-[16px] text-slate-400">
            {expanded ? 'expand_more' : 'chevron_right'}
          </span>
          Parameters
          {nodeName && expanded && (
            <span className="text-slate-400 font-normal text-xs font-mono ml-1">{nodeName}</span>
          )}
        </button>

        {expanded && files.length > 0 && (
          <select
            value={currentFile?.filename || ''}
            onChange={(e) => setSelectedFile(e.target.value)}
            className="bg-[#1a2734] border border-border-dark rounded px-3 py-1.5 text-xs text-slate-300 outline-none focus:border-primary transition-colors cursor-pointer"
          >
            {files.map(f => (
              <option key={f.filename} value={f.filename}>{f.name}</option>
            ))}
          </select>
        )}
      </div>

      {expanded && (
        <div className="mt-3">
          {loading ? (
            <div className="flex items-center justify-center py-4">
              <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-primary"></div>
            </div>
          ) : currentFile ? (
            <div className="overflow-x-auto">
              {currentFile.content?._parse_error ? (
                <p className="text-red-400 text-xs">Failed to parse: {currentFile.content._parse_error}</p>
              ) : (
                <ParamGrid obj={params} />
              )}
            </div>
          ) : (
            <p className="text-slate-500 text-xs">No parameter files found</p>
          )}
        </div>
      )}
    </div>
  );
}

export default ParamsPanel;
