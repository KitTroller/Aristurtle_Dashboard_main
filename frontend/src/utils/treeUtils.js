/**
 * Utility functions for building and managing hierarchical tree structure
 * for rosbag data organized by: Year → Car → TrackDate → Mission → Rosbags
 */

/**
 * Parse rosbag date from ISO string to Date object
 * @param {string} isoString - ISO date string (YYYY-MM-DDTHH:MM:SS)
 * @returns {Date|null} Date object or null if parsing fails
 */
export function parseRosbagDate(isoString) {
  if (!isoString) return null;
  try {
    return new Date(isoString);
  } catch {
    return null;
  }
}

/**
 * Format track date as "DD MONTH YYYY" (e.g., "12 July 2025")
 * @param {string} isoString - ISO date string from rosbag
 * @returns {string} Formatted date string or empty string
 */
export function formatTrackDate(isoString) {
  const date = parseRosbagDate(isoString);
  if (!date) return '';

  const day = date.getDate();
  const month = date.toLocaleString('en-US', { month: 'long' }); // Full month name
  const year = date.getFullYear();

  return `${day} ${month} ${year}`;
}

/**
 * Parse track date to get sortable date object
 * @param {string} formattedDate - Formatted date string "DD MONTH YYYY"
 * @returns {Date|null} Date object for sorting
 */
export function parseTrackDateForSort(formattedDate) {
  // Parse "DD MONTH YYYY" format
  const months = {
    'january': 0, 'february': 1, 'march': 2, 'april': 3, 'may': 4, 'june': 5,
    'july': 6, 'august': 7, 'september': 8, 'october': 9, 'november': 10, 'december': 11
  };

  const parts = formattedDate.toLowerCase().split(' ');
  if (parts.length !== 3) return null;

  const day = parseInt(parts[0], 10);
  const monthName = parts[1];
  const year = parseInt(parts[2], 10);

  const monthIndex = months[monthName];
  if (monthIndex === undefined) return null;

  return new Date(year, monthIndex, day);
}

/**
 * Get month weight for sorting - August at top (0), September at bottom (within same year)
 * This creates reverse chronological order where August comes before September
 * @param {Date} date - Date object
 * @returns {Object} Object with year and month weight for sorting
 */
function getDateSortKey(date) {
  const month = date.getMonth(); // 0-indexed (0 = January)
  const year = date.getFullYear();

  // Invert month order within year: August (7) comes first, September (8) comes last
  // For August: weight = 12 - 7 = 5
  // For September: weight = 12 - 8 = 4
  // This means August dates sort before September dates
  const monthWeight = 11 - month; // August (7) → 4, September (8) → 3

  return { year, monthWeight, date };
}

/**
 * Transform flat array of rosbags into hierarchical tree structure
 * @param {Array} rosbags - Flat array of rosbag objects from backend
 * @returns {Object} Hierarchical tree: { year: { car: { trackDate: { mission: { finishedStatus: [rosbags] } } } } }
 */
export function buildRosbagTree(rosbags) {
  const tree = {};

  rosbags.forEach(rosbag => {
    const year = rosbag.academic_year || 'Uncategorized';
    const car = rosbag.car || 'Unknown Car';
    const trackDate = formatTrackDate(rosbag.rosbag_date);
    const mission = rosbag.mission_type || 'unknown';
    const finishedStatus = rosbag.finished_status ? 'Finished' : 'Not Finished';

    // Initialize nested structure if doesn't exist
    if (!tree[year]) {
      tree[year] = {};
    }
    if (!tree[year][car]) {
      tree[year][car] = {};
    }
    if (!tree[year][car][trackDate]) {
      tree[year][car][trackDate] = {};
    }
    if (!tree[year][car][trackDate][mission]) {
      tree[year][car][trackDate][mission] = {};
    }
    if (!tree[year][car][trackDate][mission][finishedStatus]) {
      tree[year][car][trackDate][mission][finishedStatus] = [];
    }

    // Add rosbag to appropriate location
    tree[year][car][trackDate][mission][finishedStatus].push(rosbag);
  });

  return tree;
}

