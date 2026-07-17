import json
import tempfile
import unittest
from datetime import time
from pathlib import Path
from unittest.mock import patch

from calcolo_uscita import (
    AUTHOR_CREDIT,
    DEFAULT_BREAK_END,
    DEFAULT_BREAK_START,
    WorkTimeApp,
    calculate_exit,
    format_result,
    load_settings,
    parse_time,
    save_settings,
    validate_break,
)


class WorkTimeCalculatorTests(unittest.TestCase):
    def assert_exit(
        self,
        entry: str,
        expected: str,
        break_start: str = "13:00",
        break_end: str = "13:45",
        expected_day_offset: int = 0,
    ) -> None:
        result = calculate_exit(
            parse_time(entry),
            parse_time(break_start),
            parse_time(break_end),
        )
        self.assertEqual(result.exit_time, parse_time(expected))
        self.assertEqual(result.day_offset, expected_day_offset)

    def test_default_example(self) -> None:
        self.assert_exit("09:43", "18:28")

    def test_exit_exactly_at_break_start_does_not_add_break(self) -> None:
        self.assert_exit("05:00", "13:00")

    def test_crossing_break_adds_the_entire_break(self) -> None:
        self.assert_exit("05:01", "13:46")

    def test_entry_during_break_starts_at_break_end(self) -> None:
        self.assert_exit("13:15", "21:45")

    def test_entry_at_break_end(self) -> None:
        self.assert_exit("13:45", "21:45")

    def test_custom_break(self) -> None:
        self.assert_exit("09:00", "18:00", "12:30", "13:30")

    def test_break_not_crossed(self) -> None:
        self.assert_exit("14:00", "22:00")

    def test_exit_on_next_day(self) -> None:
        self.assert_exit("20:00", "04:00", expected_day_offset=1)

    def test_crosses_next_days_custom_break(self) -> None:
        self.assert_exit(
            "20:00",
            "05:00",
            break_start="01:00",
            break_end="02:00",
            expected_day_offset=1,
        )

    def test_format_result(self) -> None:
        same_day = calculate_exit(time(14, 0), time(13, 0), time(13, 45))
        next_day = calculate_exit(time(20, 0), time(13, 0), time(13, 45))
        self.assertEqual(format_result(same_day), "22:00")
        self.assertEqual(format_result(next_day), "04:00 (giorno successivo)")

    def test_invalid_time_inputs(self) -> None:
        for invalid in ("", "9:43", "09", "24:00", "12:60", "testo"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    parse_time(invalid)

    def test_invalid_break_ranges(self) -> None:
        for start, end in ((time(13, 0), time(13, 0)), (time(14, 0), time(13, 0))):
            with self.subTest(start=start, end=end):
                with self.assertRaises(ValueError):
                    validate_break(start, end)


class SettingsTests(unittest.TestCase):
    def test_missing_settings_use_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            self.assertEqual(
                load_settings(path),
                (DEFAULT_BREAK_START, DEFAULT_BREAK_END),
            )

    def test_valid_settings_are_saved_and_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "settings.json"
            save_settings("12:30", "13:30", path)

            self.assertEqual(load_settings(path), ("12:30", "13:30"))
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                payload,
                {"break_start": "12:30", "break_end": "13:30"},
            )
            self.assertNotIn("entry", payload)

    def test_corrupt_settings_use_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text("{file non valido", encoding="utf-8")
            self.assertEqual(
                load_settings(path),
                (DEFAULT_BREAK_START, DEFAULT_BREAK_END),
            )

    def test_invalid_saved_break_uses_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(
                json.dumps({"break_start": "14:00", "break_end": "13:00"}),
                encoding="utf-8",
            )
            self.assertEqual(
                load_settings(path),
                (DEFAULT_BREAK_START, DEFAULT_BREAK_END),
            )

    def test_invalid_break_is_not_saved(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            with self.assertRaises(ValueError):
                save_settings("13:45", "13:00", path)
            self.assertFalse(path.exists())


class GuiSmokeTests(unittest.TestCase):
    def setUp(self) -> None:
        settings_patch = patch(
            "calcolo_uscita.load_settings",
            return_value=(DEFAULT_BREAK_START, DEFAULT_BREAK_END),
        )
        self.addCleanup(settings_patch.stop)
        settings_patch.start()
        self.app = WorkTimeApp()
        self.app.withdraw()
        self.app.update_idletasks()

    def tearDown(self) -> None:
        self.app.destroy()

    @patch("calcolo_uscita.save_settings")
    def test_gui_calculates_and_saves_only_the_break(self, save_mock) -> None:
        self.app.entry_selector.set("09:43")
        self.app.break_start_selector.set("13:00")
        self.app.break_end_selector.set("13:45")

        self.app.calculate()

        self.assertEqual(self.app.result_time_var.get(), "18:28")
        self.assertEqual(self.app.result_day_var.get(), " ")
        self.assertEqual(self.app.error_var.get(), "")
        save_mock.assert_called_once_with("13:00", "13:45")

    @patch("calcolo_uscita.save_settings")
    def test_gui_separates_next_day_from_exit_time(self, _save_mock) -> None:
        self.app.entry_selector.set("20:00")
        self.app.calculate()

        self.assertEqual(self.app.result_time_var.get(), "04:00")
        self.assertEqual(self.app.result_day_var.get(), "giorno successivo")

    def test_gui_keeps_stable_result_card_on_error(self) -> None:
        self.app.entry_selector.set("")
        self.app.calculate()

        self.assertEqual(self.app.result_time_var.get(), "--:--")
        self.assertEqual(self.app.result_day_var.get(), " ")
        self.assertIn("ingresso", self.app.error_var.get())

    def test_enter_key_is_bound_to_calculation(self) -> None:
        self.assertTrue(self.app.bind("<Return>"))

    def test_all_time_fields_use_readonly_dropdowns(self) -> None:
        selectors = (
            self.app.entry_selector,
            self.app.break_start_selector,
            self.app.break_end_selector,
        )
        for selector in selectors:
            with self.subTest(selector=selector):
                self.assertEqual(str(selector.hour_box.cget("state")), "readonly")
                self.assertEqual(str(selector.minute_box.cget("state")), "readonly")
                self.assertEqual(len(selector.hour_box.cget("values")), 24)
                self.assertEqual(len(selector.minute_box.cget("values")), 60)

    def test_gui_uses_cards_and_primary_button(self) -> None:
        self.assertEqual(str(self.app.entry_card.cget("style")), "Card.TFrame")
        self.assertEqual(str(self.app.pause_card.cget("style")), "Card.TFrame")
        self.assertEqual(
            str(self.app.result_card.cget("style")), "ResultCard.TFrame"
        )
        self.assertEqual(
            str(self.app.calculate_button.cget("style")), "Accent.TButton"
        )

    def test_gui_shows_author_credit_in_footer(self) -> None:
        self.assertEqual(self.app.author_label.cget("text"), AUTHOR_CREDIT)
        self.assertEqual(str(self.app.author_label.cget("style")), "Author.TLabel")


if __name__ == "__main__":
    unittest.main()
