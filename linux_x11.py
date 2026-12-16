"""Watch one X11 shortcut and dispatch copy/paste to the original focus."""
import json
import re
import select
import sys
import time

from Xlib import X, XK, display, error
from Xlib.ext import xfixes

MODIFIERS = {'Shift': X.ShiftMask, 'Control': X.ControlMask,
             'Alt': X.Mod1Mask, 'Meta': X.Mod4Mask}
LOCKS = X.LockMask | X.Mod2Mask
KEYS = {'Space': 'space', 'BracketLeft': 'bracketleft', 'BracketRight': 'bracketright'}


def binding(codes):
    key, mask = None, 0
    if not isinstance(codes, list) or not 1 <= len(codes) <= 3:
        raise ValueError('Choose one talk key and up to two modifiers.')
    for code in codes:
        mod = re.fullmatch(r'(Shift|Control|Alt|Meta)(Left|Right)', code)
        if mod and not mask & MODIFIERS[mod[1]]:
            mask |= MODIFIERS[mod[1]]
        elif not key:
            key = KEYS.get(code)
            if re.fullmatch(r'F(?:[1-9]|1[0-2])', code):
                key = code
            elif re.fullmatch(r'Key[A-Z]|Digit[0-9]', code):
                key = code[-1].lower()
            if not key:
                raise ValueError('Try F9 or a letter, number, space or bracket key.')
        else:
            raise ValueError('Choose only one non-modifier key.')
    if not key or (mask == X.ControlMask and key in ('c', 'v')):
        raise ValueError('Choose a non-modifier talk key that is not Ctrl+C or Ctrl+V.')
    return key, mask


class Gesture:
    def __init__(self, hands=True):
        self.hands = hands
        self.reset()

    def set_hands(self, enabled):
        self.hands = enabled
        if not enabled:
            self.last_tap = None

    def reset(self):
        self.down = self.last_tap = self.locked_at = None

    def press(self, now):
        if self.down is None:
            self.down = now
            if self.locked_at is None:
                return 'start'
        return None

    def release(self, now):
        start, self.down = self.down, None
        if start is None:
            return None
        if self.locked_at is not None:
            self.reset()
            return 'stop'
        if now - start < 300:
            if self.hands and self.last_tap is not None and now - self.last_tap < 700:
                self.locked_at = start
                self.last_tap = None
                return None
            self.last_tap = now
            return 'cancel'
        self.last_tap = None
        return 'stop'

    def expire(self, now):
        if self.locked_at is not None and now - self.locked_at >= 600000:
            self.reset()
            return 'stop'
        return None


def safe_target(original, current, own, modifiers):
    return bool(original and current == original and all(i > 1 for i in original)
                and own not in original and not modifiers & (255 & ~LOCKS))


def after_request(event_sequence, request_sequence):
    return (event_sequence - request_sequence) % 65536 < 32768


def emit(**message):
    print(json.dumps(message), flush=True)


