"""Pure, dependency-free Pomodoro timer state machine.

This module contains the core timing logic used by Lumina Task Timer. Keeping it
free of any GUI dependency makes it easy to unit test and reuse from other
front ends (CLI, web, etc.).
"""

import json
from dataclasses import dataclass, asdict
from enum import Enum
from typing import Any, Dict


class SessionType(Enum):
    WORK = "work"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"


@dataclass
class TimerConfig:
    """Configuration for a Pomodoro cycle."""

    work_minutes: int = 25
    short_break_minutes: int = 5
    long_break_minutes: int = 15
    sessions_until_long_break: int = 4

    def __post_init__(self) -> None:
        self.validate()

    def __setattr__(self, name: str, value: Any) -> None:
        """Validate individual configuration fields as they are assigned."""
        if name in ("work_minutes", "short_break_minutes", "long_break_minutes"):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        elif name == "sessions_until_long_break":
            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value < 1
            ):
                raise ValueError("sessions_until_long_break must be a positive integer")
        super().__setattr__(name, value)

    def validate(self) -> None:
        for name in ("work_minutes", "short_break_minutes", "long_break_minutes"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if (
            not isinstance(self.sessions_until_long_break, int)
            or isinstance(self.sessions_until_long_break, bool)
            or self.sessions_until_long_break < 1
        ):
            raise ValueError("sessions_until_long_break must be a positive integer")


class PomodoroTimer:
    """A small state machine describing one Pomodoro timer instance."""

    __hash__ = None

    def __init__(self, config: TimerConfig = None):
        if config is None:
            config = TimerConfig()
        if not isinstance(config, TimerConfig):
            raise ValueError("config must be a TimerConfig instance")
        config.validate()
        self._config = config
        self._session_type = SessionType.WORK
        self._completed_work_sessions = 0
        self._is_running = False
        self._is_paused = False
        self.remaining_seconds = self.total_seconds

    @property
    def config(self) -> TimerConfig:
        """The timer configuration (validated on assignment)."""
        return self._config

    @config.setter
    def config(self, value: TimerConfig) -> None:
        if not isinstance(value, TimerConfig):
            raise ValueError("config must be a TimerConfig instance")
        value.validate()
        self._config = value
        if hasattr(self, "_remaining_seconds"):
            total = self.total_seconds
            if self._remaining_seconds < 0:
                self._remaining_seconds = 0
            elif self._remaining_seconds > total:
                self._remaining_seconds = total

    @property
    def session_type(self) -> SessionType:
        """The current session type."""
        return self._session_type

    @session_type.setter
    def session_type(self, value: Any) -> None:
        if isinstance(value, SessionType):
            self._session_type = value
        elif isinstance(value, str):
            try:
                self._session_type = SessionType(value)
            except ValueError as exc:
                raise ValueError("session_type must be a valid SessionType") from exc
        else:
            raise ValueError("session_type must be a SessionType")
        if hasattr(self, "_remaining_seconds"):
            total = self.total_seconds
            if self._remaining_seconds < 0:
                self._remaining_seconds = 0
            elif self._remaining_seconds > total:
                self._remaining_seconds = total

    @property
    def is_running(self) -> bool:
        """Whether the timer is currently running."""
        return self._is_running

    @is_running.setter
    def is_running(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise ValueError("is_running must be a boolean")
        self._is_running = value
        if value:
            self._is_paused = False

    @property
    def is_paused(self) -> bool:
        """Whether the timer is currently paused."""
        return self._is_paused

    @is_paused.setter
    def is_paused(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise ValueError("is_paused must be a boolean")
        self._is_paused = value
        if value:
            self._is_running = False

    @property
    def total_seconds(self) -> int:
        if self.session_type is SessionType.WORK:
            return self.config.work_minutes * 60
        if self.session_type is SessionType.SHORT_BREAK:
            return self.config.short_break_minutes * 60
        return self.config.long_break_minutes * 60

    @property
    def remaining_seconds(self) -> int:
        """Seconds remaining in the current session (0 to total_seconds)."""
        total = self.total_seconds
        value = self._remaining_seconds
        if value < 0:
            value = 0
        elif value > total:
            value = total
        return value

    @remaining_seconds.setter
    def remaining_seconds(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("remaining_seconds must be an integer")
        total = self.total_seconds
        if value < 0:
            value = 0
        elif value > total:
            value = total
        self._remaining_seconds = value

    @property
    def completed_work_sessions(self) -> int:
        """Number of completed work sessions, never negative."""
        value = self._completed_work_sessions
        if value < 0:
            return 0
        return value

    @completed_work_sessions.setter
    def completed_work_sessions(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("completed_work_sessions must be an integer")
        if value < 0:
            value = 0
        self._completed_work_sessions = value

    @property
    def elapsed_seconds(self) -> int:
        """Seconds elapsed in the current session (0 to total_seconds)."""
        total = self.total_seconds
        if total <= 0:
            return 0
        remaining = self.remaining_seconds
        if remaining < 0:
            remaining = 0
        elif remaining > total:
            remaining = total
        return total - remaining

    @property
    def remaining_time(self) -> str:
        """Remaining time formatted as ``MM:SS``."""
        total = self.total_seconds
        remaining = self.remaining_seconds
        if remaining < 0:
            remaining = 0
        elif remaining > total:
            remaining = total
        minutes, seconds = divmod(remaining, 60)
        return f"{minutes:02d}:{seconds:02d}"

    @property
    def elapsed_time(self) -> str:
        """Elapsed time formatted as ``MM:SS``."""
        minutes, seconds = divmod(max(0, self.elapsed_seconds), 60)
        return f"{minutes:02d}:{seconds:02d}"

    @property
    def is_idle(self) -> bool:
        """Whether the timer is neither running nor paused."""
        return not self.is_running and not self.is_paused

    @property
    def is_break(self) -> bool:
        """Whether the current session is a break session."""
        return self.session_type is not SessionType.WORK

    @property
    def is_work(self) -> bool:
        """Whether the current session is a work session."""
        return self.session_type is SessionType.WORK

    @property
    def is_short_break(self) -> bool:
        """Whether the current session is a short break session."""
        return self.session_type is SessionType.SHORT_BREAK

    @property
    def is_long_break(self) -> bool:
        """Whether the current session is a long break session."""
        return self.session_type is SessionType.LONG_BREAK

    @property
    def status(self) -> str:
        """A concise runtime status string: idle, running, or paused."""
        if self.is_running:
            return "running"
        if self.is_paused:
            return "paused"
        return "idle"

    @property
    def next_session_type(self) -> SessionType:
        """The session type that follows completion of the current session."""
        if self.session_type is SessionType.WORK:
            if (
                self.completed_work_sessions + 1
            ) % self.config.sessions_until_long_break == 0:
                return SessionType.LONG_BREAK
            return SessionType.SHORT_BREAK
        return SessionType.WORK

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PomodoroTimer):
            return NotImplemented
        return (
            self.config == other.config
            and self.session_type == other.session_type
            and self.remaining_seconds == other.remaining_seconds
            and self.completed_work_sessions == other.completed_work_sessions
            and self.is_running == other.is_running
            and self.is_paused == other.is_paused
        )

    def __ne__(self, other: object) -> bool:
        result = self.__eq__(other)
        if result is NotImplemented:
            return NotImplemented
        return not result

    def __repr__(self) -> str:
        return (
            f"PomodoroTimer(config={self.config!r}, "
            f"session_type={self.session_type!r}, "
            f"remaining_seconds={self.remaining_seconds!r}, "
            f"completed_work_sessions={self.completed_work_sessions!r}, "
            f"is_running={self.is_running!r}, "
            f"is_paused={self.is_paused!r})"
        )

    def __str__(self) -> str:
        return self.__repr__()

    def __copy__(self) -> "PomodoroTimer":
        """Support :func:`copy.copy` by reusing :meth:`copy`."""
        return self.copy()

    def __deepcopy__(self, memo: dict) -> "PomodoroTimer":
        """Support :func:`copy.deepcopy` by reusing :meth:`copy`."""
        return self.copy()

    def start(self) -> None:
        """Start or resume the timer."""
        self.is_paused = False
        self.is_running = True

    def pause(self) -> None:
        """Pause a running timer."""
        if self.is_running:
            self.is_paused = True
            self.is_running = False

    def toggle(self) -> None:
        """Toggle between running and paused/idle states."""
        if self.is_running:
            self.pause()
        else:
            self.start()

    def reset(self) -> None:
        """Reset to the beginning of a fresh work session."""
        self.is_running = False
        self.is_paused = False
        self.session_type = SessionType.WORK
        self.remaining_seconds = self.total_seconds
        self.completed_work_sessions = 0

    def reset_session(self) -> None:
        """Reset only the current session to its full duration.

        Unlike :meth:`reset`, this preserves the current session type and the
        number of completed work sessions. The timer is stopped.
        """
        self.is_running = False
        self.is_paused = False
        self.remaining_seconds = self.total_seconds

    def restart(self) -> None:
        """Reset the current session and start it immediately."""
        self.reset_session()
        self.start()

    def tick(self) -> bool:
        """Advance the timer by one second.

        Returns True when the current session just completed.
        """
        if not self.is_running or self.is_paused:
            return False
        if self.remaining_seconds <= 0:
            self.remaining_seconds = 0
            return self._complete_session()
        self.remaining_seconds -= 1
        if self.remaining_seconds <= 0:
            return self._complete_session()
        return False

    def advance(self, seconds: int) -> int:
        """Advance the timer by the given number of seconds.

        Returns the number of sessions completed during the advance. A paused or
        stopped timer is left unchanged. A completing timer stops after the
        first completed session, so at most one session can be completed.
        """
        if (
            not isinstance(seconds, int)
            or isinstance(seconds, bool)
            or seconds < 0
        ):
            raise ValueError("seconds must be a non-negative integer")
        if not self.is_running or self.is_paused:
            return 0
        if seconds == 0:
            return 0
        # Completing a session stops the timer, so do not attempt to process
        # time beyond the first completion. Large requests are therefore O(1).
        if self.remaining_seconds <= 0 or seconds >= self.remaining_seconds:
            self._complete_session()
            return 1
        self.remaining_seconds -= seconds
        return 0

    def skip(self) -> None:
        """Skip the current session and move to the next one.

        Skipping behaves like completing the current session early: it updates
        the session type and completed-session count, resets the timer to the
        following session's full duration, and stops the timer.
        """
        self._complete_session()

    def _complete_session(self) -> bool:
        if self.session_type is SessionType.WORK:
            self.completed_work_sessions += 1
            if (
                self.completed_work_sessions
                % self.config.sessions_until_long_break
                == 0
            ):
                self.session_type = SessionType.LONG_BREAK
            else:
                self.session_type = SessionType.SHORT_BREAK
        else:
            self.session_type = SessionType.WORK
        self.remaining_seconds = self.total_seconds
        self.is_running = False
        self.is_paused = False
        return True

    def progress(self) -> float:
        """Fraction of the current session that has elapsed (0.0 - 1.0)."""
        total = self.total_seconds
        if total <= 0:
            return 0.0
        remaining = self.remaining_seconds
        if remaining < 0:
            remaining = 0
        elif remaining > total:
            remaining = total
        return (total - remaining) / total

    def to_dict(self) -> Dict[str, Any]:
        total = self.total_seconds
        remaining = self.remaining_seconds
        if remaining < 0:
            remaining = 0
        elif remaining > total:
            remaining = total
        completed = self.completed_work_sessions
        if completed < 0:
            completed = 0
        return {
            "config": asdict(self.config),
            "session_type": self.session_type.value,
            "remaining_seconds": remaining,
            "completed_work_sessions": completed,
            "is_running": self.is_running and not self.is_paused,
            "is_paused": self.is_paused,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PomodoroTimer":
        if not isinstance(data, dict):
            raise ValueError("timer state must be a mapping")

        raw_config = data.get("config", {})
        if raw_config is None:
            raw_config = {}
        if not isinstance(raw_config, dict):
            raise ValueError("config must be a mapping")
        try:
            timer = cls(TimerConfig(**raw_config))
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid timer config") from exc

        raw_session_type = data.get("session_type", SessionType.WORK.value)
        try:
            if isinstance(raw_session_type, SessionType):
                timer.session_type = raw_session_type
            else:
                timer.session_type = SessionType(raw_session_type)
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid session_type") from exc

        raw_remaining = data.get("remaining_seconds", timer.total_seconds)
        if isinstance(raw_remaining, bool) or not isinstance(raw_remaining, int):
            raise ValueError("remaining_seconds must be an integer")
        if raw_remaining < 0:
            raw_remaining = 0
        if raw_remaining > timer.total_seconds:
            raw_remaining = timer.total_seconds
        timer.remaining_seconds = raw_remaining

        raw_completed = data.get("completed_work_sessions", 0)
        if isinstance(raw_completed, bool) or not isinstance(raw_completed, int):
            raise ValueError("completed_work_sessions must be an integer")
        if raw_completed < 0:
            raw_completed = 0
        timer.completed_work_sessions = raw_completed

        raw_is_paused = data.get("is_paused", False)
        if not isinstance(raw_is_paused, bool):
            raise ValueError("is_paused must be a boolean")
        raw_is_running = data.get("is_running", False)
        if not isinstance(raw_is_running, bool):
            raise ValueError("is_running must be a boolean")

        is_paused = raw_is_paused
        timer.is_paused = is_paused
        timer.is_running = raw_is_running and not is_paused
        return timer

    def copy(self) -> "PomodoroTimer":
        """Return an independent copy of this timer's current state."""
        return PomodoroTimer.from_dict(self.to_dict())

    def clone(self) -> "PomodoroTimer":
        """Alias for :meth:`copy`."""
        return self.copy()

    def to_json(self) -> str:
        """Serialize this timer to a JSON string."""
        return json.dumps(self.to_dict())

    @classmethod
    def from_json(cls, payload: str) -> "PomodoroTimer":
        """Restore a timer from a JSON string produced by :meth:`to_json`."""
        if not isinstance(payload, str):
            raise ValueError("timer state JSON must be a string")
        try:
            data = json.loads(payload)
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid timer state JSON") from exc
        return cls.from_dict(data)

    def to_file(self, path: Any) -> None:
        """Serialize this timer to a JSON file."""
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(self.to_json())
        except (OSError, TypeError, ValueError) as exc:
            raise ValueError("unable to write timer state file") from exc

    @classmethod
    def from_file(cls, path: Any) -> "PomodoroTimer":
        """Restore a timer from a JSON file produced by :meth:`to_file`."""
        try:
            with open(path, "r", encoding="utf-8") as handle:
                payload = handle.read()
        except (OSError, TypeError, ValueError) as exc:
            raise ValueError("unable to read timer state file") from exc
        return cls.from_json(payload)
