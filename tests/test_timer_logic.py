import copy
import os
import tempfile
import unittest

from timer_logic import PomodoroTimer, TimerConfig, SessionType


class TestTimerConfig(unittest.TestCase):
    def test_defaults(self):
        cfg = TimerConfig()
        self.assertEqual(cfg.work_minutes, 25)
        self.assertEqual(cfg.short_break_minutes, 5)
        self.assertEqual(cfg.long_break_minutes, 15)
        self.assertEqual(cfg.sessions_until_long_break, 4)

    def test_invalid_config(self):
        with self.assertRaises(ValueError):
            TimerConfig(work_minutes=0).validate()
        with self.assertRaises(ValueError):
            TimerConfig(sessions_until_long_break=0).validate()

    def test_constructor_validates_config(self):
        with self.assertRaises(ValueError):
            TimerConfig(work_minutes=0)
        with self.assertRaises(ValueError):
            PomodoroTimer(TimerConfig(short_break_minutes=0))
        with self.assertRaises(ValueError):
            PomodoroTimer("not-a-config")

    def test_direct_field_assignment_validates(self):
        cfg = TimerConfig()
        for invalid in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                cfg.work_minutes = invalid
            with self.assertRaises(ValueError):
                cfg.short_break_minutes = invalid
            with self.assertRaises(ValueError):
                cfg.long_break_minutes = invalid
        for invalid in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                cfg.sessions_until_long_break = invalid