class Desktop:
    def __init__(self, own):
        self.d = display.Display()
        if not self.d.has_extension('XTEST'):
            raise ValueError('X11 input simulation is unavailable.')
        self.root = self.d.screen().root
        self.own = own
        self.active = self.d.intern_atom('_NET_ACTIVE_WINDOW')
        self.clipboard = self.d.intern_atom('CLIPBOARD')
        self.copy_request = None
        self.copy_token = 0
        self.copy_owner = 0
        self.clipboard_events = self.d.has_extension('XFIXES') and self.d.has_extension('X-Resource')
        self.selection_event = None
        if self.clipboard_events:
            self.selection_event = self.d.query_extension('XFIXES').first_event + xfixes.XFixesSelectionNotify
            self.d.xfixes_query_version()
            self.d.xfixes_select_selection_input(self.root, self.clipboard, xfixes.XFixesSetSelectionOwnerNotifyMask)
        self.key = None
        self.gesture = Gesture()
        self.target = None

    def focus(self):
        active = self.root.get_full_property(self.active, X.AnyPropertyType)
        focused = self.d.get_input_focus().focus
        result = [int(active.value[0]), getattr(focused, 'id', 0)] if active and len(active.value) else None
        return result if safe_target(result, result, self.own, 0) else None

    def bind(self, codes, hands):
        new = None
        if codes:
            symbol, mask = binding(codes)
            key = self.d.keysym_to_keycode(XK.string_to_keysym(symbol))
            if not key:
                raise ValueError('That key is not available on this keyboard layout.')
            new = key, mask
        if new != self.key:
            errors = []
            if new:
                for locks in (0, X.LockMask, X.Mod2Mask, LOCKS):
                    modifier = new[1] | locks
                    if self.key != (new[0], modifier & ~LOCKS):
                        caught = error.CatchError()
                        self.root.grab_key(new[0], modifier, False, X.GrabModeAsync, X.GrabModeAsync, onerror=caught)
                        errors.append((modifier, caught))
                self.d.sync()
                if any(caught.get_error() for _, caught in errors):
                    for modifier, caught in errors:
                        if not caught.get_error():
                            self.root.ungrab_key(new[0], modifier)
                    self.d.flush()
                    raise ValueError('That shortcut is already in use. Try another key.')
            if self.key:
                for locks in (0, X.LockMask, X.Mod2Mask, LOCKS):
                    self.root.ungrab_key(self.key[0], self.key[1] | locks)
                self.d.ungrab_keyboard(X.CurrentTime)
            if self.gesture.down is not None or self.gesture.locked_at is not None:
                emit(event='cancel', target=self.target)
            self.key = new
            self.gesture.reset()
        self.gesture.set_hands(hands)
        self.d.flush()
        return True

    def down(self, key):
        return key and bool(self.d.query_keymap()[key // 8] & (1 << (key % 8)))

    def can_send(self, target):
        return (safe_target(target, self.focus(), self.own, self.root.query_pointer().mask)
                and not (self.key and self.down(self.key[0])))

    def send_keys(self, verb, target):
        names = {'copy': ('Control_L', 'c'), 'paste': ('Control_L', 'v'), 'enter': ('Return',)}[verb]
        keys = [self.d.keysym_to_keycode(XK.string_to_keysym(n)) for n in names]
        if not all(keys):
            return None
        # Keep another client's focus request from interleaving with the shortcut.
        self.d.grab_server()
        try:
            if not self.can_send(target):
                return None
            for key in keys:
                self.d.xtest_fake_input(X.KeyPress, key)
            sequence = (self.d.display.request_serial - 1) % 65536
            for key in reversed(keys):
                self.d.xtest_fake_input(X.KeyRelease, key)
            return sequence
        finally:
            self.d.ungrab_server()
            self.d.sync()

    def copy_changed(self, event):
        self.copy_token += 1
        self.copy_owner = getattr(event.owner, 'id', 0)
        if not self.copy_request or not self.copy_owner:
            return
        request, target, _, sequence = self.copy_request
        if not after_request(event.sequence_number, sequence) or self.focus() != target:
            return
        # A clipboard manager or another app must not supply text for Command Mode.
        for client in self.d.res_query_clients().clients:
            if (self.copy_owner & ~client.resource_mask == client.resource_base
                    and any(w & ~client.resource_mask == client.resource_base for w in target)):
                self.copy_request = None
                emit(id=request, value=self.copy_token)
                return

    def command(self, msg):
        request, verb = msg['id'], msg['verb']
        target = msg.get('target')
        if verb == 'bind':
            result = self.bind(msg['keys'], msg['hands'])
        elif verb == 'focus':
            result = self.focus()
        elif verb == 'canPaste':
            result = self.can_send(target)
        elif verb == 'copy':
            if self.copy_request:
                emit(id=self.copy_request[0], value=False)
                self.copy_request = None
            sequence = self.send_keys('copy', target) if self.clipboard_events else None
            if sequence is not None:
                self.copy_request = (request, target, time.monotonic() + .5, sequence)
                return
            result = False
        elif verb == 'copied':
            owner = self.d.get_selection_owner(self.clipboard)
            result = (self.copy_token == msg['token'] and self.copy_owner != 0
                      and getattr(owner, 'id', 0) == self.copy_owner and self.focus() == target)
        else:
            result = self.send_keys(verb, target) is not None
        emit(id=request, value=result)

    def run(self):
        emit(event='ready')
        while True:
            if not self.d.pending_events():
                readers, _, _ = select.select([self.d, sys.stdin], [], [], .1)
            else:
                readers = []
            while self.d.pending_events():
                e = self.d.next_event()
                if e.type == self.selection_event and e.sub_code == xfixes.XFixesSetSelectionOwnerNotify:
                    self.copy_changed(e)
                elif self.key and e.type in (X.KeyPress, X.KeyRelease) and e.detail == self.key[0]:
                    now = int(time.monotonic() * 1000)
                    if e.type == X.KeyPress:
                        action = self.gesture.press(now)
                        if action:
                            self.target = self.focus()
                    elif not self.down(e.detail):
                        action = self.gesture.release(now)
                    else:
                        continue  # X11 repeats can emit fake releases while still held.
                    if action:
                        emit(event=action, target=self.target)
            if self.gesture.expire(int(time.monotonic() * 1000)):
                emit(event='stop', target=self.target)
            if self.copy_request and time.monotonic() >= self.copy_request[2]:
                emit(id=self.copy_request[0], value=False)
                self.copy_request = None
            if sys.stdin in readers:
                # Read one complete request without buffering extra lines out of select().
                line = sys.stdin.buffer.raw.readline()
                if not line:
                    return
                msg = json.loads(line)
                try:
                    self.command(msg)
                except (ValueError, error.XError) as exc:
                    emit(id=msg['id'], error=str(exc))


if __name__ == '__main__':
    try:
        Desktop(int(sys.argv[1])).run()
    except (error.DisplayError, ValueError) as exc:
        emit(event='error', error=str(exc))
        sys.exit(1)
