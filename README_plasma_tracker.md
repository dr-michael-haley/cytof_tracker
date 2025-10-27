# CyTOF Plasma Tracker

A Python tool for parsing tab-separated CyTOF log files to track plasma status.

## Features

- Parses individual log files or entire folders of log files
- Identifies plasma start and stop events across multiple files
- Tracks plasma sessions with duration calculations chronologically
- Provides comprehensive summary statistics including total runtime and average session duration
- Exports session and event data to CSV format for further analysis
- Handles ongoing sessions and orphaned events
- Shows per-file statistics for batch processing
- Automatically processes both active logs (SysLog.txt) and dated archives

## Usage

### Basic Usage

**Single file:**
```bash
python plasma_tracker.py SysLog.txt
```

**Entire folder:**
```bash
python plasma_tracker.py logs/
```

### Command Line Options

- `--detailed` or `-d`: Show detailed list of all plasma events
- `--export CSV_FILE` or `-e CSV_FILE`: Export session data to CSV
- `--export-events CSV_FILE`: Export all individual events to CSV
- `--file-stats` or `-f`: Show per-file statistics (useful for batch processing)
- `--quiet` or `-q`: Only show summary statistics
- `--help` or `-h`: Show help message

### Examples

```bash
# Basic analysis of single file
python plasma_tracker.py SysLog.txt

# Process entire logs folder
python plasma_tracker.py logs/

# Detailed analysis showing all events
python plasma_tracker.py logs/ --detailed

# Batch processing with file statistics
python plasma_tracker.py logs/ --file-stats

# Export comprehensive data
python plasma_tracker.py logs/ --export sessions.csv --export-events events.csv --quiet

# Full analysis with all options
python plasma_tracker.py logs/ --detailed --file-stats --export sessions.csv
```

## Log Format

The tool expects tab-separated log files with the following format:
```
YYYY/MM/DD HH:MM:SS.mmm	Component:	Message
```

### Plasma Events Detected

- **Plasma Start**: Lines containing "RFG has ignited a plasma"
- **Plasma Stop**: Lines containing "Plasma stop sequence has been finished successfully"

## Output

### Summary Statistics
- Total number of events found
- Number of complete vs ongoing sessions
- Total plasma runtime
- Average session duration
- First and last event timestamps

### Session List
Each session shows:
- Start time
- End time (if available)
- Duration in seconds
- Status (complete/ongoing)

### CSV Export

**Session data (--export):**
- `session_id`: Sequential session number
- `start_time`: ISO format timestamp
- `end_time`: ISO format timestamp (empty for ongoing)
- `duration_seconds`: Session duration in seconds (empty for ongoing)
- `status`: "complete" or "ongoing"
- `start_file`: Source file of session start event
- `end_file`: Source file of session end event

**Event data (--export-events):**
- `event_id`: Sequential event number
- `timestamp`: ISO format timestamp
- `event_type`: "start" or "stop"
- `source_file`: Log file containing the event
- `line_number`: Line number in source file

## Batch Processing

When processing a folder, the tool:
1. **Prioritizes active logs**: `SysLog.txt` is processed first as the current active log
2. **Chronological processing**: Dated files (`SysLog.YYYY-MM-DD.1.txt`) are processed in chronological order
3. **Cross-file session tracking**: Sessions that span multiple files are properly tracked
4. **File statistics**: Shows event count and file size for each processed file

## Analysis Results

From your comprehensive log analysis (98 files):
- **Total Events**: 1,314 plasma events
- **Total Sessions**: 709 plasma sessions  
- **Complete Sessions**: 707 (with both start and stop events)
- **Ongoing Sessions**: 2 (missing stop events)
- **Total Plasma Runtime**: 3,419.86 hours (~142.5 days)
- **Average Session Duration**: 290.2 minutes (~4.8 hours)
- **Date Range**: October 2023 to October 2025

## Error Handling

The tool handles various edge cases:
- Missing or orphaned start/stop events
- Ongoing sessions without end events
- Invalid timestamp formats
- File not found errors
- Unicode decode errors in log files
- Sessions spanning multiple log files

## Requirements

- Python 3.6 or higher
- Standard library only (no external dependencies)