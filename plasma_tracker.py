#!/usr/bin/env python3
"""
CyTOF Plasma Tracker

This tool parses tab-separated log files to track when the plasma is on/off.
- "RFG has ignited a plasma" indicates plasma start
- "Plasma stop sequence has been finished successfully" indicates plasma stop
"""

import re
import sys
import glob
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Tuple, Optional, Dict
import argparse


class PlasmaEvent:
    """Represents a plasma event (start or stop)"""
    
    def __init__(self, timestamp: datetime, event_type: str, line_number: int, source_file: str = ""):
        self.timestamp = timestamp
        self.event_type = event_type  # "start" or "stop"
        self.line_number = line_number
        self.source_file = source_file
    
    def __str__(self):
        file_info = f" [{Path(self.source_file).name}]" if self.source_file else ""
        return f"{self.timestamp.strftime('%Y/%m/%d %H:%M:%S.%f')[:-3]} - Plasma {self.event_type.upper()}{file_info}"


class PlasmaSession:
    """Represents a plasma session with start and optional end times"""
    
    def __init__(self, start_event: PlasmaEvent, end_event: Optional[PlasmaEvent] = None):
        self.start_event = start_event
        self.end_event = end_event
    
    @property
    def duration(self) -> Optional[timedelta]:
        """Calculate session duration if both start and end are available"""
        if self.end_event:
            return self.end_event.timestamp - self.start_event.timestamp
        return None
    
    @property
    def is_complete(self) -> bool:
        """Check if session has both start and end events"""
        return self.end_event is not None
    
    def __str__(self):
        start_time = self.start_event.timestamp.strftime('%Y/%m/%d %H:%M:%S')
        if self.end_event:
            end_time = self.end_event.timestamp.strftime('%Y/%m/%d %H:%M:%S')
            duration = self.duration
            duration_str = f"{duration.total_seconds():.1f}s" if duration else "N/A"
            return f"Session: {start_time} -> {end_time} (Duration: {duration_str})"
        else:
            return f"Session: {start_time} -> ONGOING"


