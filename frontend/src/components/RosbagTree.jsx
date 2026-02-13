import { useState, useEffect } from 'react';
import {
  buildRosbagTree,
  getSortedYears,
  getSortedCars,
  getSortedTrackDates,
  getSortedMissions,
  getSortedFinishedStatuses,
  sortRosbagsBySize,
  sortRosbagsByTime,
  countTrackDaysInYear,
  countTrackDaysForCar,
  formatFileSize,
  formatRosbagTime,
  formatTrackDate,
} from '../utils/treeUtils';

/**
 * Mission display names mapping
 */
const MISSION_DISPLAY_NAMES = {
  'autoX': 'Autocross',
  'acceleration': 'Acceleration',
  'trackDrive': 'Trackdrive',
  'inspection': 'Inspection',
  'skidpad': 'Skidpad',
  'ebstest': 'EBS Test',
  'manual_mission': 'Manual Mission',
};

/**
 * Get display name for mission type
 */
function getMissionDisplayName(mission) {
  return MISSION_DISPLAY_NAMES[mission] || mission;
}

/**
 * Parse URL hash to navigation state
 * Hash format: #/year/car/date (e.g., #/2024-2025/Rhea/21%20October%2025)
 */
function getStateFromHash() {
  const hash = window.location.hash.slice(1);
  const parts = hash.split('/').filter(Boolean);

  if (parts.length === 0) {
    return { level: 'years', selectedYear: null, selectedCar: null, selectedDate: null };
  } else if (parts.length === 1) {
    return { level: 'cars', selectedYear: decodeURIComponent(parts[0]), selectedCar: null, selectedDate: null };
  } else if (parts.length === 2) {
    return { level: 'dates', selectedYear: decodeURIComponent(parts[0]), selectedCar: decodeURIComponent(parts[1]), selectedDate: null };
  } else {
    return { level: 'missions', selectedYear: decodeURIComponent(parts[0]), selectedCar: decodeURIComponent(parts[1]), selectedDate: decodeURIComponent(parts[2]) };
  }
}

/**
 * Update hash from navigation state - call this IMMEDIATELY when navigating
 */
function updateHashFromState(nav) {
  const { level, selectedYear, selectedCar, selectedDate } = nav;

  if (level === 'cars' && selectedYear) {
    window.location.hash = `/${encodeURIComponent(selectedYear)}`;
  } else if (level === 'dates' && selectedYear && selectedCar) {
    window.location.hash = `/${encodeURIComponent(selectedYear)}/${encodeURIComponent(selectedCar)}`;
  } else if (level === 'missions' && selectedYear && selectedCar && selectedDate) {
    window.location.hash = `/${encodeURIComponent(selectedYear)}/${encodeURIComponent(selectedCar)}/${encodeURIComponent(selectedDate)}`;
  } else {
    window.location.hash = '';
  }
}

/**
 * State indicator component for rosbag processing status
 */
function StateIndicator({ state, progress, progressMessage }) {
  switch (state) {
    case 'pending':
      return (
        <span className="flex items-center gap-1 text-slate-400 text-xs font-medium bg-slate-500/20 px-2 py-0.5 rounded">
          Pending
        </span>
      );
    case 'processing':
      return (
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1 text-blue-400 text-xs font-medium bg-blue-400/10 px-2 py-0.5 rounded">
            <span className="animate-pulse">Processing...</span>
            {progress != null && <span>{progress}%</span>}
          </div>
          {/* Progress bar */}
          <div className="w-12 h-1 bg-slate-600 rounded-full overflow-hidden">
            <div
              className="h-full bg-blue-400 transition-all duration-300"
              style={{ width: `${progress || 0}%` }}
            />
          </div>
        </div>
      );
    case 'ready':
      return (
        <span className="flex items-center gap-1 text-green-400 text-xs font-bold bg-green-400/10 px-2 py-0.5 rounded">
          READY
        </span>
      );
    case 'failed':
      return (
        <span className="flex items-center gap-1 text-red-400 text-xs font-bold bg-red-400/10 px-2 py-0.5 rounded cursor-pointer hover:bg-red-400/20">
          FAILED
        </span>
      );
    default:
      return (
        <span className="flex items-center gap-1 text-slate-400 text-xs font-medium bg-slate-500/20 px-2 py-0.5 rounded">
          {state || 'Unknown'}
        </span>
      );
  }
}

/**
 * Hierarchical tree view for rosbags with hash-based routing
 * Displays: Year → Car → TrackDate → Mission → Rosbag files
 * URL format: #/year/car/date
 * Supports browser back/forward button
 */
