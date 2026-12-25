# Lumina Task Timer

Lumina Task Timer is a simple, distraction-free Pomodoro timer application designed to help you stay focused and maintain a healthy work-break balance.

## Features
- **Work Intervals**: Default 25-minute focus sessions.
- **Break Intervals**: Default 5-minute recovery breaks.
- **Long Breaks**: Automatically scheduled every 4 work sessions (default 15 min).
- **Task Tracking**: Set a specific task to focus on and log completed sessions.
- **Visual Feedback**: Color-coded timer based on the current session state and a real-time progress bar.
- **Theme Support**: Toggle between light and dark modes for comfortable viewing.
- **Simple Controls**: Start, Pause, Stop, and Reset functionality, including an Enter key shortcut to toggle the timer.

## Installation

Lumina is built using Python and requires the `tkinter` library (which comes pre-installed with most Python distributions).

1. Clone this repository:
   ```bash
   git clone https://github.com/tranlehanam1996/lumina-task-timer.git
   ```
2. Navigate to the directory:
   ```bash
   cd lumina-task-timer
   ```
3. Run the application:
   ```bash
   python main.py
   ```

## How to Use
1. Launch the app.
2. (Optional) Enter your current task in the input field.
3. Click **Start** (or press **Enter**) to begin your work session.
4. When the timer hits zero, you will be notified to take a break.
5. The timer will automatically switch between Work and Break modes.
6. Use the **View Logs** button to see your productivity history.

## Core Logic

The Pomodoro state machine lives in `timer_logic.py` and has no GUI dependencies, so it can be unit tested directly:

```bash
python -m unittest discover -s tests
```

`PomodoroTimer` exposes `start`, `pause`, `stop`, `toggle`, `reset`, `reset_session`, `restart`, `tick`, `advance`, `skip`, `progress`, `elapsed_seconds`, `elapsed_time`, `remaining_time`, `status`, `is_idle`, `is_work`, `is_break`, `is_short_break`, `is_long_break`, `next_session_type`, `copy`/`clone`, and serialization helpers (`to_dict`/`from_dict`, `to_json`/`from_json`, `to_file`/`from_file`).