/**
 * Get sorted list of academic years (most recent first)
 * @param {Object} tree - Hierarchical tree structure
 * @returns {Array} Sorted array of year strings
 */
export function getSortedYears(tree) {
  return Object.keys(tree).sort((a, b) => {
    // Put "Uncategorized" at the end
    if (a === 'Uncategorized') return 1;
    if (b === 'Uncategorized') return -1;
    // Sort years in descending order (most recent first)
    return b.localeCompare(a);
  });
}

/**
 * Get sorted list of cars (alphabetically)
 * @param {Object} yearData - Cars object from tree[year]
 * @returns {Array} Sorted array of car strings
 */
export function getSortedCars(yearData) {
  return Object.keys(yearData).sort((a, b) => {
    // Put "Unknown Car" at the end
    if (a === 'Unknown Car') return 1;
    if (b === 'Unknown Car') return -1;
    return a.localeCompare(b);
  });
}

/**
 * Get sorted list of track dates within a car
 * Sorts by: Year (desc) → Month (desc) → Day (desc)
 * Example: 19 August 2025 > 18 August 2025 > 18 July 2025 > 18 December 2024
 * @param {Object} carData - Track dates object from tree[year][car]
 * @returns {Array} Sorted array of track date strings (most recent first)
 */
export function getSortedTrackDates(carData) {
  const trackDates = Object.keys(carData);

  return trackDates.sort((a, b) => {
    // Handle special cases
    const aIsEmpty = !a || a === '';
    const bIsEmpty = !b || b === '';

    if (aIsEmpty && bIsEmpty) return 0;
    if (aIsEmpty) return 1; // Empty dates at the end
    if (bIsEmpty) return -1;

    // Parse dates for comparison
    const dateA = parseTrackDateForSort(a);
    const dateB = parseTrackDateForSort(b);

    if (!dateA && !dateB) return 0;
    if (!dateA) return 1;
    if (!dateB) return -1;

    // Sort by Year desc, Month desc, Day desc (most recent first)
    if (dateB.getFullYear() !== dateA.getFullYear()) {
      return dateB.getFullYear() - dateA.getFullYear();
    }
    if (dateB.getMonth() !== dateA.getMonth()) {
      return dateB.getMonth() - dateA.getMonth();
    }
    return dateB.getDate() - dateA.getDate();
  });
}

/**
 * Get sorted list of missions (predefined order)
 * @param {Object} carData - Missions object from tree[year][car][trackDate]
 * @returns {Array} Sorted array of mission strings
 */
export function getSortedMissions(missionData) {
  // Predefined order for known missions
  const missionOrder = ['autoX', 'acceleration', 'trackDrive', 'inspection', 'skidpad'];

  const missions = Object.keys(missionData);

  return missions.sort((a, b) => {
    const indexA = missionOrder.indexOf(a);
    const indexB = missionOrder.indexOf(b);

    // If both are in the predefined order, sort by order
    if (indexA !== -1 && indexB !== -1) {
      return indexA - indexB;
    }

    // If only one is in predefined order, it comes first
    if (indexA !== -1) return -1;
    if (indexB !== -1) return 1;

    // For unknown missions, sort alphabetically
    return a.localeCompare(b);
  });
}

/**
 * Get sorted list of finished statuses ("Finished" first, then "Not Finished")
 * Always returns both statuses for consistent UI
 * @param {Object} missionData - Finished status object from tree[year][car][trackDate][mission]
 * @returns {Array} Array of finished status strings in order
 */
export function getSortedFinishedStatuses(missionData) {
  // Always return both in fixed order for consistent UI
  return ['Finished', 'Not Finished'];
}

/**
 * Sort rosbags within a mission by file size (largest first)
 * @param {Array} rosbagList - Array of rosbag objects
 * @returns {Array} Sorted array of rosbags (largest first)
 */
