import sys
import os
import random
import sqlite3
import ctypes
import threading
import subprocess
from ctypes import wintypes
from datetime import datetime, date, timedelta
from pathlib import Path

from PySide6.QtCore import (
    Qt, QAbstractNativeEventFilter, QTimer, QObject, Signal,
    QSettings, QLockFile
)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtGui import QFont, QIcon, QAction
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QTableWidget, QTableWidgetItem, QDialog,
    QLineEdit, QSpinBox, QMessageBox, QHeaderView, QMenu
)

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "code_streak.db"

QUOTES = [
    "Mỗi dòng code hôm nay là một viên gạch xây dựng tương lai.",
    "Đừng chờ có động lực. Hãy bắt đầu, rồi động lực sẽ đến.",
    "Bạn không cần hoàn hảo hôm nay. Bạn cần giữ lời hứa hôm nay.",
    "Kỷ luật là tiếp tục ngay cả khi không ai nhìn thấy.",
    "Một ngày tiến bộ nhỏ vẫn tốt hơn một ngày đứng yên.",
    "Tương lai được tạo nên từ những việc bạn làm khi không ai nhắc nhở.",
    "Đừng để cảm xúc nhất thời quyết định mục tiêu dài hạn."
]

class Store:
    def __init__(self):
        self.db = sqlite3.connect(DB_PATH)
        self.db.execute("""CREATE TABLE IF NOT EXISTS daily_log (
            day TEXT PRIMARY KEY,
            learned INTEGER NOT NULL,
            streak_day INTEGER NOT NULL DEFAULT 0,
            topic TEXT NOT NULL DEFAULT '',
            minutes INTEGER NOT NULL DEFAULT 0,
            saved_at TEXT NOT NULL
        )""")
        self.db.commit()

    def latest(self):
        row = self.db.execute(
            "SELECT day, learned, streak_day FROM daily_log ORDER BY day DESC LIMIT 1"
        ).fetchone()
        return row

    def current_streak(self):
        today = date.today()
        latest = self.latest()
        if not latest:
            return 0
        last_day = date.fromisoformat(latest[0])
        if latest[1] == 0:
            return 0
        if last_day < today - timedelta(days=1):
            return 0
        return int(latest[2])

    def completed_today(self):
        row = self.db.execute(
            "SELECT learned FROM daily_log WHERE day=?", (date.today().isoformat(),)
        ).fetchone()
        return bool(row and row[0] == 1)

    def save_study(self, topic, minutes):
        today = date.today()
        if self.completed_today():
            return self.current_streak(), False
        previous = self.latest()
        yesterday = (today - timedelta(days=1)).isoformat()
        if previous and previous[0] == yesterday and previous[1] == 1:
            streak = int(previous[2]) + 1
        else:
            streak = 1
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        self.db.execute(
            """INSERT OR REPLACE INTO daily_log
            (day, learned, streak_day, topic, minutes, saved_at)
            VALUES (?, 1, ?, ?, ?, ?)""",
            (today.isoformat(), streak, topic.strip(), minutes, now)
        )
        self.db.commit()
        return streak, True

    def reconcile_missed_days(self):
        """Record missed calendar days only after those days have ended.

        Runs at launch, on resume, and at midnight. It also catches up days
        while the app was closed or the laptop was asleep.
        """
        latest = self.latest()
        if not latest:
            return 0

        latest_day = date.fromisoformat(latest[0])
        yesterday = date.today() - timedelta(days=1)
        if latest_day >= yesterday:
            return 0

        inserted = 0
        day = latest_day + timedelta(days=1)
        while day <= yesterday:
            missed_day = day.isoformat()
            cur = self.db.execute(
                """INSERT OR IGNORE INTO daily_log
                (day, learned, streak_day, topic, minutes, saved_at)
                VALUES (?, 0, 0, '', 0, ?)""",
                (missed_day, missed_day)
            )
            inserted += max(cur.rowcount, 0)
            day += timedelta(days=1)
        self.db.commit()
        return inserted

    def rows(self):
        return self.db.execute(
            """SELECT day, streak_day, topic, minutes, saved_at, learned
            FROM daily_log ORDER BY day DESC"""
        ).fetchall()

    def close(self):
        try:
            self.db.close()
        except sqlite3.Error:
            pass


class StudyDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Xác thực học tập")
        self.setModal(True)
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        title = QLabel("TRUNG THỰC VỚI CHÍNH MÌNH")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        q1 = QLabel("Bạn chắc chắn hôm nay mình đã học rồi chứ?")
        q1.setObjectName("question")
        layout.addWidget(q1)
        self.confirm = QPushButton("Tôi chắc chắn")
        self.confirm.setCheckable(True)
        self.confirm.setObjectName("choice")
        layout.addWidget(self.confirm)

        q2 = QLabel("Hôm nay bạn đã học kiến thức gì?")
        q2.setObjectName("question")
        layout.addWidget(q2)
        self.topic = QLineEdit()
        self.topic.setPlaceholderText("Ví dụ: Cây nhị phân tìm kiếm (BST)")
        layout.addWidget(self.topic)

        q3 = QLabel("Bạn đã dành bao nhiêu phút để học kiến thức đó?")
        q3.setObjectName("question")
        layout.addWidget(q3)
        self.minutes = QSpinBox()
        self.minutes.setRange(1, 1440)
        self.minutes.setValue(30)
        self.minutes.setSuffix(" phút")
        layout.addWidget(self.minutes)

        self.error = QLabel("")
        self.error.setObjectName("error")
        layout.addWidget(self.error)
        save = QPushButton("XÁC NHẬN VÀ LƯU STREAK")
        save.setObjectName("primary")
        save.clicked.connect(self.validate)
        layout.addWidget(save)

    def validate(self):
        if not self.confirm.isChecked():
            self.error.setText("Hãy xác nhận câu hỏi đầu tiên trước đã.")
        elif not self.topic.text().strip():
            self.error.setText("Hãy ghi rõ kiến thức bạn đã học.")
        else:
            self.accept()


