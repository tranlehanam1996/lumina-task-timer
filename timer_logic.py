import copy
import json
from enum import Enum


class SessionType(Enum):
    WORK = "work"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"


class TimerConfig:
    def __init__(self, work_minutes=25, short_break_minutes=5,
                 long_break_minutes=15, sessions_until_long_break=4):
        self.work_minutes = work_minutes
        self.short_break_minutes = short_break_minutes
        self.long_break_minutes = long_break_minutes
        self.sessions_until_long_break = sessions_until_long_break

    def _validate_int(self, name, value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be a positive integer")
        if value <= 0:
            raise ValueError(f"{name} must be a positive integer")

    @property
    def work_minutes(self):
        return self._work_minutes

    @work_minutes.setter
    def work_minutes(self, value):
        self._validate_int("work_minutes", value)
        self._work_minutes = value

    @property
    def short_break_minutes(self):
        return self._short_break_minutes

    @short_break_minutes.setter
    def short_break_minutes(self, value):
        self._validate_int("short_break_minutes", value)
        self._short_break_minutes = value

    @property
    def long_break_minutes(self):
        return self._long_break_minutes

    @long_break_minutes.setter
    def long_break_minutes(self, value):
        self._validate_int("long_break_minutes", value)
        self._long_break_minutes = value

    @property
    def sessions_until_long_break(self):
        return self._sessions_until_long_break

    @sessions_until_long_break.setter
    def sessions_until_long_break(self, value):
        self._validate_int("sessions_until_long_break", value)
        self._sessions_until_long_break = value

    def validate(self):
        self.work_minutes = self.work_minutes
        self.short_break_minutes = self.short_break_minutes
        self.long_break_minutes = self.long_break_minutes
        self.sessions_until_long_break = self.sessions_until_long_break

    def to_dict(self):
        return {
            "work_minutes": self.work_minutes,
            "short_break_minutes": self.short_break_minutes,
            "long_break_minutes": self.long_break_minutes,
            "sessions_until_long_break": self.sessions_until_long_break,
        }

    def __eq__(self, other):
        if not isinstance(other, TimerConfig):
            return False
        return (self.work_minutes == other.work_minutes
                and self.short_break_minutes == other.short_break_minutes
                and self.long_break_minutes == other.long_break_minutes
                and self.sessions_until_long_break == other.sessions_until_long_break)

    def __repr__(self):
        return (f"TimerConfig(work_minutes={self.work_minutes}, "
                f"short_break_minutes={self.short_break_minutes}, "
                f"long_break_minutes={self.long_break_minutes}, "
                f"sessions_until_long_break={self.sessions_until_long_break})")


class _Progress(float):
    """A float that can also be called, like a zero-argument method."""

    def __call__(self):
        return float(self)


class PomodoroTimer:
    def __init__(self, config=None):
        if config is None:
            config = TimerConfig()
        if not isinstance(config, TimerConfig):
            raise ValueError("config must be a TimerConfig instance")
        config = copy.copy(config)
        config.validate()
        self._config = config
        self._session_type = SessionType.WORK
        self._completed_work_sessions = 0
        self._is_running = False
        self._is_paused = False
        self._remaining_seconds = self.total_seconds

    @property
    def config(self):
        return copy.copy(self._config)

    @config.setter
    def config(self, value):
        if not isinstance(value, TimerConfig):
            raise ValueError("config must be a TimerConfig instance")
        value = copy.copy(value)
        value.validate()
        self._config = value
        self.remaining_seconds = self.remaining_seconds

    @property
    def session_type(self):
        return self._session_type

    @session_type.setter
    def session_type(self, value):
        if not isinstance(value, SessionType):
            try:
                value = self._parse_session_type(value)
            except Exception:
                raise ValueError("invalid session_type")
        self._session_type = value
        if hasattr(self, "_remaining_seconds"):
            self.remaining_seconds = self._remaining_seconds

    @property
    def total_seconds(self):
        if self.session_type == SessionType.WORK:
            return self.config.work_minutes * 60
        if self.session_type == SessionType.SHORT_BREAK:
            return self.config.short_break_minutes * 60
        return self.config.long_break_minutes * 60

    @property
    def remaining_seconds(self):
        return self._remaining_seconds

    @remaining_seconds.setter
    def remaining_seconds(self, value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("remaining_seconds must be an integer")
        total = self.total_seconds
        if value < 0:
            value = 0
        if value > total:
            value = total
        self._remaining_seconds = value

    @property
    def completed_work_sessions(self):
        return self._completed_work_sessions

    @completed_work_sessions.setter
    def completed_work_sessions(self, value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("completed_work_sessions must be an integer")
        if value < 0:
            value = 0
        self._completed_work_sessions = value

    @property
    def is_running(self):
        return self._is_running

    @is_running.setter
    def is_running(self, value):
        self._is_running = bool(value)
        if self._is_running:
            self._is_paused = False

    @property
    def is_paused(self):
        return self._is_paused

    @is_paused.setter
    def is_paused(self, value):
        self._is_paused = bool(value)
        if self._is_paused:
            self._is_running = False

    @property
    def is_idle(self):
        return not self._is_running and not self._is_paused

    @property
    def is_work(self):
        return self.session_type == SessionType.WORK

    @property
    def is_break(self):
        return self.session_type in (SessionType.SHORT_BREAK, SessionType.LONG_BREAK)

    @property
    def is_short_break(self):
        return self.session_type == SessionType.SHORT_BREAK

    @property
    def is_long_break(self):
        return self.session_type == SessionType.LONG_BREAK

    @property
    def status(self):
        if self._is_running:
            return "running"
        if self._is_paused:
            return "paused"
        return "idle"

    @property
    def next_session_type(self):
        if self.session_type == SessionType.WORK:
            if (self.completed_work_sessions + 1) % self.config.sessions_until_long_break == 0:
                return SessionType.LONG_BREAK
            return SessionType.SHORT_BREAK
        return SessionType.WORK

    @property
    def progress(self):
        total = self.total_seconds
        if total <= 0:
            return _Progress(0.0)
        remaining = self.remaining_seconds
        if remaining < 0:
            remaining = 0
        if remaining > total:
            remaining = total
        elapsed = total - remaining
        return _Progress(elapsed / total)

    @property
    def elapsed_seconds(self):
        total = self.total_seconds
        remaining = self.remaining_seconds
        if remaining < 0:
            remaining = 0
        if remaining > total:
            remaining = total
        return total - remaining

    @property
    def elapsed_time(self):
        seconds = self.elapsed_seconds
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    @property
    def remaining_time(self):
        seconds = self.remaining_seconds
        total = self.total_seconds
        if seconds < 0:
            seconds = 0
        if seconds > total:
            seconds = total
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    def start(self):
        if self._is_paused:
            self._is_paused = False
        self._is_running = True

    def pause(self):
        if self._is_running:
            self._is_running = False
            self._is_paused = True

    def stop(self):
        self._is_running = False
        self._is_paused = False

    def toggle(self):
        if self._is_running:
            self.pause()
        else:
            self.start()

    def reset(self):
        self.session_type = SessionType.WORK
        self.completed_work_sessions = 0
        self._is_running = False
        self._is_paused = False
        self.remaining_seconds = self.total_seconds

    def reset_session(self):
        self._is_running = False
        self._is_paused = False
        self.remaining_seconds = self.total_seconds

    def restart(self):
        self.reset_session()
        self.start()

    def _complete_session(self):
        next_type = self.next_session_type
        if self.session_type == SessionType.WORK:
            self.completed_work_sessions += 1
        self.session_type = next_type
        self.remaining_seconds = self.total_seconds
        self._is_running = False
        self._is_paused = False

    def tick(self):
        if not self._is_running:
            return False
        if self.remaining_seconds <= 0:
            self._complete_session()
            return True
        self.remaining_seconds -= 1
        if self.remaining_seconds <= 0:
            self._complete_session()
            return True
        return False

    def advance(self, seconds):
        if isinstance(seconds, bool) or not isinstance(seconds, int):
            raise ValueError("seconds must be a non-negative integer")
        if seconds < 0:
            raise ValueError("seconds must be a non-negative integer")
        if not self._is_running:
            return 0
        if seconds == 0:
            return 0
        if seconds >= self.remaining_seconds or self.remaining_seconds <= 0:
            self._complete_session()
            return 1
        self.remaining_seconds -= seconds
        return 0

    def skip(self):
        self._complete_session()

    def copy(self):
        new = PomodoroTimer(copy.copy(self.config))
        new.session_type = self.session_type
        new.completed_work_sessions = self.completed_work_sessions
        new.is_running = self.is_running
        new.is_paused = self.is_paused
        new.remaining_seconds = self.remaining_seconds
        return new

    def clone(self):
        return self.copy()

    def to_dict(self):
        return {
            "config": self.config.to_dict(),
            "session_type": self.session_type.value,
            "remaining_seconds": self.remaining_seconds,
            "completed_work_sessions": self.completed_work_sessions,
            "is_running": self.is_running,
            "is_paused": self.is_paused,
        }

    def to_json(self):
        return json.dumps(self.to_dict())

    def to_file(self, path):
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(self.to_dict(), handle)
        except (OSError, UnicodeError, TypeError, ValueError) as exc:
            raise ValueError(str(exc)) from exc

    @classmethod
    def _parse_session_type(cls, value):
        if isinstance(value, SessionType):
            return value
        if isinstance(value, str):
            for member in SessionType:
                if value == member.value or value == member.name:
                    return member
        raise ValueError("invalid session_type")

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("state must be a mapping")
        try:
            config_raw = data.get("config", None)
            if isinstance(config_raw, TimerConfig):
                config = copy.copy(config_raw)
            elif isinstance(config_raw, dict):
                config = TimerConfig(**config_raw)
            elif config_raw is None:
                config = TimerConfig()
            else:
                raise ValueError("config must be a mapping or TimerConfig")

            session_type = cls._parse_session_type(
                data.get("session_type", SessionType.WORK)
            )

            completed = data.get("completed_work_sessions", 0)
            if isinstance(completed, bool) or not isinstance(completed, int):
                raise ValueError("completed_work_sessions must be an integer")
            if completed < 0:
                completed = 0

            is_running = bool(data.get("is_running", False))
            is_paused = bool(data.get("is_paused", False))
            if is_running and is_paused:
                is_running = False

            timer = cls(config)
            timer.session_type = session_type
            timer.completed_work_sessions = completed
            if "remaining_seconds" in data and data.get("remaining_seconds") is not None:
                timer.remaining_seconds = data.get("remaining_seconds")
            else:
                timer.remaining_seconds = timer.total_seconds
            timer.is_running = is_running
            timer.is_paused = is_paused
            return timer
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(str(exc)) from exc

    @classmethod
    def from_json(cls, data):
        if not isinstance(data, str):
            raise ValueError("input must be a JSON string")
        try:
            obj = json.loads(data)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            raise ValueError(str(exc)) from exc
        if not isinstance(obj, dict):
            raise ValueError("JSON must encode an object")
        return cls.from_dict(obj)

    @classmethod
    def from_file(cls, path):
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            raise ValueError(str(exc)) from exc
        return cls.from_dict(data)

    def __eq__(self, other):
        if not isinstance(other, PomodoroTimer):
            return False
        return (self.config == other.config
                and self.session_type == other.session_type
                and self.remaining_seconds == other.remaining_seconds
                and self.completed_work_sessions == other.completed_work_sessions
                and self.is_running == other.is_running
                and self.is_paused == other.is_paused)

    def __copy__(self):
        return self.copy()

    def __deepcopy__(self, memo):
        return self.copy()

    def __repr__(self):
        return (f"PomodoroTimer(config={self.config!r}, "
                f"session_type={self.session_type!r}, "
                f"remaining_seconds={self.remaining_seconds}, "
                f"completed_work_sessions={self.completed_work_sessions}, "
                f"is_running={self.is_running}, is_paused={self.is_paused})")