class PlasmaTracker:
    """Main class for parsing logs and tracking plasma status"""
    
    def __init__(self):
        self.events: List[PlasmaEvent] = []
        self.sessions: List[PlasmaSession] = []
        self.file_stats: Dict[str, dict] = {}  # Per-file statistics
    
    def parse_log_file(self, log_file_path: str) -> int:
        """Parse a single log file and extract plasma events"""
        log_path = Path(log_file_path)
        if not log_path.exists():
            raise FileNotFoundError(f"Log file not found: {log_file_path}")
        
        # Patterns to match plasma events
        plasma_start_pattern = r"RFG has ignited a plasma"
        plasma_stop_pattern = r"Plasma stop sequence has been finished successfully"
        
        # Timestamp pattern (YYYY/MM/DD HH:MM:SS.mmm)
        timestamp_pattern = r"(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d{3})"
        
        events_found = 0
        file_events = []
        
        try:
            with open(log_path, 'r', encoding='utf-8') as file:
                for line_number, line in enumerate(file, 1):
                    line = line.strip()
                    if not line:
                        continue
                    
                    # Extract timestamp
                    timestamp_match = re.match(timestamp_pattern, line)
                    if not timestamp_match:
                        continue
                    
                    timestamp_str = timestamp_match.group(1)
                    try:
                        timestamp = datetime.strptime(timestamp_str, '%Y/%m/%d %H:%M:%S.%f')
                    except ValueError:
                        continue
                    
                    # Check for plasma events
                    if re.search(plasma_start_pattern, line):
                        event = PlasmaEvent(timestamp, "start", line_number, str(log_path))
                        self.events.append(event)
                        file_events.append(event)
                        events_found += 1
                    elif re.search(plasma_stop_pattern, line):
                        event = PlasmaEvent(timestamp, "stop", line_number, str(log_path))
                        self.events.append(event)
                        file_events.append(event)
                        events_found += 1
        
        except (UnicodeDecodeError, PermissionError) as e:
            print(f"Warning: Could not read {log_path.name}: {e}")
            return 0
        
        # Store per-file statistics
        self.file_stats[str(log_path)] = {
            'events': file_events,
            'event_count': events_found,
            'file_size': log_path.stat().st_size if log_path.exists() else 0
        }
        
        return events_found
    
    def parse_log_folder(self, folder_path: str) -> None:
        """Parse all log files in a folder"""
        folder = Path(folder_path)
        if not folder.exists():
            raise FileNotFoundError(f"Folder not found: {folder_path}")
        
        if not folder.is_dir():
            raise ValueError(f"Path is not a directory: {folder_path}")
        
        # Find all log files - prioritize SysLog.txt as the active log
        log_files = []
        
        # Check for active log first
        active_log = folder / "SysLog.txt"
        if active_log.exists():
            log_files.append(str(active_log))
        
        # Find all dated log files and sort them chronologically
        pattern = str(folder / "SysLog.*.txt")
        dated_files = glob.glob(pattern)
        dated_files.sort()  # This should sort chronologically due to date format
        
        # Add dated files to the list (excluding SysLog.txt if it matches the pattern)
        for file_path in dated_files:
            if not file_path.endswith("SysLog.txt"):
                log_files.append(file_path)
        
        if not log_files:
            raise ValueError(f"No log files found in {folder_path}")
        
        print(f"Found {len(log_files)} log files to process...")
        
        # Parse each file
        total_events = 0
        for log_file in log_files:
            file_name = Path(log_file).name
            print(f"  Processing {file_name}...", end="")
            events_count = self.parse_log_file(log_file)
            total_events += events_count
            print(f" {events_count} events found")
        
        print(f"Total events found across all files: {total_events}")
        
        # Sort all events chronologically
        self.events.sort(key=lambda event: event.timestamp)
    
    def analyze_sessions(self) -> None:
        """Analyze events to create plasma sessions"""
        self.sessions = []
        current_session = None
        
        for event in self.events:
            if event.event_type == "start":
                # If there's an ongoing session without an end, close it implicitly
                if current_session and not current_session.is_complete:
                    self.sessions.append(current_session)
                
                # Start a new session
                current_session = PlasmaSession(event)
            
            elif event.event_type == "stop":
                if current_session and not current_session.is_complete:
                    # End the current session
                    current_session.end_event = event
                    self.sessions.append(current_session)
                    current_session = None
                else:
                    # Stop event without corresponding start - create a session anyway
                    orphan_session = PlasmaSession(
                        PlasmaEvent(event.timestamp, "start", event.line_number, event.source_file),
                        event
                    )
                    self.sessions.append(orphan_session)
        
        # If there's an ongoing session, add it to the list
        if current_session:
            self.sessions.append(current_session)
    
    def get_summary_stats(self) -> dict:
        """Generate summary statistics"""
        total_sessions = len(self.sessions)
        complete_sessions = [s for s in self.sessions if s.is_complete]
        ongoing_sessions = [s for s in self.sessions if not s.is_complete]
        
        total_plasma_time = timedelta(0)
        if complete_sessions:
            total_plasma_time = sum((s.duration for s in complete_sessions), timedelta(0))
        
        avg_session_duration = None
        if complete_sessions:
            avg_duration_seconds = total_plasma_time.total_seconds() / len(complete_sessions)
            avg_session_duration = timedelta(seconds=avg_duration_seconds)
        
        return {
            'total_sessions': total_sessions,
            'complete_sessions': len(complete_sessions),
            'ongoing_sessions': len(ongoing_sessions),
            'total_plasma_time': total_plasma_time,
            'average_session_duration': avg_session_duration,
            'first_event': self.events[0] if self.events else None,
            'last_event': self.events[-1] if self.events else None
        }
    
    def print_summary(self) -> None:
        """Print a summary of plasma tracking results"""
        if not self.events:
            print("No plasma events found in the log file.")
            return
        
        stats = self.get_summary_stats()
        
        print("=" * 60)
        print("CYTOF PLASMA TRACKER SUMMARY")
        print("=" * 60)
        print(f"Total Events Found: {len(self.events)}")
        print(f"Total Sessions: {stats['total_sessions']}")
        print(f"Complete Sessions: {stats['complete_sessions']}")
        print(f"Ongoing Sessions: {stats['ongoing_sessions']}")
        
        if self.file_stats:
            print(f"Files Processed: {len(self.file_stats)}")
        
        if stats['total_plasma_time']:
            total_hours = stats['total_plasma_time'].total_seconds() / 3600
            print(f"Total Plasma Time: {total_hours:.2f} hours")
        
        if stats['average_session_duration']:
            avg_minutes = stats['average_session_duration'].total_seconds() / 60
            print(f"Average Session Duration: {avg_minutes:.1f} minutes")
        
        if stats['first_event']:
            print(f"First Event: {stats['first_event']}")
        
        if stats['last_event']:
            print(f"Last Event: {stats['last_event']}")
        
        print("\n" + "=" * 60)
        print("PLASMA SESSIONS")
        print("=" * 60)
        
        for i, session in enumerate(self.sessions, 1):
            print(f"{i:2d}. {session}")
    
    def print_detailed_events(self) -> None:
        """Print all plasma events in chronological order"""
        if not self.events:
            print("No plasma events found.")
            return
        
        print("\n" + "=" * 60)
        print("DETAILED PLASMA EVENTS")
        print("=" * 60)
        
        for i, event in enumerate(self.events, 1):
            print(f"{i:2d}. Line {event.line_number:5d}: {event}")
    
    def print_file_summary(self) -> None:
        """Print per-file statistics"""
        if not self.file_stats:
            return
            
        print("\n" + "=" * 60)
        print("PER-FILE STATISTICS")
        print("=" * 60)
        print(f"{'File Name':<30} {'Events':<8} {'Size (MB)':<10}")
        print("-" * 60)
        
        for file_path, stats in self.file_stats.items():
            file_name = Path(file_path).name
            size_mb = stats['file_size'] / (1024 * 1024)
            print(f"{file_name:<30} {stats['event_count']:<8} {size_mb:<10.2f}")
    
    def export_to_csv(self, output_file: str) -> None:
        """Export session data to CSV file"""
        import csv
        
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['session_id', 'start_time', 'end_time', 'duration_seconds', 'status', 'start_file', 'end_file']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for i, session in enumerate(self.sessions, 1):
                row = {
                    'session_id': i,
                    'start_time': session.start_event.timestamp.isoformat(),
                    'end_time': session.end_event.timestamp.isoformat() if session.end_event else '',
                    'duration_seconds': session.duration.total_seconds() if session.duration else '',
                    'status': 'complete' if session.is_complete else 'ongoing',
                    'start_file': Path(session.start_event.source_file).name if session.start_event.source_file else '',
                    'end_file': Path(session.end_event.source_file).name if session.end_event and session.end_event.source_file else ''
                }
                writer.writerow(row)
        
        print(f"Session data exported to: {output_file}")
    
    def export_events_csv(self, output_file: str) -> None:
        """Export all events to CSV file"""
        import csv
        
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['event_id', 'timestamp', 'event_type', 'source_file', 'line_number']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for i, event in enumerate(self.events, 1):
                row = {
                    'event_id': i,
                    'timestamp': event.timestamp.isoformat(),
                    'event_type': event.event_type,
                    'source_file': Path(event.source_file).name if event.source_file else '',
                    'line_number': event.line_number
                }
                writer.writerow(row)
        
        print(f"Event data exported to: {output_file}")


