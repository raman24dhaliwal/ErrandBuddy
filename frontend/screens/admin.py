from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from services.api import api

# Reuse shared button style
try:
    from screens.tasks import LightRoundedButton, DARK_BLUE
except Exception:
    LightRoundedButton = Button
    DARK_BLUE = (0.10, 0.20, 0.55, 1)


class AdminScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.mode = "new"  # new, old, users
        # white background
        from kivy.graphics import Color, Rectangle
        with self.canvas.before:
            Color(1, 1, 1, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_bg, size=self._update_bg)

        self.layout = BoxLayout(orientation="vertical", padding=[12, 16, 12, 12], spacing=10, size_hint=(1, 1))
        # header with back + refresh
        header = BoxLayout(orientation="horizontal", size_hint=(1, None), height=44, spacing=8)
        back = LightRoundedButton(text="< Back", size_hint=(None, None), size=(80, 36))
        back.bind(on_press=lambda *_: self._go_profile())
        header.add_widget(back)
        title = Label(text="Admin Dashboard", color=DARK_BLUE, size_hint=(1, 1), halign="center", valign="middle")
        title.bind(size=lambda inst, val: setattr(inst, "text_size", inst.size))
        header.add_widget(title)
        refresh = LightRoundedButton(text="Refresh", size_hint=(None, None), size=(80, 36))
        refresh.bind(on_press=lambda *_: self.load_current())
        header.add_widget(refresh)
        self.layout.add_widget(header)

        # mode buttons
        tabs = BoxLayout(orientation="horizontal", spacing=8, size_hint=(1, None), height=40)
        self.btn_new = LightRoundedButton(text="New Reports", size_hint=(1, 1))
        self.btn_old = LightRoundedButton(text="Old Reports", size_hint=(1, 1))
        self.btn_users = LightRoundedButton(text="Manage Users", size_hint=(1, 1))
        self.btn_new.bind(on_press=lambda *_: self.set_mode("new"))
        self.btn_old.bind(on_press=lambda *_: self.set_mode("old"))
        self.btn_users.bind(on_press=lambda *_: self.set_mode("users"))
        tabs.add_widget(self.btn_new); tabs.add_widget(self.btn_old); tabs.add_widget(self.btn_users)
        self.layout.add_widget(tabs)

        self.scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.list_box = BoxLayout(orientation="vertical", spacing=8, size_hint=(1, None), padding=[4, 0, 4, 10])
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.scroll.add_widget(self.list_box)
        self.layout.add_widget(self.scroll)

        self.add_widget(self.layout)

    def _update_bg(self, *args):
        if hasattr(self, "_bg"):
            self._bg.pos = self.pos
            self._bg.size = self.size

    def on_pre_enter(self, *args):
        self.set_mode(self.mode or "new")

    def set_mode(self, mode: str):
        self.mode = mode
        # simple visual hint: dim inactive tabs
        for name, btn in (("new", self.btn_new), ("old", self.btn_old), ("users", self.btn_users)):
            btn.opacity = 1 if mode == name else 0.6
        self.load_current()
        self._scroll_top()

    def load_current(self):
        if self.mode == "users":
            self.load_users()
        elif self.mode == "old":
            self.load_reports(status="resolved")
        else:
            self.load_reports(status="open")

    def _guard_admin(self):
        if not api.token:
            self.list_box.clear_widgets()
            self.list_box.add_widget(Label(text="Please log in as an admin.", color=(0, 0, 0, 1)))
            return False
        if not (api.user or {}).get("is_admin"):
            self.list_box.clear_widgets()
            self.list_box.add_widget(Label(text="Admin access only.", color=(0.7, 0.1, 0.1, 1)))
            return False
        return True

    def load_reports(self, status="open"):
        if not self._guard_admin():
            return
        self.list_box.clear_widgets()
        try:
            resp = api.list_reports_admin(status=status)
        except Exception as exc:
            self.list_box.add_widget(Label(text=f"Failed to load reports: {exc}", color=(0.7, 0.1, 0.1, 1)))
            return
        if getattr(resp, "status_code", 500) != 200:
            self.list_box.add_widget(Label(text=f"Load failed: {getattr(resp, 'text', resp)}", color=(0.7, 0.1, 0.1, 1)))
            return
        items = resp.json() or []
        if not items:
            self.list_box.add_widget(Label(text="No reports.", color=(0, 0, 0, 1)))
            self._scroll_top()
            return
        for it in items:
            widget = self._render_report(it, resolved=(status == "resolved"))
            self.list_box.add_widget(widget)
        self._scroll_top(force_top=True)

    def load_users(self):
        if not self._guard_admin():
            return
        self.list_box.clear_widgets()
        try:
            resp = api.list_users_admin()
        except Exception as exc:
            self.list_box.add_widget(Label(text=f"Failed to load users: {exc}", color=(0.7, 0.1, 0.1, 1)))
            return
        if getattr(resp, "status_code", 500) != 200:
            self.list_box.add_widget(Label(text=f"Load failed: {getattr(resp, 'text', resp)}", color=(0.7, 0.1, 0.1, 1)))
            return
        users = resp.json() or []
        if not users:
            self.list_box.add_widget(Label(text="No users found.", color=(0, 0, 0, 1)))
            self._scroll_top()
            return
        for u in users:
            self.list_box.add_widget(self._render_user(u))
        self._scroll_top(force_top=True)

    def _render_report(self, it: dict, resolved: bool = False):
        box = BoxLayout(orientation="vertical", padding=10, spacing=6, size_hint=(1, None), size=(0, 0))
        try:
            from kivy.graphics import Color, RoundedRectangle
            with box.canvas.before:
                Color(0.96, 0.97, 0.99, 1)
                _bg = RoundedRectangle(pos=box.pos, size=box.size, radius=[10])
            box.bind(pos=lambda i, v: setattr(_bg, "pos", i.pos))
            box.bind(size=lambda i, v: setattr(_bg, "size", i.size))
        except Exception:
            pass
        box.bind(minimum_height=box.setter("height"))

        def _lbl(text, color=DARK_BLUE):
            lbl = Label(text=text, color=color, markup=True, size_hint=(1, None), halign="left", valign="middle")
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
            lbl.bind(texture_size=lambda inst, val: setattr(inst, "height", val[1]))
            return lbl

        reporter = it.get("reporter") or {}
        target_user = it.get("reported_user") or {}
        meta = []
        meta.append(f"[b]Type:[/b] {it.get('target_type','')}")
        if it.get("target_id"):
            meta.append(f"Target ID: {it.get('target_id')}")
        if it.get("context"):
            meta.append(f"Context: {it.get('context')}")
        meta.append(f"By: {reporter.get('username') or reporter.get('email') or 'Unknown'}")
        if target_user:
            meta.append(f"Against: {target_user.get('username') or target_user.get('email')}")
        if it.get("created_at"):
            meta.append(f"At: {self._fmt_time(it.get('created_at'))}")
        if resolved and it.get("action_taken"):
            meta.append(f"Action: {it.get('action_taken')}")
        box.add_widget(_lbl(" | ".join(meta)))

        desc = it.get("description") or "(no description)"
        box.add_widget(_lbl(f"Description: {desc}", color=(0, 0, 0, 1)))
        if it.get("target_summary"):
            box.add_widget(_lbl(f"Target: {it.get('target_summary')}", color=(0.2, 0.2, 0.2, 1)))
        if resolved and it.get("resolved_at"):
            box.add_widget(_lbl(f"Resolved: {self._fmt_time(it.get('resolved_at'))}", color=(0.2, 0.2, 0.2, 1)))

        if target_user:
            warn_ct = target_user.get("warning_count") or 0
            status_bits = [f"Warnings: {warn_ct}"]
            if target_user.get("suspended_permanent"):
                status_bits.append("Status: Permanently Suspended")
            elif target_user.get("suspension_until"):
                status_bits.append(f"Suspended until {self._fmt_time(target_user.get('suspension_until'))}")
            if len(status_bits) > 0:
                box.add_widget(_lbl(" | ".join(status_bits), color=(0.4, 0.1, 0.1, 1)))

        # Action buttons
        actions = BoxLayout(orientation="horizontal", spacing=8, size_hint=(1, None), height=44)
        reported_user_id = (target_user or {}).get("id")
        if not resolved:
            if reported_user_id:
                warn_btn = LightRoundedButton(text="Warn", size_hint=(1, 1))
                warn_btn.bind(on_press=lambda *_: self._open_note_popup("warning", reported_user_id, it))
                actions.add_widget(warn_btn)

                temp_btn = LightRoundedButton(text="Temp", size_hint=(1, 1))
                temp_btn.bind(on_press=lambda *_: self._confirm_action("temp_suspend", reported_user_id, it))
                actions.add_widget(temp_btn)

                perm_btn = LightRoundedButton(text="Perm", size_hint=(1, 1))
                perm_btn.bind(on_press=lambda *_: self._confirm_action("perm_suspend", reported_user_id, it))
                actions.add_widget(perm_btn)

            ignore_btn = LightRoundedButton(text="Ignore", size_hint=(1, 1))
            ignore_btn.bind(on_press=lambda *_: self._confirm_action("ignore", reported_user_id, it))
            actions.add_widget(ignore_btn)
        else:
            if reported_user_id:
                unban = LightRoundedButton(text="Unban User", size_hint=(1, 1))
                unban.bind(on_press=lambda *_: self._confirm_action("unban_user", reported_user_id, it))
                actions.add_widget(unban)
                remove_warn = LightRoundedButton(text="Remove Warning", size_hint=(1, 1))
                remove_warn.bind(on_press=lambda *_: self._confirm_action("remove_warning", reported_user_id, it))
                actions.add_widget(remove_warn)

        if len(actions.children) > 0:
            box.add_widget(actions)
        return box

    def _render_user(self, u: dict):
        box = BoxLayout(orientation="vertical", padding=10, spacing=6, size_hint=(1, None), size=(0, 0))
        try:
            from kivy.graphics import Color, RoundedRectangle
            with box.canvas.before:
                Color(0.96, 0.97, 0.99, 1)
                _bg = RoundedRectangle(pos=box.pos, size=box.size, radius=[10])
            box.bind(pos=lambda i, v: setattr(_bg, "pos", i.pos))
            box.bind(size=lambda i, v: setattr(_bg, "size", i.size))
        except Exception:
            pass
        box.bind(minimum_height=box.setter("height"))

        def _lbl(text, color=DARK_BLUE):
            lbl = Label(text=text, color=color, markup=True, size_hint=(1, None), halign="left", valign="middle")
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
            lbl.bind(texture_size=lambda inst, val: setattr(inst, "height", val[1]))
            return lbl

        meta = f"[b]#{u.get('id')}[/b] {u.get('first_name','')} {u.get('last_name','')} ({u.get('email')})"
        box.add_widget(_lbl(meta))
        status_bits = [f"Warnings: {u.get('warning_count',0)}"]
        if u.get("suspended_permanent"):
            status_bits.append("Status: Permanently Suspended")
        elif u.get("suspension_until"):
            status_bits.append(f"Suspended until {self._fmt_time(u.get('suspension_until'))}")
        status_bits.append(f"Verified: {'Yes' if u.get('verified') else 'No'}")
        box.add_widget(_lbl(" | ".join(status_bits), color=(0.4, 0.1, 0.1, 1)))

        actions = BoxLayout(orientation="horizontal", spacing=8, size_hint=(1, None), height=44)
        uid = u.get("id")
        suspended = bool(u.get("suspended_permanent")) or bool(u.get("suspension_until"))
        verified = bool(u.get("verified"))
        if suspended or verified:
            unban = LightRoundedButton(text="Unban", size_hint=(1, 1))
            unban.bind(on_press=lambda *_: self._confirm_action("unban_user", uid, {"target_type": "user", "target_id": uid}))
            actions.add_widget(unban)
        else:
            verify = LightRoundedButton(text="Verify", size_hint=(1, 1))
            verify.bind(on_press=lambda *_: self._confirm_action("verify_user", uid, {"target_type": "user", "target_id": uid}))
            actions.add_widget(verify)
        warn = LightRoundedButton(text="Warn", size_hint=(1, 1))
        warn.bind(on_press=lambda *_: self._open_note_popup("warning", uid, {"target_type": "user", "target_id": uid}))
        actions.add_widget(warn)
        temp = LightRoundedButton(text="Temp", size_hint=(1, 1))
        temp.bind(on_press=lambda *_: self._confirm_action("temp_suspend", uid, {"target_type": "user", "target_id": uid}))
        actions.add_widget(temp)
        perm = LightRoundedButton(text="Perm", size_hint=(1, 1))
        perm.bind(on_press=lambda *_: self._confirm_action("perm_suspend", uid, {"target_type": "user", "target_id": uid}))
        actions.add_widget(perm)
        box.add_widget(actions)
        return box

    def _go_profile(self):
        try:
            from kivy.uix.screenmanager import SlideTransition
            if self.manager:
                self.manager.transition = SlideTransition(direction="right", duration=0.18)
                self.manager.current = "profile"
        except Exception:
            try:
                self.manager.current = "profile"
            except Exception:
                pass

    def _scroll_top(self, *_, force_top: bool = False):
        """Pin scroll to the top so content is visible without dragging."""
        try:
            from kivy.clock import Clock
            def _set_top(*_):
                try:
                    self.scroll.scroll_y = 1
                except Exception:
                    pass
            _set_top()
            Clock.schedule_once(_set_top, 0)
            Clock.schedule_once(_set_top, 0.02)
            Clock.schedule_once(_set_top, 0.05)
            Clock.schedule_once(_set_top, 0.1)
        except Exception:
            pass

    def _fmt_time(self, iso_str: str):
        try:
            from datetime import datetime
            return datetime.fromisoformat(iso_str.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M")
        except Exception:
            try:
                return iso_str.split(".")[0]
            except Exception:
                return str(iso_str)

    def _open_note_popup(self, action: str, reported_user_id: int, report: dict):
        content = BoxLayout(orientation="vertical", padding=12, spacing=10)
        content.add_widget(Label(text="Add a short note for this warning", color=(0, 0, 0, 1), size_hint=(1, None), height=24))
        note = TextInput(hint_text="What did they do wrong?", multiline=True, size_hint=(1, None), height=120)
        content.add_widget(note)
        actions = BoxLayout(orientation="horizontal", spacing=8, size_hint=(1, None), height=44)
        submit = LightRoundedButton(text="Submit", size_hint=(1, 1))
        cancel = LightRoundedButton(text="Cancel", size_hint=(1, 1))
        actions.add_widget(submit); actions.add_widget(cancel)
        content.add_widget(actions)
        popup = Popup(title="Warning", content=content, size_hint=(None, None), size=(360, 260), auto_dismiss=False, background_color=(0.90, 0.90, 0.94, 1))

        def do_submit(*_):
            self._perform_action(action, report, reported_user_id, note.text.strip())
            popup.dismiss()
        submit.bind(on_press=do_submit)
        cancel.bind(on_press=lambda *_: popup.dismiss())
        popup.open()

    def _confirm_action(self, action: str, reported_user_id: int, report: dict):
        note = ""
        self._perform_action(action, report, reported_user_id, note)

    def _perform_action(self, action: str, report: dict, reported_user_id: int, note: str = ""):
        target_type = report.get("target_type")
        target_id = report.get("target_id")
        report_id = report.get("id")
        try:
            resp = api.admin_action(
                action=action,
                target_type=target_type,
                target_id=target_id,
                reported_user_id=reported_user_id,
                note=note,
                report_id=report_id,
            )
            if getattr(resp, "status_code", 500) in (200, 201):
                self.load_current()
            else:
                print(f"Action failed: {getattr(resp, 'text', resp)}")
        except Exception as exc:
            print("Action error", exc)