function RosbagTree({ rosbags, selectedRosbag, onRosbagSelect, onDownload, onShowError, onRefresh }) {
  // Navigation state derived from URL hash
  const [navigation, setNavigation] = useState(getStateFromHash);

  // Track expanded missions for collapsible behavior
  const [expandedMissions, setExpandedMissions] = useState(new Set());

  // Track expanded finished statuses for collapsible behavior
  const [expandedFinishedStatuses, setExpandedFinishedStatuses] = useState(new Set());

  // View filter: 'size' (default) or 'time'
  const [viewFilter, setViewFilter] = useState('size');

  // Build hierarchical tree structure from flat rosbag list
  const tree = buildRosbagTree(rosbags);
  const years = getSortedYears(tree);

  /**
   * Listen for hash changes (browser back/forward buttons)
   */
  useEffect(() => {
    const handleHashChange = () => {
      setNavigation(getStateFromHash());
    };

    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  /**
   * Toggle expand/collapse for a mission folder
   */
  const toggleMission = (missionId) => {
    setExpandedMissions(prev => {
      const next = new Set(prev);
      if (next.has(missionId)) {
        next.delete(missionId);
      } else {
        next.add(missionId);
      }
      return next;
    });
  };

  /**
   * Check if a mission is expanded
   */
  const isMissionExpanded = (missionId) => expandedMissions.has(missionId);

  /**
   * Toggle expand/collapse for a finished status folder
   */
  const toggleFinishedStatus = (finishedStatusId) => {
    setExpandedFinishedStatuses(prev => {
      const next = new Set(prev);
      if (next.has(finishedStatusId)) {
        next.delete(finishedStatusId);
      } else {
        next.add(finishedStatusId);
      }
      return next;
    });
  };

  /**
   * Check if a finished status is expanded
   */
  const isFinishedStatusExpanded = (finishedStatusId) => expandedFinishedStatuses.has(finishedStatusId);

  /**
    * Drill down to year level
    */
  const drillDownToYear = (year) => {
    const newNav = {
      level: 'cars',
      selectedYear: year,
      selectedCar: null,
      selectedDate: null,
    };
    updateHashFromState(newNav);
    setNavigation(newNav);
  };

  /**
    * Drill down to car level
    */
  const drillDownToCar = (car) => {
    const newNav = {
      ...navigation,
      level: 'dates',
      selectedCar: car,
      selectedDate: null,
    };
    updateHashFromState(newNav);
    setNavigation(newNav);
  };

  /**
    * Drill down to date level
    */
  const drillDownToDate = (date) => {
    const newNav = {
      ...navigation,
      level: 'missions',
      selectedDate: date,
    };
    updateHashFromState(newNav);
    setNavigation(newNav);
  };

  /**
    * Go back to previous level (uses browser back via hash)
    */
  const goBack = () => {
    const { level, selectedYear, selectedCar } = navigation;

    if (level === 'cars') {
      window.location.hash = '';
      setNavigation({ level: 'years', selectedYear: null, selectedCar: null, selectedDate: null });
    } else if (level === 'dates') {
      window.location.hash = `/${encodeURIComponent(selectedYear)}`;
      setNavigation({ level: 'cars', selectedYear, selectedCar: null, selectedDate: null });
    } else if (level === 'missions') {
      window.location.hash = `/${encodeURIComponent(selectedYear)}/${encodeURIComponent(selectedCar)}`;
      setNavigation({ level: 'dates', selectedYear, selectedCar, selectedDate: null });
    }
  };

  /**
   * Render back button when not at years level
   */
  const renderBackButton = () => {
    if (navigation.level === 'years') return null;

    return (
      <div className="flex items-center gap-2 mb-4">
          <div
            className="flex items-center gap-3 rounded-lg p-3 cursor-pointer transition-colors hover:bg-[#16202a] flex-1"
            onClick={goBack}
          >
            <span className="material-symbols-outlined text-[#92adc9] text-[18px]">
              arrow_back
            </span>
            <span className="text-[#92adc9] text-sm font-medium">Back</span>
          </div>
          {onRefresh && (
            <button
              onClick={onRefresh}
              className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-[#16202a] transition-colors"
              title="Refresh rosbag list"
            >
              <span className="material-symbols-outlined text-[18px]">refresh</span>
            </button>
          )}
      </div>
    );
  };

  /**
   * Render header with refresh button at years level
   */
  const renderYearsHeader = () => {
    if (navigation.level !== 'years' || !onRefresh) return null;

    return (
      <div className="flex justify-end mb-2 px-2">
        <button
          onClick={onRefresh}
          className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-[#16202a] transition-colors"
          title="Refresh rosbag list"
        >
          <span className="material-symbols-outlined text-[20px]">refresh</span>
        </button>
      </div>
    );
  };

  /**
    * Render breadcrumb showing current path with clickable navigation
    * Format: Year > Car > TrackDay (each part navigates to that level)
    */
  const renderBreadcrumb = () => {
    if (navigation.level === 'years') return null;

    return (
      <div className="flex items-center gap-2 px-4 mb-4 text-[#92adc9]">
        {navigation.selectedYear && (
          <div className="flex items-center">
            <button
              className="flex items-center gap-2 text-sm font-medium cursor-pointer hover:text-white transition-colors"
              onClick={() => window.location.hash = ''}
            >
              <span>{navigation.selectedYear}</span>
            </button>
          </div>
        )}

        {navigation.selectedCar && (
          <div className="flex items-center">
            <span className="material-symbols-outlined text-[14px]">chevron_right</span>
            <button
              className="flex items-center gap-2 text-sm font-medium cursor-pointer hover:text-white transition-colors"
              onClick={() => window.location.hash = `/${encodeURIComponent(navigation.selectedYear)}`}
            >
              <span>{navigation.selectedCar}</span>
            </button>
          </div>
        )}

        {navigation.selectedDate && (
          <div className="flex items-center">
            <span className="material-symbols-outlined text-[14px]">chevron_right</span>
            <button
              className="flex items-center gap-2 text-sm font-medium cursor-pointer hover:text-white transition-colors"
              onClick={() => window.location.hash = `/${encodeURIComponent(navigation.selectedYear)}/${encodeURIComponent(navigation.selectedCar)}`}
            >
              <span>{navigation.selectedDate}</span>
            </button>
          </div>
        )}
      </div>
    );
  };

  /**
   * Render year level (all years)
   */
  const renderYearsLevel = () => {
    return (
      <div className="space-y-1">
        {years.map(year => {
          const cars = getSortedCars(tree[year]);
          const totalTrackDays = countTrackDaysInYear(tree[year]);

          return (
            <div key={year}>
              {/* Year Folder */}
              <div
                className="flex items-center gap-4 rounded-lg p-3 cursor-pointer transition-colors hover:bg-[#16202a]"
                onClick={() => drillDownToYear(year)}
              >
                <div className="flex items-center justify-center rounded bg-[#233648] shrink-0 size-9">
                  <span className="material-symbols-outlined text-white text-[20px]">
                    calendar_month
                  </span>
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-white text-sm font-medium truncate">
                    {year}
                  </p>
                  <p className="text-[#92adc9] text-xs">
                    {totalTrackDays} {totalTrackDays === 1 ? 'Track Day' : 'Track Days'}
                  </p>
                </div>
                <span className="material-symbols-outlined text-slate-400 text-[18px]">
                  chevron_right
                </span>
              </div>
            </div>
          );
        })}
      </div>
    );
  };

  /**
   * Render car level (all cars for selected year)
   */
  const renderCarsLevel = () => {
    if (!navigation.selectedYear) return null;

    const yearData = tree[navigation.selectedYear];
    const cars = getSortedCars(yearData);
    const totalTrackDays = countTrackDaysInYear(yearData);

    return (
      <div className="space-y-1">
        {/* Breadcrumb already shows: Year > Track Days info */}
        {cars.map(car => {
          const dates = getSortedTrackDates(yearData[car]);
          const trackDays = countTrackDaysForCar(yearData[car]);

          return (
            <div key={car}>
              {/* Car Folder */}
              <div
                className="flex items-center gap-4 rounded-lg p-3 cursor-pointer transition-colors hover:bg-[#16202a]"
                onClick={() => drillDownToCar(car)}
              >
                <div className="flex items-center justify-center rounded bg-[#233648] shrink-0 size-9">
                  <span className="material-symbols-outlined text-white text-[18px]">
                    directions_car
                  </span>
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-white text-sm font-medium truncate">
                    {car}
                  </p>
                  <p className="text-[#92adc9] text-xs">
                    {trackDays} {trackDays === 1 ? 'Track Day' : 'Track Days'}
                  </p>
                </div>
                <span className="material-symbols-outlined text-slate-400 text-[18px]">
                  chevron_right
                </span>
              </div>
            </div>
          );
        })}
      </div>
    );
  };

  /**
   * Render track date level (all dates for selected car)
   */
  const renderDatesLevel = () => {
    if (!navigation.selectedYear || !navigation.selectedCar) return null;

    const carData = tree[navigation.selectedYear][navigation.selectedCar];
    const dates = getSortedTrackDates(carData);

    return (
      <div className="space-y-1">
        {dates.map(date => {
          const missions = getSortedMissions(carData[date]);
          const missionCount = missions.length;

          return (
            <div key={date || 'no-date'}>
              {/* Track Date Folder */}
              <div
                className="flex items-center gap-4 rounded-lg p-3 cursor-pointer transition-colors hover:bg-[#16202a]"
                onClick={() => drillDownToDate(date)}
              >
                <div className="flex items-center justify-center rounded bg-[#233648] shrink-0 size-9">
                  <span className="material-symbols-outlined text-white text-[18px]">
                    event
                  </span>
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-white text-sm font-medium truncate">
                    {date || 'Unknown Date'}
                  </p>
                  <p className="text-[#92adc9] text-xs">
                    {missionCount} {missionCount === 1 ? 'mission' : 'missions'}
                  </p>
                </div>
                <span className="material-symbols-outlined text-slate-400 text-[18px]">
                  chevron_right
                </span>
              </div>
            </div>
          );
        })}
      </div>
    );
  };

  /**
   * Render mission level (all missions for selected date with finished status sub-folders)
   */
  const renderMissionsLevel = () => {
    if (!navigation.selectedYear || !navigation.selectedCar || !navigation.selectedDate) return null;

    const dateData = tree[navigation.selectedYear][navigation.selectedCar][navigation.selectedDate];
    const missions = getSortedMissions(dateData);

    return (
      <div className="space-y-1">
        {/* View filter toggle */}
        <div className="flex justify-end mt-3 mb-4 px-1">
          <div className="flex rounded-md overflow-hidden border border-[#324d67]">
            <button
              onClick={() => setViewFilter('size')}
              className={`px-2.5 py-1 text-xs font-medium transition-colors ${
                viewFilter === 'size'
                  ? 'bg-[#233648] text-white'
                  : 'text-[#92adc9] hover:text-white'
              }`}
            >
              Size
            </button>
            <button
              onClick={() => setViewFilter('time')}
              className={`px-2.5 py-1 text-xs font-medium transition-colors ${
                viewFilter === 'time'
                  ? 'bg-[#233648] text-white'
                  : 'text-[#92adc9] hover:text-white'
              }`}
            >
              Time
            </button>
          </div>
        </div>

        {missions.map(mission => {
          const missionId = `mission-${navigation.selectedYear}-${navigation.selectedCar}-${navigation.selectedDate}-${mission}`;
          const expanded = isMissionExpanded(missionId);
          const missionData = dateData[mission];
          const finishedStatuses = getSortedFinishedStatuses(missionData);

          // Count total rosbags across all finished statuses
          const totalCount = finishedStatuses.reduce((sum, status) => {
            return sum + (missionData[status]?.length || 0);
          }, 0);

          const displayName = getMissionDisplayName(mission);

          return (
            <div key={missionId}>
              {/* Mission Folder with single expand/collapse icon */}
              <div
                className={`flex items-center gap-4 rounded-lg p-3 cursor-pointer transition-colors ${
                  expanded ? 'bg-[#16202a] border border-[#324d67]' : 'hover:bg-[#16202a]'
                }`}
                onClick={() => toggleMission(missionId)}
              >
                <div className="flex items-center justify-center rounded bg-[#233648] shrink-0 size-8">
                  <span className="material-symbols-outlined text-white text-[18px]">
                    {expanded ? 'expand_more' : 'chevron_right'}
                  </span>
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-white text-sm font-medium truncate">
                    {displayName} ({totalCount})
                  </p>
                </div>
              </div>

              {/* Finished Status Folders (collapsible - only show when mission expanded) */}
              {expanded && (
                <div className="ml-8 mt-1 space-y-1 pl-4 border-l border-[#324d67]/50">
                  {finishedStatuses.map(status => {
                    const statusId = `${missionId}-${status}`;
                    const statusExpanded = isFinishedStatusExpanded(statusId);
                    const sortFn = viewFilter === 'time' ? sortRosbagsByTime : sortRosbagsBySize;
                    const rosbagList = sortFn(missionData[status] || []);
                    const count = rosbagList.length;
                    const isFinished = status === 'Finished';

                    return (
                      <div key={statusId}>
                        {/* Finished Status Folder */}
                        <div
                          className={`flex items-center gap-4 rounded-lg p-2.5 cursor-pointer transition-colors ${
                            statusExpanded ? 'bg-[#16202a] border border-[#324d67]' : 'hover:bg-[#16202a]'
                          }`}
                          onClick={() => toggleFinishedStatus(statusId)}
                        >
                          <div className={`flex items-center justify-center rounded shrink-0 size-7 ${
                            isFinished ? 'bg-green-900/30' : 'bg-red-900/30'
                          }`}>
                            <span className={`material-symbols-outlined text-[16px] ${
                              isFinished ? 'text-green-400' : 'text-red-400'
                            }`}>
                              {statusExpanded ? 'expand_more' : (isFinished ? 'check_circle' : 'cancel')}
                            </span>
                          </div>
                          <div className="flex-1 min-w-0">
                            <p className={`text-xs font-medium truncate ${
                              isFinished ? 'text-green-400' : 'text-red-400'
                            }`}>
                              {status} ({count})
                            </p>
                          </div>
                        </div>

                        {/* Rosbag Files (collapsible - only show when status expanded, sorted by size) */}
                        {statusExpanded && (
                          <div className="ml-4 mt-1 space-y-1 pl-3 border-l border-[#324d67]/50">
                            {rosbagList.length > 0 ? (
                              rosbagList.map(rosbag => renderRosbag(rosbag))
                            ) : (
                              <div className="p-3 text-slate-500 text-xs italic">
                                No rosbags
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>
    );
  };

  /**
   * Render a rosbag file node
   */
  const renderRosbag = (rosbag) => {
    const isSelected = selectedRosbag?.id === rosbag.id;
    const isFailed = rosbag.state === 'failed';

    const handleClick = () => {
      if (isFailed && onShowError) {
        onShowError(rosbag.error_message || 'Unknown error occurred during processing', rosbag.id);
      } else {
        onRosbagSelect(rosbag);
      }
    };

    return (
      <div
        key={rosbag.id}
        className={`flex items-center gap-4 rounded-lg p-3 cursor-pointer transition-colors group ${
          isSelected
            ? 'bg-[#1380ec]/10 border border-[#1380ec]/30'
            : isFailed
            ? 'hover:bg-red-900/20 border border-transparent'
            : 'hover:bg-[#16202a] border border-transparent'
        }`}
        onClick={handleClick}
      >
        <div className={`flex items-center justify-center rounded shrink-0 size-9 ${
          isSelected ? 'bg-[#1380ec]' : isFailed ? 'bg-red-900/30' : 'bg-[#233648] group-hover:bg-[#2c4257]'
        }`}>
          <span className="material-symbols-outlined text-white text-[18px]">
            {isFailed ? 'error' : 'terminal'}
          </span>
        </div>
        <div className="flex flex-col min-w-0 flex-1">
          <p className="text-white text-sm font-medium truncate">
            {rosbag.filename}
          </p>
          <div className="flex items-center gap-2 mt-1">
            <span className="text-[#92adc9] text-xs">
              {viewFilter === 'time' ? formatRosbagTime(rosbag.rosbag_date) : formatFileSize(rosbag.total_size)}
            </span>
            <StateIndicator
              state={rosbag.state || 'pending'}
              progress={rosbag.progress}
              progressMessage={rosbag.progress_message}
            />
          </div>
        </div>
        {/* Download button (visible on hover or when selected, hidden for failed) */}
        {!isFailed && (
          <button
            className={`material-symbols-outlined text-[18px] transition-colors ${
              isSelected ? 'text-primary' : 'text-slate-400 hover:text-primary opacity-0 group-hover:opacity-100'
            }`}
            onClick={(e) => {
              e.stopPropagation(); // Prevent triggering selection
              onDownload(rosbag);
            }}
            title="Download rosbag"
          >
            download
          </button>
        )}
        {/* Error info icon for failed rosbags */}
        {isFailed && (
          <span
            className="material-symbols-outlined text-[18px] text-red-400 opacity-0 group-hover:opacity-100"
            title="Click to see error details"
          >
            info
          </span>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-1">
      {years.length === 0 ? (
        <div className="text-center py-8">
          <span className="material-symbols-outlined text-slate-500 text-[48px] mb-2">
            folder_off
          </span>
          <p className="text-slate-400 text-sm">No rosbags uploaded yet</p>
        </div>
      ) : (
        <>
          {renderYearsHeader()}
          {renderBackButton()}
          {renderBreadcrumb()}
          {navigation.level === 'years' && renderYearsLevel()}
          {navigation.level === 'cars' && renderCarsLevel()}
          {navigation.level === 'dates' && renderDatesLevel()}
          {navigation.level === 'missions' && renderMissionsLevel()}
        </>
      )}
    </div>
  );
}

export default RosbagTree;