export function sortRosbagsBySize(rosbagList) {
  return [...rosbagList].sort((a, b) => {
    // Sort descending: largest file size first
    return b.total_size - a.total_size;
  });
}

/**
 * Sort rosbags within a mission by recording time (latest first)
 * @param {Array} rosbagList - Array of rosbag objects
 * @returns {Array} Sorted array of rosbags (latest recording time first)
 */
export function sortRosbagsByTime(rosbagList) {
  return [...rosbagList].sort((a, b) => {
    const dateA = a.rosbag_date ? new Date(a.rosbag_date).getTime() : 0;
    const dateB = b.rosbag_date ? new Date(b.rosbag_date).getTime() : 0;
    return dateB - dateA;
  });
}

/**
 * Format rosbag recording time as HH:MM
 * @param {string} isoString - ISO date string (e.g., "2025-10-13T12:19:31")
 * @returns {string} Formatted time (e.g., "12:19") or empty string
 */
export function formatRosbagTime(isoString) {
  if (!isoString) return '';
  try {
    const date = new Date(isoString);
    const hours = String(date.getHours()).padStart(2, '0');
    const minutes = String(date.getMinutes()).padStart(2, '0');
    return `${hours}:${minutes}`;
  } catch {
    return '';
  }
}

/**
 * Count rosbags in a mission node (direct count of array)
 * @param {Array} missionNode - Array of rosbags at mission level
 * @returns {number} Number of rosbags
 */
export function countMissionRosbags(missionNode) {
  if (Array.isArray(missionNode)) {
    return missionNode.length;
  }
  return 0;
}

/**
 * Count total track days across all cars in a year
 * @param {Object} yearData - Year data object with cars
 * @returns {number} Total count of unique track dates across all cars
 */
export function countTrackDaysInYear(yearData) {
  let totalTrackDays = 0;
  Object.values(yearData).forEach(carData => {
    Object.keys(carData).forEach(date => {
      totalTrackDays++;
    });
  });
  return totalTrackDays;
}

/**
 * Count total track days for a specific car
 * @param {Object} carData - Car data object with track dates
 * @returns {number} Count of track dates for this car
 */
export function countTrackDaysForCar(carData) {
  return Object.keys(carData).length;
}

/**
 * Get current academic year based on today's date
 * Academic year starts September 1st
 * @returns {string} Current academic year (e.g., "2024-2025")
 */
export function getCurrentAcademicYear() {
  const today = new Date();
  const year = today.getFullYear();
  const month = today.getMonth(); // 0-indexed (0 = January)

  // If before September (month < 8), we're in the previous academic year
  if (month < 8) {
    return `${year - 1}-${year}`;
  }

  return `${year}-${year + 1}`;
}

/**
 * Format file size in human-readable format
 * @param {number} bytes - File size in bytes
 * @returns {string} Formatted size (e.g., "1.5 GB")
 */
export function formatFileSize(bytes) {
  if (!bytes || bytes === 0) return '0 B';

  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const k = 1024;
  const i = Math.floor(Math.log(bytes) / Math.log(k));

  return `${(bytes / Math.pow(k, i)).toFixed(1)} ${units[i]}`;
}

/**
 * Format date/time in readable format
 * @param {string} isoString - ISO date string
 * @returns {string} Formatted date (e.g., "12:30" or "Jan 5")
 */
export function formatDateTime(isoString) {
  if (!isoString) return '';

  const date = new Date(isoString);
  const today = new Date();

  // If today, show time
  if (date.toDateString() === today.toDateString()) {
    return date.toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    });
  }

  // Otherwise show date
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric'
  });
}

/**
 * Get icon name for mission type
 * @param {string} missionType - Mission type
 * @returns {string} Material Symbol icon name
 */
export function getMissionIcon(missionType) {
  const iconMap = {
    'autoX': 'smart_toy',
    'acceleration': 'speed',
    'trackDrive': 'route',
    'inspection': 'search',
    'skidpad': 'sync',
  };

  return iconMap[missionType] || 'folder';
}