def main():
    """Main function to run the plasma tracker"""
    parser = argparse.ArgumentParser(description='Parse CyTOF logs to track plasma status')
    parser.add_argument('path', help='Path to a log file or folder containing log files')
    parser.add_argument('--detailed', '-d', action='store_true', 
                       help='Show detailed event list')
    parser.add_argument('--export', '-e', metavar='CSV_FILE',
                       help='Export session data to CSV file')
    parser.add_argument('--export-events', metavar='CSV_FILE',
                       help='Export all events to CSV file')
    parser.add_argument('--file-stats', '-f', action='store_true',
                       help='Show per-file statistics')
    parser.add_argument('--quiet', '-q', action='store_true',
                       help='Only show summary, no session details')
    
    args = parser.parse_args()
    
    try:
        # Create tracker and parse logs
        tracker = PlasmaTracker()
        path = Path(args.path)
        
        if path.is_dir():
            print(f"Parsing log folder: {args.path}")
            tracker.parse_log_folder(args.path)
        elif path.is_file():
            print(f"Parsing log file: {args.path}")
            tracker.parse_log_file(args.path)
        else:
            raise FileNotFoundError(f"Path not found: {args.path}")
        
        # Analyze sessions
        tracker.analyze_sessions()
        
        # Display results
        if not args.quiet:
            tracker.print_summary()
            
            if args.file_stats and len(tracker.file_stats) > 1:
                tracker.print_file_summary()
        else:
            stats = tracker.get_summary_stats()
            files_processed = len(tracker.file_stats) if tracker.file_stats else 1
            print(f"Found {len(tracker.events)} plasma events in {stats['total_sessions']} sessions across {files_processed} file(s)")
        
        if args.detailed:
            tracker.print_detailed_events()
        
        if args.export:
            tracker.export_to_csv(args.export)
            
        if args.export_events:
            tracker.export_events_csv(args.export_events)
    
    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"An error occurred: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()