class TestPomodoroTimer(unittest.TestCase):
    def test_initial_state(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        self.assertEqual(t.session_type, SessionType.WORK)
        self.assertEqual(t.remaining_seconds, 60)
        self.assertFalse(t.is_running)

    def test_tick_completes_session(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(59):
            self.assertFalse(t.tick())
        self.assertTrue(t.tick())
        self.assertEqual(t.session_type, SessionType.SHORT_BREAK)
        self.assertEqual(t.completed_work_sessions, 1)
        self.assertFalse(t.is_running)

    def test_long_break_after_four_sessions(self):
        t = PomodoroTimer(
            TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2, sessions_until_long_break=4)
        )
        for _ in range(4):
            t.start()
            for _ in range(60):
                t.tick()
            t.start()
            for _ in range(t.total_seconds):
                t.tick()
        self.assertEqual(t.completed_work_sessions, 4)

    def test_pause_and_resume(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1))
        t.start()
        t.tick()
        before = t.remaining_seconds
        t.pause()
        self.assertTrue(t.is_paused)
        self.assertFalse(t.is_running)
        self.assertFalse(t.tick())
        self.assertEqual(t.remaining_seconds, before)
        t.start()
        self.assertTrue(t.is_running)
        self.assertFalse(t.is_paused)

    def test_stop_halts_without_pausing(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1))
        t.start()
        for _ in range(10):
            t.tick()
        before = t.remaining_seconds
        completed_before = t.completed_work_sessions
        session_before = t.session_type
        t.stop()
        self.assertFalse(t.is_running)
        self.assertFalse(t.is_paused)
        self.assertTrue(t.is_idle)
        self.assertEqual(t.remaining_seconds, before)
        self.assertEqual(t.completed_work_sessions, completed_before)
        self.assertEqual(t.session_type, session_before)

    def test_reset(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1))
        t.start()
        for _ in range(30):
            t.tick()
        t.reset()
        self.assertEqual(t.remaining_seconds, 60)
        self.assertEqual(t.completed_work_sessions, 0)
        self.assertEqual(t.session_type, SessionType.WORK)
        self.assertFalse(t.is_running)

    def test_progress(self):
        t = PomodoroTimer(TimerConfig(work_minutes=2))
        t.start()
        for _ in range(60):
            t.tick()
        self.assertAlmostEqual(t.progress(), 0.5, places=5)

    def test_serialization_roundtrip(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(30):
            t.tick()
        data = t.to_dict()
        restored = PomodoroTimer.from_dict(data)
        self.assertEqual(restored.remaining_seconds, t.remaining_seconds)
        self.assertEqual(restored.session_type, t.session_type)
        self.assertEqual(restored.completed_work_sessions, t.completed_work_sessions)

    def test_from_dict_normalizes_conflicting_state(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        data = t.to_dict()
        data["is_running"] = True
        data["is_paused"] = True
        restored = PomodoroTimer.from_dict(data)
        self.assertFalse(restored.is_running)
        self.assertTrue(restored.is_paused)

    def test_from_dict_rejects_invalid_config(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        data = t.to_dict()
        data["config"]["work_minutes"] = 0
        with self.assertRaises(ValueError):
            PomodoroTimer.from_dict(data)

    def test_from_dict_rejects_invalid_config_type(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        data = t.to_dict()
        data["config"] = "not-a-mapping"
        with self.assertRaises(ValueError):
            PomodoroTimer.from_dict(data)

    def test_from_dict_accepts_timer_config(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(15):
            t.tick()
        data = t.to_dict()
        data["config"] = t.config
        restored = PomodoroTimer.from_dict(data)
        self.assertEqual(restored, t)

    def test_from_dict_rejects_non_mapping_state(self):
        with self.assertRaises(ValueError):
            PomodoroTimer.from_dict([])

    def test_from_dict_clamps_remaining_seconds(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        data = t.to_dict()
        data["remaining_seconds"] = 9999
        restored = PomodoroTimer.from_dict(data)
        self.assertEqual(restored.remaining_seconds, t.total_seconds)
        data["remaining_seconds"] = -5
        restored = PomodoroTimer.from_dict(data)
        self.assertEqual(restored.remaining_seconds, 0)

    def test_from_dict_normalizes_negative_completed_sessions(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        data = t.to_dict()
        data["completed_work_sessions"] = -3
        restored = PomodoroTimer.from_dict(data)
        self.assertEqual(restored.completed_work_sessions, 0)

    def test_progress_clamps_restored_remaining(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.remaining_seconds = 999
        self.assertLessEqual(t.progress(), 1.0)
        t.remaining_seconds = -5
        self.assertEqual(t.progress(), 1.0)

    def test_tick_completes_when_no_remaining_time(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        t.remaining_seconds = 0
        self.assertTrue(t.tick())
        self.assertEqual(t.session_type, SessionType.SHORT_BREAK)

    def test_from_dict_rejects_invalid_session_type(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        data = t.to_dict()
        for invalid in ("not-a-session", None, 42):
            data["session_type"] = invalid
            with self.assertRaises(ValueError):
                PomodoroTimer.from_dict(data)

    def test_from_dict_valid_session_type_enum(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        data = t.to_dict()
        data["session_type"] = SessionType.SHORT_BREAK
        restored = PomodoroTimer.from_dict(data)
        self.assertEqual(restored.session_type, SessionType.SHORT_BREAK)

    def test_remaining_seconds_setter_clamps(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.remaining_seconds = 9999
        self.assertEqual(t.remaining_seconds, t.total_seconds)
        t.remaining_seconds = -5
        self.assertEqual(t.remaining_seconds, 0)
        with self.assertRaises(ValueError):
            t.remaining_seconds = 1.5


class TestPomodoroTimerAdvance(unittest.TestCase):
    def test_advance_progresses_without_completion(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        self.assertEqual(t.advance(30), 0)
        self.assertEqual(t.remaining_seconds, 30)
        self.assertTrue(t.is_running)

    def test_advance_completes_session_and_stops(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        self.assertEqual(t.advance(60), 1)
        self.assertFalse(t.is_running)
        self.assertEqual(t.session_type, SessionType.SHORT_BREAK)
        self.assertEqual(t.remaining_seconds, t.total_seconds)

    def test_advance_completes_when_no_remaining_time(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        t.remaining_seconds = 0
        self.assertEqual(t.advance(0), 1)
        self.assertFalse(t.is_running)
        self.assertEqual(t.session_type, SessionType.SHORT_BREAK)

    def test_advance_paused_or_stopped_is_unchanged(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        t.tick()
        before = t.remaining_seconds
        t.pause()
        self.assertEqual(t.advance(10), 0)
        self.assertEqual(t.remaining_seconds, before)
        self.assertTrue(t.is_paused)
        self.assertFalse(t.is_running)

    def test_advance_validates_even_when_stopped(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        for invalid in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                t.advance(invalid)


class TestPomodoroTimerEquality(unittest.TestCase):
    def test_equality_compares_state(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(10):
            t.tick()
        restored = PomodoroTimer.from_dict(t.to_dict())
        self.assertEqual(t, restored)
        restored.remaining_seconds -= 1
        self.assertNotEqual(t, restored)
        self.assertNotEqual(t, "not-a-timer")


class TestPomodoroTimerElapsed(unittest.TestCase):
    def test_elapsed_seconds_tracks_ticked_time(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(15):
            t.tick()
        self.assertEqual(t.elapsed_seconds, 15)
        self.assertEqual(t.remaining_seconds, 45)

    def test_elapsed_seconds_clamps_restored_remaining(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.remaining_seconds = 999
        self.assertEqual(t.elapsed_seconds, 0)
        t.remaining_seconds = -5
        self.assertEqual(t.elapsed_seconds, t.total_seconds)


class TestPomodoroTimerCopyAndJson(unittest.TestCase):
    def test_copy_is_equal_and_independent(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(15):
            t.tick()
        copied = t.copy()
        self.assertEqual(t, copied)
        self.assertIsNot(t, copied)
        copied.tick()
        self.assertNotEqual(t, copied)

    def test_clone_alias_matches_copy(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        self.assertEqual(t.clone(), t.copy())

    def test_json_roundtrip(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(15):
            t.tick()
        restored = PomodoroTimer.from_json(t.to_json())
        self.assertEqual(restored, t)

    def test_from_json_rejects_invalid_input(self):
        for invalid in (42, None, b"{}", "{not json}"):
            with self.assertRaises(ValueError):
                PomodoroTimer.from_json(invalid)

    def test_copy_module_support(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(10):
            t.tick()
        shallow = copy.copy(t)
        deep = copy.deepcopy(t)
        self.assertEqual(shallow, t)
        self.assertEqual(deep, t)
        self.assertIsNot(shallow, t)
        self.assertIsNot(deep, t)


class TestPomodoroTimerStatusAndSkip(unittest.TestCase):
    def test_status_and_idle_helpers(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        self.assertEqual(t.status, "idle")
        self.assertTrue(t.is_idle)
        self.assertFalse(t.is_break)
        self.assertTrue(t.is_work)
        t.start()
        self.assertEqual(t.status, "running")
        self.assertFalse(t.is_idle)
        t.pause()
        self.assertEqual(t.status, "paused")
        self.assertFalse(t.is_idle)

    def test_next_session_type(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2, sessions_until_long_break=2))
        self.assertEqual(t.next_session_type, SessionType.SHORT_BREAK)
        t.completed_work_sessions = 1
        self.assertEqual(t.next_session_type, SessionType.LONG_BREAK)
        t.session_type = SessionType.SHORT_BREAK
        self.assertEqual(t.next_session_type, SessionType.WORK)

    def test_skip_advances_to_next_session(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(20):
            t.tick()
        t.skip()
        self.assertEqual(t.session_type, SessionType.SHORT_BREAK)
        self.assertEqual(t.remaining_seconds, t.total_seconds)
        self.assertFalse(t.is_running)
        self.assertFalse(t.is_paused)
        self.assertEqual(t.completed_work_sessions, 1)

    def test_skip_works_while_idle(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.skip()
        self.assertEqual(t.session_type, SessionType.SHORT_BREAK)
        self.assertTrue(t.is_idle)


class TestPomodoroTimerHelpers(unittest.TestCase):
    def test_time_and_session_helpers(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        self.assertTrue(t.is_work)
        self.assertFalse(t.is_break)
        self.assertEqual(t.remaining_time, "01:00")
        self.assertEqual(t.elapsed_time, "00:00")
        t.start()
        for _ in range(15):
            t.tick()
        self.assertTrue(t.is_work)
        self.assertEqual(t.remaining_time, "00:45")
        self.assertEqual(t.elapsed_time, "00:15")
        t.skip()
        self.assertFalse(t.is_work)
        self.assertTrue(t.is_break)
        self.assertEqual(t.remaining_time, "01:00")
        self.assertEqual(t.elapsed_time, "00:00")

    def test_remaining_time_clamps_restored_remaining(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.remaining_seconds = 999
        self.assertEqual(t.remaining_time, "01:00")
        t.remaining_seconds = -5
        self.assertEqual(t.remaining_time, "00:00")


class TestPomodoroTimerSessionTypeHelpers(unittest.TestCase):
    def test_short_and_long_break_helpers(self):
        t = PomodoroTimer(
            TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2, sessions_until_long_break=2)
        )
        self.assertTrue(t.is_work)
        self.assertFalse(t.is_short_break)
        self.assertFalse(t.is_long_break)

        t.skip()
        self.assertTrue(t.is_short_break)
        self.assertFalse(t.is_long_break)
        self.assertTrue(t.is_break)

        t.skip()
        self.assertTrue(t.is_work)
        self.assertFalse(t.is_short_break)
        self.assertFalse(t.is_long_break)

        t.completed_work_sessions = 1
        t.skip()
        self.assertTrue(t.is_long_break)
        self.assertFalse(t.is_short_break)
        self.assertTrue(t.is_break)


class TestPomodoroTimerResetSession(unittest.TestCase):
    def test_reset_session_preserves_type_and_history(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(30):
            t.tick()
        t.skip()
        completed_before = t.completed_work_sessions
        session_before = t.session_type
        t.start()
        for _ in range(10):
            t.tick()
        t.reset_session()
        self.assertEqual(t.session_type, session_before)
        self.assertEqual(t.completed_work_sessions, completed_before)
        self.assertEqual(t.remaining_seconds, t.total_seconds)
        self.assertFalse(t.is_running)
        self.assertFalse(t.is_paused)

    def test_restart_resets_and_starts(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(30):
            t.tick()
        t.restart()
        self.assertTrue(t.is_running)
        self.assertFalse(t.is_paused)
        self.assertEqual(t.remaining_seconds, t.total_seconds)


class TestPomodoroTimerToggle(unittest.TestCase):
    def test_toggle_starts_paused_and_running_timers(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        self.assertTrue(t.is_idle)
        t.toggle()
        self.assertTrue(t.is_running)
        self.assertFalse(t.is_paused)

        t.toggle()
        self.assertFalse(t.is_running)
        self.assertTrue(t.is_paused)

        t.toggle()
        self.assertTrue(t.is_running)
        self.assertFalse(t.is_paused)


class TestPomodoroTimerFieldNormalization(unittest.TestCase):
    def test_config_setter_validates_type(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        with self.assertRaises(ValueError):
            t.config = "not-a-config"

    def test_config_setter_clamps_remaining_seconds(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.session_type = SessionType.LONG_BREAK
        t.remaining_seconds = t.total_seconds
        t.config = TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=1)
        self.assertEqual(t.remaining_seconds, 60)

    def test_session_type_setter_clamps_remaining_seconds(self):
        t = PomodoroTimer(TimerConfig(work_minutes=2, short_break_minutes=1, long_break_minutes=2))
        t.remaining_seconds = t.total_seconds
        t.session_type = SessionType.SHORT_BREAK
        self.assertEqual(t.remaining_seconds, 60)


class TestPomodoroTimerFileIO(unittest.TestCase):
    def test_file_roundtrip(self):
        t = PomodoroTimer(TimerConfig(work_minutes=1, short_break_minutes=1, long_break_minutes=2))
        t.start()
        for _ in range(15):
            t.tick()
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "state.json")
            t.to_file(path)
            restored = PomodoroTimer.from_file(path)
            self.assertEqual(restored, t)

    def test_from_file_rejects_invalid_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "bad.json")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("{not json}")
            with self.assertRaises(ValueError):
                PomodoroTimer.from_file(path)


if __name__ == "__main__":
    unittest.main()