class JournalDialog(QDialog):
    def __init__(self, rows, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Nhật ký streak")
        self.resize(850, 480)
        layout = QVBoxLayout(self)
        heading = QLabel("NHẬT KÝ STREAK")
        heading.setObjectName("dialogTitle")
        layout.addWidget(heading)
        table = QTableWidget(len(rows), 5)
        table.setHorizontalHeaderLabels(
            ["Ngày streak", "Kiến thức", "Thời gian học", "Thời điểm lưu", "Trạng thái"]
        )
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for r, row in enumerate(rows):
            day, streak, topic, minutes, saved, learned = row
            values = [
                str(streak) if learned else "—",
                topic if learned else "Không học",
                f"{minutes} phút" if learned else "—",
                saved.replace("T", " ") if learned else datetime.strptime(day, "%Y-%m-%d").strftime("%d/%m/%Y"),
                "Đã xác nhận" if learned else "Thất bại"
            ]
            for c, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(r, c, item)
        layout.addWidget(table)
        close = QPushButton("ĐÓNG")
        close.setObjectName("secondary")
        close.clicked.connect(self.accept)
        layout.addWidget(close)


class ShutdownPrompt(QDialog):
    def __init__(self, streak, late, parent=None):
        super().__init__(parent)
        self.setWindowTitle("CODE STREAK")
        self.setModal(True)
        self.setMinimumWidth(470)
        self.choice = None
        layout = QVBoxLayout(self)
        title = QLabel(
            f"HÃY ĐỌC DÙ CHỈ MỘT DÒNG CODE ĐỂ GIỮ CHUỖI {streak} NGÀY STREAK NHÉ!"
            if late else "HÔM NAY BẠN ĐÃ HỌC CHƯA?"
        )
        title.setObjectName("dialogTitle")
        title.setWordWrap(True)
        layout.addWidget(title)
        if late:
            sub = QLabel("Đã sau 22:00. Bạn vẫn có thể quay lại học trước khi quyết định.")
            sub.setObjectName("muted")
            layout.addWidget(sub)
            study = QPushButton("QUAY LẠI HỌC MỘT DÒNG CODE")
            study.setObjectName("primary")
            study.clicked.connect(lambda: self.finish("study"))
            giveup = QPushButton("TỪ BỎ")
            giveup.setObjectName("danger")
            giveup.clicked.connect(lambda: self.finish("giveup"))
            layout.addWidget(study)
            layout.addWidget(giveup)
        else:
            yes = QPushButton("HỌC RỒI")
            yes.setObjectName("primary")
            yes.clicked.connect(lambda: self.finish("yes"))
            no = QPushButton("CHƯA")
            no.setObjectName("danger")
            no.clicked.connect(lambda: self.finish("no"))
            layout.addWidget(yes)
            layout.addWidget(no)

    def finish(self, choice):
        self.choice = choice
        self.accept()


class ShutdownConfirmDialog(QDialog):
    """A separate, explicit confirmation before Windows is shut down."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Xác nhận tắt máy")
        self.setModal(True)
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        title = QLabel("BẠN ĐÃ SẴN SÀNG TẮT MÁY CHƯA?")
        title.setObjectName("dialogTitle")
        title.setWordWrap(True)
        layout.addWidget(title)
        message = QLabel(
            "CODE STREAK đã xử lý lựa chọn học tập của bạn.\n\n"
            "Chỉ khi nhấn nút bên dưới, Windows mới bắt đầu tắt máy."
        )
        message.setWordWrap(True)
        layout.addWidget(message)
        confirm = QPushButton("XÁC NHẬN TẮT MÁY")
        confirm.setObjectName("danger")
        confirm.clicked.connect(self.accept)
        cancel = QPushButton("HỦY — QUAY LẠI WINDOWS")
        cancel.setObjectName("secondary")
        cancel.clicked.connect(self.reject)
        layout.addWidget(confirm)
        layout.addWidget(cancel)


class ShutdownFilter(QAbstractNativeEventFilter):
    # Handles Windows shutdown, resume, and session-unlock messages delivered
    # to the main window. The global hotkey is handled by a dedicated thread.
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.session_notification_registered = False
        self.hwnd = None

    def register_session_notifications(self, hwnd):
        if sys.platform != "win32" or self.session_notification_registered:
            return
        self.hwnd = int(hwnd)
        register = ctypes.windll.wtsapi32.WTSRegisterSessionNotification
        register.argtypes = [wintypes.HWND, wintypes.DWORD]
        register.restype = wintypes.BOOL
        self.session_notification_registered = bool(register(wintypes.HWND(self.hwnd), 0))

    def close(self):
        if sys.platform == "win32" and self.session_notification_registered and self.hwnd:
            unregister = ctypes.windll.wtsapi32.WTSUnRegisterSessionNotification
            unregister.argtypes = [wintypes.HWND]
            unregister.restype = wintypes.BOOL
            unregister(wintypes.HWND(self.hwnd))
            self.session_notification_registered = False

    def nativeEventFilter(self, eventType, message):
        if sys.platform != "win32":
            return False, 0
        try:
            msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
            # Native Windows shutdown is intentionally not intercepted.
            # Users should use the dedicated "TAT MAY & LUU STREAK" shortcut
            # when they want the learning flow before powering off.
            if msg.message == 0x0218:  # WM_POWERBROADCAST
                # PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND,
                # and PBT_APMRESUMECRITICAL.
                if int(msg.wParam) in (0x0012, 0x0007, 0x0006):
                    self.window.schedule_resume_restore()
                return False, 0
            if msg.message == 0x02B1:  # WM_WTSSESSION_CHANGE
                if int(msg.wParam) == 0x0008:  # WTS_SESSION_UNLOCK
                    self.window.schedule_resume_restore()
                return False, 0
        except Exception:
            pass
        return False, 0


class HotkeyBridge(QObject):
    """Deliver a worker-thread hotkey event safely to the Qt GUI thread."""
    activated = Signal()


class GlobalHotkeyListener:
    """Listen for two global hotkeys on a dedicated Windows message thread.

    Alt+S asks the GUI thread to show the learning/shutdown prompt.
    Ctrl+Shift+X terminates the process directly from this worker thread so
    it still works if the Qt GUI thread is blocked or the window is frozen.
    """
    PROMPT_HOTKEY_ID = 0x4353
    EMERGENCY_HOTKEY_ID = 0x4354
    WM_HOTKEY = 0x0312
    WM_QUIT = 0x0012
    MOD_ALT = 0x0001
    MOD_CONTROL = 0x0002
    MOD_SHIFT = 0x0004
    MOD_NOREPEAT = 0x4000
    VK_S = 0x53
    VK_X = 0x58
    PM_NOREMOVE = 0x0000

    def __init__(self, callback):
        self.bridge = HotkeyBridge()
        self.bridge.activated.connect(callback, Qt.ConnectionType.QueuedConnection)
        self._ready = threading.Event()
        self._thread = threading.Thread(
            target=self._message_loop, name="CodeStreakGlobalHotkey", daemon=True
        )
        self._thread_id = 0
        self.registered = {"prompt": False, "emergency": False}
        self.error_codes = {"prompt": 0, "emergency": 0}
        self.error_message = ""

    def start(self):
        self._thread.start()
        self._ready.wait(3.0)
        return dict(self.registered)

    def _message_loop(self):
        user32 = None
        try:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

            kernel32.GetCurrentThreadId.argtypes = []
            kernel32.GetCurrentThreadId.restype = wintypes.DWORD
            user32.PeekMessageW.argtypes = [
                ctypes.POINTER(wintypes.MSG), wintypes.HWND,
                wintypes.UINT, wintypes.UINT, wintypes.UINT
            ]
            user32.PeekMessageW.restype = wintypes.BOOL
            user32.RegisterHotKey.argtypes = [
                wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT
            ]
            user32.RegisterHotKey.restype = wintypes.BOOL
            user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
            user32.UnregisterHotKey.restype = wintypes.BOOL
            user32.GetMessageW.argtypes = [
                ctypes.POINTER(wintypes.MSG), wintypes.HWND,
                wintypes.UINT, wintypes.UINT
            ]
            user32.GetMessageW.restype = ctypes.c_int

            msg = wintypes.MSG()
            # Create this thread's message queue before registering hotkeys.
            user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, self.PM_NOREMOVE)
            self._thread_id = int(kernel32.GetCurrentThreadId())
            # Two physical keys only: Alt + S. This retains the S key from
            # the earlier known-working Ctrl+Alt+S shortcut while removing Ctrl.
            prompt_modifiers = self.MOD_ALT | self.MOD_NOREPEAT
            emergency_modifiers = (
                self.MOD_CONTROL | self.MOD_SHIFT | self.MOD_NOREPEAT
            )

            self.registered["prompt"] = bool(user32.RegisterHotKey(
                None, self.PROMPT_HOTKEY_ID, prompt_modifiers, self.VK_S
            ))
            if not self.registered["prompt"]:
                self.error_codes["prompt"] = ctypes.get_last_error()

            self.registered["emergency"] = bool(user32.RegisterHotKey(
                None, self.EMERGENCY_HOTKEY_ID, emergency_modifiers, self.VK_X
            ))
            if not self.registered["emergency"]:
                self.error_codes["emergency"] = ctypes.get_last_error()

            # Start() can now report which shortcuts Windows accepted.
            self._ready.set()

            if not any(self.registered.values()):
                return

            while True:
                result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if result == 0:  # WM_QUIT
                    break
                if result == -1:
                    break
                if msg.message == self.WM_HOTKEY:
                    hotkey_id = int(msg.wParam)
                    if hotkey_id == self.PROMPT_HOTKEY_ID:
                        self.bridge.activated.emit()
                    elif hotkey_id == self.EMERGENCY_HOTKEY_ID:
                        # Intentional hard exit: don't wait for the Qt event
                        # loop, which may be unresponsive when this is needed.
                        # SQLite transactions are committed synchronously by
                        # the app; any currently uncommitted action may be lost.
                        os._exit(0)
        except Exception as exc:
            self.error_message = str(exc)
            self._ready.set()
        finally:
            if user32 is not None:
                for key, hotkey_id in (
                    ("prompt", self.PROMPT_HOTKEY_ID),
                    ("emergency", self.EMERGENCY_HOTKEY_ID),
                ):
                    if self.registered.get(key):
                        try:
                            user32.UnregisterHotKey(None, hotkey_id)
                        except Exception:
                            pass
            self.registered = {"prompt": False, "emergency": False}
            self._ready.set()

    def stop(self):
        if self._thread.is_alive() and self._thread_id:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            user32.PostThreadMessageW.argtypes = [
                wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
            ]
            user32.PostThreadMessageW.restype = wintypes.BOOL
            user32.PostThreadMessageW(self._thread_id, self.WM_QUIT, 0, 0)
            self._thread.join(timeout=2.0)


class MainWindow(QMainWindow):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.setWindowTitle("CODE STREAK")
        self.resize(900, 570)
        self.setMinimumSize(720, 480)

        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(34, 26, 34, 28)
        outer.setSpacing(18)

        top = QHBoxLayout()
        self.streak_label = QLabel()
        self.streak_label.setObjectName("streak")
        top.addWidget(self.streak_label)
        top.addStretch()
        journal = QPushButton("☷  NHẬT KÝ STREAK")
        journal.setObjectName("secondary")
        journal.clicked.connect(self.open_journal)
        top.addWidget(journal)
        outer.addLayout(top)

        outer.addStretch(1)
        flame = QLabel("🔥")
        flame.setAlignment(Qt.AlignmentFlag.AlignCenter)
        flame.setStyleSheet("font-size: 58px;")
        outer.addWidget(flame)
        self.quote = QLabel(random.choice(QUOTES))
        self.quote.setObjectName("quote")
        self.quote.setWordWrap(True)
        self.quote.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self.quote)
        hint = QLabel("MỘT NGÀY MỘT BƯỚC TIẾN BỘ")
        hint.setObjectName("muted")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(hint)
        outer.addStretch(1)

        bottom = QHBoxLayout()
        self.status = QLabel()
        self.status.setObjectName("muted")
        bottom.addWidget(self.status)
        bottom.addStretch()
        check = QPushButton("OK")
        check.setObjectName("primary")
        check.clicked.connect(self.close)
        bottom.addWidget(check)
        shutdown = QPushButton("TẮT MÁY & LƯU STREAK")
        shutdown.setObjectName("danger")
        shutdown.clicked.connect(self.run_shutdown_flow)
        bottom.addWidget(shutdown)
        outer.addLayout(bottom)

        self._allow_close = False
        self._system_shutdown_approved = False

        self.refresh()
        self.setStyleSheet(STYLE)

        # Reconcile past days and schedule an exact local-midnight check.
        self.store.reconcile_missed_days()
        self.refresh()
        self.midnight_timer = QTimer(self)
        self.midnight_timer.setSingleShot(True)
        self.midnight_timer.timeout.connect(self.on_midnight)
        self.schedule_midnight_check()

    def schedule_midnight_check(self):
        now = datetime.now()
        next_midnight = datetime.combine(
            date.today() + timedelta(days=1), datetime.min.time()
        )
        delay_ms = max(1000, int((next_midnight - now).total_seconds() * 1000) + 250)
        self.midnight_timer.start(delay_ms)

    def on_midnight(self):
        self.store.reconcile_missed_days()
        self.refresh()
        self.schedule_midnight_check()

    def closeEvent(self, event):
        # Avoid a second prompt after Windows has approved system shutdown.
        if self._allow_close or self._system_shutdown_approved:
            event.accept()
            return

        answer = QMessageBox.question(
            self,
            "Thoát CODE STREAK",
            "Bạn có chắc chắn muốn thoát CODE STREAK không?\n\n"
            "Ứng dụng sẽ không còn nhắc nhở cho đến lần khởi động tiếp theo.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            # In widget mode, closing the main window returns to the persistent
            # desktop widget instead of terminating the whole application.
            widget = getattr(self, "desktop_widget", None)
            if widget is not None and not getattr(widget, "widget_closed", False):
                event.accept()
                self._allow_close = False
                QTimer.singleShot(0, widget.return_to_desktop)
            else:
                self._allow_close = True
                event.accept()
                QApplication.instance().quit()
        else:
            event.ignore()

    def schedule_resume_restore(self):
        # Some laptops deliver the resume/unlock notification before the desktop
        # is ready. Retry briefly so the window is raised after the shell returns.
        for delay in (500, 1400, 2800):
            QTimer.singleShot(delay, self.restore_after_resume)

    def restore_after_resume(self):
        self.store.reconcile_missed_days()
        self.refresh()
        self.show()
        self.showNormal()
        self.raise_()
        self.activateWindow()
        if sys.platform == "win32":
            try:
                hwnd = int(self.winId())
                user32 = ctypes.windll.user32
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                user32.BringWindowToTop(hwnd)
                user32.SetForegroundWindow(hwnd)
            except Exception:
                pass

    def refresh(self):
        streak = self.store.current_streak()
        self.streak_label.setText(f"🔥  {streak} NGÀY STREAK")
        if self.store.completed_today():
            self.status.setText("Hôm nay đã xác nhận học. Hãy giữ lửa!")
        else:
            self.status.setText("Hôm nay bạn đã hoàn thành việc học chưa?")
        widget = getattr(self, "desktop_widget", None)
        if widget is not None:
            widget.refresh()

    def rotate_quote(self):
        self.quote.setText(random.choice(QUOTES))

    def open_journal(self):
        JournalDialog(self.store.rows(), self).exec()

    def cancel_active_modal(self):
        dialog = getattr(self, "_active_modal_dialog", None)
        if dialog is not None:
            try:
                dialog.reject()
            except RuntimeError:
                pass

    def confirm_study(self):
        dialog = StudyDialog(self)
        self._active_modal_dialog = dialog
        try:
            result = dialog.exec()
        finally:
            if getattr(self, "_active_modal_dialog", None) is dialog:
                self._active_modal_dialog = None

        if result != QDialog.DialogCode.Accepted:
            return False
        if getattr(self, "_shutdown_flow_cancelled", False):
            return False

        streak, created = self.store.save_study(
            dialog.topic.text(), dialog.minutes.value()
        )
        if getattr(self, "_shutdown_flow_cancelled", False):
            self.refresh()
            return True

        info = QMessageBox(self)
        info.setIcon(QMessageBox.Icon.Information)
        if created:
            info.setWindowTitle("Đã lưu streak")
            info.setText(
                f"🔥 STREAK {streak} NGÀY!\\nThông tin học tập đã được lưu vào nhật ký."
            )
        else:
            info.setWindowTitle("Đã xác nhận hôm nay")
            info.setText(f"Hôm nay đã có bản ghi. Streak hiện tại: {streak} ngày.")

        self._active_modal_dialog = info
        try:
            info.exec()
        finally:
            if getattr(self, "_active_modal_dialog", None) is info:
                self._active_modal_dialog = None
        self.refresh()
        return True

    def process_choice(self, choice):
        if choice in ("yes",):
            self.confirm_study()
        elif choice in ("no", "giveup"):
            # The streak is evaluated at midnight, not when this button is pressed.
            QApplication.instance().quit()
        elif choice == "study":
            QMessageBox.information(
                self, "Quay lại học",
                "Hãy quay lại học. Khi sẵn sàng, chọn “Trước khi tắt máy” để xác nhận."
            )

    def show_shutdown_prompt(self):
        self.restore_after_resume()
        self.manual_shutdown_check()

    def manual_shutdown_check(self):
        # Kept as a compatibility entry point for the legacy Alt+S shortcut.
        self.run_shutdown_flow()

    def _return_to_main_window(self):
        if getattr(self, "_shutdown_flow_cancelled", False):
            return
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def run_shutdown_flow(self):
        """Ask about learning, then require a second explicit shutdown approval."""
        self._shutdown_flow_cancelled = False

        if not self.store.completed_today():
            late = datetime.now().hour >= 22
            prompt = ShutdownPrompt(self.store.current_streak(), late, self)
            self._active_modal_dialog = prompt
            try:
                prompt_result = prompt.exec()
            finally:
                if getattr(self, "_active_modal_dialog", None) is prompt:
                    self._active_modal_dialog = None

            if self._shutdown_flow_cancelled:
                return
            if prompt_result != QDialog.DialogCode.Accepted:
                self._return_to_main_window()
                return

            choice = prompt.choice
            if choice == "yes":
                if not self.confirm_study():
                    if not self._shutdown_flow_cancelled:
                        self._return_to_main_window()
                    return
            elif choice in ("no", "giveup"):
                pass
            elif choice == "study":
                info = QMessageBox(self)
                info.setWindowTitle("Quay lại học")
                info.setText(
                    "Hãy quay lại học. Khi sẵn sàng, dùng nút TẮT MÁY & LƯU STREAK."
                )
                self._active_modal_dialog = info
                try:
                    info.exec()
                finally:
                    if getattr(self, "_active_modal_dialog", None) is info:
                        self._active_modal_dialog = None
                if self._shutdown_flow_cancelled:
                    return
                self._return_to_main_window()
                return
            else:
                self._return_to_main_window()
                return

        if self._shutdown_flow_cancelled:
            return

        confirm = ShutdownConfirmDialog(self)
        self._active_modal_dialog = confirm
        try:
            confirm_result = confirm.exec()
        finally:
            if getattr(self, "_active_modal_dialog", None) is confirm:
                self._active_modal_dialog = None

        if self._shutdown_flow_cancelled:
            return
        if confirm_result != QDialog.DialogCode.Accepted:
            self._return_to_main_window()
            return

        if sys.platform != "win32":
            QMessageBox.warning(
                self, "Không hỗ trợ",
                "Chức năng tắt máy tự động chỉ được hỗ trợ trên Windows."
            )
            self._return_to_main_window()
            return
        try:
            subprocess.Popen(
                ["shutdown.exe", "/s", "/t", "0"],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
            self._system_shutdown_approved = True
            self._allow_close = True
            QApplication.instance().quit()
        except Exception as exc:
            QMessageBox.critical(
                self, "Không thể tắt máy",
                f"Windows không nhận được lệnh tắt máy.\\n\\nChi tiết: {exc}"
            )
            self._return_to_main_window()

    def handle_shutdown_request(self):
        if self.store.completed_today():
            self._system_shutdown_approved = True
            return True
        late = datetime.now().hour >= 22
        dialog = ShutdownPrompt(self.store.current_streak(), late, self)
        dialog.exec()
        choice = dialog.choice
        if choice in ("yes",):
            if self.confirm_study():
                self._system_shutdown_approved = True
                return True
            return False
        if choice in ("no", "giveup"):
            self._system_shutdown_approved = True
            return True
        # "study" or closing the prompt means cancel shutdown and return to study.
        return False


class DesktopStreakWidget(QWidget):
    """Single-instance draggable widget that toggles with the main window."""
    def __init__(self, store, main_window):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.store = store
        self.main_window = main_window
        self._drag_offset = None
        self._press_pos = None
        self.widget_closed = False
        self.settings = QSettings("CODE_STREAK", "DesktopWidget")
        self.setObjectName("desktopStreakWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("CODE STREAK — Widget")
        self.setFixedSize(190, 72)

        shell = QFrame(self)
        shell.setObjectName("widgetShell")
        shell.setGeometry(0, 0, 190, 72)
        row = QHBoxLayout(shell)
        row.setContentsMargins(12, 8, 25, 8)
        row.setSpacing(10)

        flame = QLabel("🔥")
        flame.setStyleSheet("font-size: 34px; background: transparent;")
        flame.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(flame)

        text_col = QVBoxLayout()
        text_col.setSpacing(0)
        self.number = QLabel("0")
        self.number.setObjectName("widgetNumber")
        self.number.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.caption = QLabel("NGÀY STREAK")
        self.caption.setObjectName("widgetCaption")
        text_col.addWidget(self.number)
        text_col.addWidget(self.caption)
        row.addLayout(text_col, 1)

        self.close_button = QPushButton("×", self)
        self.close_button.setObjectName("widgetClose")
        self.close_button.setToolTip("Tắt widget CODE STREAK")
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.setFixedSize(18, 18)
        self.close_button.move(168, 3)
        self.close_button.clicked.connect(self.close_widget)

        self.setStyleSheet("""
            QFrame#widgetShell {
                background-color: rgba(24, 24, 24, 238);
                border: 1px solid #b85b20;
                border-radius: 16px;
            }
            QLabel#widgetNumber { color: #ff922e; font-size: 27px; font-weight: 900; background: transparent; }
            QLabel#widgetCaption { color: #dedede; font-size: 9px; font-weight: 800; background: transparent; }
            QPushButton#widgetClose {
                color: #aaaaaa; background: rgba(45,45,45,220); border: none;
                border-radius: 9px; padding: 0; font-size: 15px; font-weight: 700;
            }
            QPushButton#widgetClose:hover { color: white; background: #a83232; }
        """)
        self.refresh()
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self.refresh)
        self.update_timer.start(15000)
        self.restore_position()

    def restore_position(self):
        saved = self.settings.value("position")
        if saved is not None:
            try:
                point = saved
                screen = QApplication.primaryScreen()
                if screen and screen.availableGeometry().contains(point):
                    self.move(point)
                    return
            except Exception:
                pass
        self.move_to_default_position()

    def save_position(self):
        self.settings.setValue("position", self.pos())
        self.settings.sync()

    def move_to_default_position(self):
        screen = QApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.move(area.right() - self.width() - 24,
                      area.bottom() - self.height() - 60)

    def refresh(self):
        self.number.setText(str(self.store.current_streak()))

    def open_main_window(self):
        if self.widget_closed:
            return
        self.save_position()
        self.hide()
        if hasattr(self.main_window, "_ipc_set_mode"):
            self.main_window._ipc_set_mode("APP")
        self.main_window._shutdown_flow_cancelled = True
        self.main_window.refresh()
        self.main_window.showNormal()
        self.main_window.raise_()
        self.main_window.activateWindow()

    def return_to_desktop(self):
        if self.widget_closed:
            return
        if hasattr(self.main_window, "_ipc_set_mode"):
            self.main_window._ipc_set_mode("WIDGET")
        self.refresh()
        self.show()
        self.raise_()

    def close_widget(self):
        self.widget_closed = True
        self.save_position()
        self.update_timer.stop()
        self.hide()
        QApplication.instance().quit()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._drag_offset = self._press_pos - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            menu = QMenu(self)
            open_action = menu.addAction("Mở CODE STREAK")
            menu.addSeparator()
            exit_action = menu.addAction("Tắt widget")
            chosen = menu.exec(event.globalPosition().toPoint())
            if chosen == open_action:
                self.open_main_window()
            elif chosen == exit_action:
                self.close_widget()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            released = event.globalPosition().toPoint()
            if self._press_pos is not None and (released - self._press_pos).manhattanLength() < 6:
                self.open_main_window()
            else:
                self.save_position()
            self._drag_offset = None
            self._press_pos = None
            event.accept()


STYLE = """
QWidget { background: #101010; color: #f4f4f4; font-family: 'Segoe UI'; font-size: 14px; }
QMainWindow { background: #101010; }
QLabel#streak { color: #ff8a24; font-size: 21px; font-weight: 800; }
QLabel#quote { color: #ffffff; font-size: 25px; font-weight: 650; padding: 18px 50px; }
QLabel#muted { color: #9b9b9b; font-size: 12px; }
QLabel#dialogTitle { color: #ff8a24; font-size: 21px; font-weight: 800; padding: 8px 0; }
QLabel#question { color: #eeeeee; font-size: 14px; font-weight: 650; margin-top: 10px; }
QLabel#error { color: #ff6262; }
QPushButton { border: 1px solid #414141; border-radius: 9px; padding: 11px 17px; font-weight: 700; }
QPushButton:hover { border-color: #ff8a24; }
QPushButton#primary { background: #ff8a24; color: #17110b; border: none; }
QPushButton#primary:hover { background: #ffa64f; }
QPushButton#secondary { background: #242424; color: #f3f3f3; }
QPushButton#danger { background: #421d1d; color: #ffb5b5; border: 1px solid #733333; }
QLineEdit, QSpinBox { background: #1d1d1d; border: 1px solid #444; border-radius: 7px; padding: 10px; }
QTableWidget { background: #181818; gridline-color: #333; border: 1px solid #333; }
QHeaderView::section { background: #272727; color: #ffad62; padding: 9px; border: none; font-weight: 700; }
QTableWidget::item { padding: 7px; }
"""

class SingleInstance(QObject):
    """Owns the one-instance lock and forwards later launches over IPC."""
    command_received = Signal(str)

    SERVER_NAME = "CODE_STREAK_SINGLE_INSTANCE_V1142"
    LOCK_NAME = "CODE_STREAK_SINGLE_INSTANCE_V1142.lock"

    def __init__(self, parent=None):
        super().__init__(parent)
        temp_dir = Path(os.environ.get("TEMP", str(Path.home())))
        self.lock = QLockFile(str(temp_dir / self.LOCK_NAME))
        self.lock.setStaleLockTime(30000)

        self.server = QLocalServer(self)
        self.server.newConnection.connect(self._handle_connection)
        self._buffers = {}
        self.is_primary = False

    def start_or_forward(self, command):
        # Only the process holding QLockFile may create a UI.
        if self.lock.tryLock(0):
            self.is_primary = True
            if not self.server.listen(self.SERVER_NAME):
                QLocalServer.removeServer(self.SERVER_NAME)
                if not self.server.listen(self.SERVER_NAME):
                    self.lock.unlock()
                    self.is_primary = False
                    return False
            return True

        # A later process forwards a command and never creates another UI.
        payload = (command.strip().upper() + "\n").encode("utf-8")
        for _ in range(3):
            client = QLocalSocket()
            client.connectToServer(self.SERVER_NAME)
            if client.waitForConnected(700):
                client.write(payload)
                client.waitForBytesWritten(700)
                client.disconnectFromServer()
                return False
            client.abort()
        return False

    def _handle_connection(self):
        while self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection()
            self._buffers[sock] = bytearray()
            sock.readyRead.connect(lambda s=sock: self._read_socket(s))
            sock.disconnected.connect(lambda s=sock: self._drop_socket(s))
            if sock.bytesAvailable():
                self._read_socket(sock)

    def _read_socket(self, sock):
        if sock not in self._buffers:
            self._buffers[sock] = bytearray()
        self._buffers[sock].extend(bytes(sock.readAll()))
        while b"\n" in self._buffers[sock]:
            raw, _, rest = self._buffers[sock].partition(b"\n")
            self._buffers[sock] = bytearray(rest)
            command = raw.decode("utf-8", errors="ignore").strip().upper()
            if command in ("APP", "SHUTDOWN", "WIDGET"):
                self.command_received.emit(command)

    def _drop_socket(self, sock):
        self._buffers.pop(sock, None)
        sock.deleteLater()

    def release(self):
        self.server.close()
        if self.lock.isLocked():
            self.lock.unlock()


def main():
    shutdown_flow_mode = "--shutdown-flow" in sys.argv[1:]
    widget_mode = "--widget" in sys.argv[1:]

    app = QApplication(sys.argv)
    app.setApplicationName("CODE STREAK")
    app.setWindowIcon(QIcon(str(APP_DIR / "flame.ico")))
    app.setQuitOnLastWindowClosed(False)

    instance = SingleInstance(app)
    initial_command = (
        "WIDGET" if widget_mode
        else "SHUTDOWN" if shutdown_flow_mode
        else "APP"
    )
    if not instance.start_or_forward(initial_command):
        return

    store = Store()
    window = MainWindow(store)
    mode_state = {"mode": initial_command}
    desktop_widget = None
    window._ipc_mode_state = mode_state
    window._ipc_set_mode = lambda mode: mode_state.__setitem__("mode", mode)
    window._shutdown_flow_cancelled = False

    def show_widget():
        nonlocal desktop_widget
        window._shutdown_flow_cancelled = True
        window.cancel_active_modal()
        if desktop_widget is None or desktop_widget.widget_closed:
            desktop_widget = DesktopStreakWidget(store, window)
            window.desktop_widget = desktop_widget
        window.hide()
        desktop_widget.refresh()
        desktop_widget.show()
        desktop_widget.raise_()
        mode_state["mode"] = "WIDGET"

    def show_app():
        if mode_state["mode"] == "WIDGET":
            return
        window._shutdown_flow_cancelled = True
        window.cancel_active_modal()
        mode_state["mode"] = "APP"
        window.showNormal()
        window.raise_()
        window.activateWindow()

    def start_shutdown():
        if mode_state["mode"] in ("WIDGET", "SHUTDOWN"):
            return
        mode_state["mode"] = "SHUTDOWN"
        window._shutdown_flow_cancelled = False
        window.hide()
        QTimer.singleShot(0, window.run_shutdown_flow)

    def handle_instance_command(command):
        command = command.upper().strip()
        current_mode = mode_state["mode"]
        if command == "WIDGET":
            show_widget()
        elif command == "APP":
            if current_mode != "WIDGET":
                show_app()
        elif command == "SHUTDOWN":
            if current_mode not in ("WIDGET", "SHUTDOWN"):
                start_shutdown()

    instance.command_received.connect(handle_instance_command)

    if widget_mode:
        show_widget()
    elif shutdown_flow_mode:
        window.hide()
        QTimer.singleShot(300, window.run_shutdown_flow)
    else:
        window.show()

    if sys.platform == "win32":
        native_filter = ShutdownFilter(window)
        app.installNativeEventFilter(native_filter)
        app._shutdown_filter = native_filter
        hwnd = window.winId()
        native_filter.register_session_notifications(hwnd)

        hotkey_listener = GlobalHotkeyListener(window.show_shutdown_prompt)
        hotkey_status = hotkey_listener.start()
        app._global_hotkey_listener = hotkey_listener
        failures = []
        if not hotkey_status.get("prompt"):
            code = hotkey_listener.error_codes.get("prompt", 0)
            suffix = f" (mã Windows {code})" if code else ""
            failures.append("Alt + S" + suffix)
        if not hotkey_status.get("emergency"):
            code = hotkey_listener.error_codes.get("emergency", 0)
            suffix = f" (mã Windows {code})" if code else ""
            failures.append("Ctrl + Shift + X" + suffix)
        if failures and not widget_mode:
            window.status.setText(
                "Không đăng ký được: " + "; ".join(failures) + "."
            )
        app.aboutToQuit.connect(hotkey_listener.stop)
        app.aboutToQuit.connect(native_filter.close)

    app.aboutToQuit.connect(store.close)
    app.aboutToQuit.connect(instance.release)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
