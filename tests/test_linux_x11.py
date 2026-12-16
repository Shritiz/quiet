import unittest
from linux_x11 import Gesture, binding, safe_target, after_request


class TalkKeyTests(unittest.TestCase):
    def test_one_recording_despite_repeats(self):
        g = Gesture()
        self.assertEqual(g.press(0), 'start')
        self.assertIsNone(g.press(500))
        self.assertIsNone(g.press(600))
        self.assertEqual(g.release(1000), 'stop')
        self.assertIsNone(g.release(1010))

    def test_lock_and_stop_on_third_release(self):
        g = Gesture()
        g.press(0)
        self.assertEqual(g.release(120), 'cancel')
        self.assertEqual(g.press(300), 'start')
        self.assertIsNone(g.release(420))
        self.assertIsNone(g.press(2000))
        self.assertEqual(g.release(2010), 'stop')

    def test_lock_timeout_and_reset(self):
        g = Gesture()
        g.press(0); g.release(100); g.press(200); g.release(300)
        self.assertIsNone(g.expire(600199))
        self.assertEqual(g.expire(600200), 'stop')
        self.assertIsNone(g.expire(600201))
        self.assertEqual(g.press(600202), 'start')
        g.reset()
        self.assertIsNone(g.release(600900))

    def test_hands_free_setting_change_does_not_lose_release(self):
        g = Gesture()
        self.assertEqual(g.press(0), 'start')
        g.set_hands(False)
        self.assertEqual(g.release(600), 'stop')

    def test_boundaries_and_disabled_lock(self):
        for enabled, down, up, expected in [(True, 500, 799, None), (True, 501, 800, 'cancel'),
                                            (True, 300, 600, 'stop'), (False, 200, 250, 'cancel')]:
            with self.subTest(enabled=enabled, down=down, up=up):
                g = Gesture(enabled)
                g.press(0); g.release(100); g.press(down)
                self.assertEqual(g.release(up), expected)

    def test_validate_before_grabbing(self):
        self.assertEqual(binding(['F9']), ('F9', 0))
        self.assertEqual(binding(['ControlLeft', 'ShiftRight', 'KeyK']), ('k', 5))
        for keys in [[], ['AltLeft'], ['KeyA', 'KeyB'], ['Unknown'], ['ControlLeft', 'KeyV']]:
            with self.assertRaises(ValueError):
                binding(keys)


class OutputTests(unittest.TestCase):
    def test_ignore_copy_notifications_queued_before_dispatch(self):
        for event, sent, fresh in [(40, 41, False), (41, 41, True), (42, 41, True),
                                   (65535, 0, False), (0, 65535, True)]:
            self.assertEqual(after_request(event, sent), fresh)

    def test_copy_and_paste_only_to_original_external_focus(self):
        original = [11, 12]
        self.assertTrue(safe_target(original, [11, 12], 99, 0))
        for current in [None, [11, 13], [23, 12], [0, 12], [11, 0]]:
            self.assertFalse(safe_target(original, current, 99, 0))
        self.assertFalse(safe_target(None, None, 99, 0))
        self.assertFalse(safe_target(original, original, 11, 0))
        self.assertFalse(safe_target(original, original, 99, 4))
        self.assertTrue(safe_target(original, original, 99, 18))  # Caps and Num Lock
