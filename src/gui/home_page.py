# -*- coding: utf-8 -*-
"""Home page: pick an installed version and launch it (layout lives in src/ui/home.ui)."""
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import QFileDialog, QWidget
from qfluentwidgets import FluentIcon

from src.controller import AppController, AppError
from src.gui import notify
from src.gui.workers import TaskRunner
from src.ui.ui_home import Ui_Home

YGGDRASIL_TEMPLATES = {
    "LittleSkin": "https://littleskin.cn/api/yggdrasil",
    "Custom": "",
}


class HomePage(QWidget, Ui_Home):
    def __init__(self, controller: AppController, runner: TaskRunner = None, parent=None):
        super().__init__(parent)
        self.setObjectName("home")
        self.controller = controller
        self.runner = runner or TaskRunner()
        self.last_error = ""
        self.launching = False
        self._ids = []
        self._progress_state = None
        self.setupUi(self)
        self._setup_auth_ui()
        self.launch_progress.setUseAni(False)
        self.launch_button.setIcon(FluentIcon.PLAY)
        self.launch_button.clicked.connect(self.launch_game)
        self.refresh()

    def _setup_auth_ui(self):
        self.microsoft_client_id_edit.setText(self.controller.microsoft_client_id)
        self.microsoft_client_id_edit.textChanged.connect(
            lambda value: self._update_config(microsoft_client_id=value.strip())
        )
        self.microsoft_login_button.clicked.connect(self._login_microsoft)
        self.offline_username_edit.setText(self.controller.player_name)
        self.offline_login_button.clicked.connect(self._login_offline)
        self.yggdrasil_server_edit.setText(self.controller.yggdrasil_server)
        for name, server in YGGDRASIL_TEMPLATES.items():
            self.yggdrasil_template_combo.addItem(name, userData=server)
        self._sync_yggdrasil_template(self.controller.yggdrasil_server)
        self.yggdrasil_template_combo.currentIndexChanged.connect(
            self._select_yggdrasil_template
        )
        self.yggdrasil_server_edit.textChanged.connect(
            self._on_yggdrasil_server_changed
        )
        self.yggdrasil_client_id_edit.setText(self.controller.yggdrasil_client_id)
        self.yggdrasil_client_id_edit.textChanged.connect(
            lambda value: self._update_config(yggdrasil_client_id=value.strip())
        )
        self.authlib_path_edit.setText(self.controller.authlib_injector_path)
        self.authlib_path_edit.textChanged.connect(
            lambda value: self._update_config(authlib_injector_path=value.strip())
        )
        self.yggdrasil_login_button.clicked.connect(self._login_yggdrasil)
        self.account_combo.currentIndexChanged.connect(self._select_account)
        self.remove_account_button.clicked.connect(self._remove_account)
        self.browse_authlib_button.clicked.connect(self._browse_authlib_injector)
        self.refresh_accounts()

    def _sync_yggdrasil_template(self, server: str):
        index = self.yggdrasil_template_combo.findData(server)
        if index < 0:
            index = self.yggdrasil_template_combo.findText("Custom")
        self.yggdrasil_template_combo.blockSignals(True)
        self.yggdrasil_template_combo.setCurrentIndex(index)
        self.yggdrasil_template_combo.blockSignals(False)

    def _select_yggdrasil_template(self, index: int):
        if index < 0:
            return
        server = self.yggdrasil_template_combo.itemData(index)
        if server:
            self.yggdrasil_server_edit.setText(server)

    def _on_yggdrasil_server_changed(self, server: str):
        self._update_config(yggdrasil_server=server.strip())
        template_index = self.yggdrasil_template_combo.findData(server.strip())
        if template_index < 0:
            template_index = self.yggdrasil_template_combo.findText("Custom")
        if self.yggdrasil_template_combo.currentIndex() != template_index:
            self.yggdrasil_template_combo.blockSignals(True)
            self.yggdrasil_template_combo.setCurrentIndex(template_index)
            self.yggdrasil_template_combo.blockSignals(False)

    def refresh_accounts(self):
        current_id = self.controller.selected_account_id
        self.account_combo.blockSignals(True)
        self.account_combo.clear()
        self.account_combo.addItem("Offline player", userData="")
        for account in self.controller.accounts:
            auth_label = (
                "Offline" if account["auth_type"] == "offline"
                else account["auth_type"]
            )
            label = f"{account['username']} ({auth_label})"
            self.account_combo.addItem(label, userData=account["id"])
        index = max(0, self.account_combo.findData(current_id))
        self.account_combo.setCurrentIndex(index)
        self.account_combo.blockSignals(False)
        self._show_account_status()

    def _show_account_status(self):
        account = next(
            (
                item for item in self.controller.accounts
                if item["id"] == self.controller.selected_account_id
            ),
            None,
        )
        self.remove_account_button.setEnabled(account is not None)
        if account is None:
            self.account_status.setText(
                f"Offline player: {self.controller.player_name}"
            )
        elif account["auth_type"] == "offline":
            self.account_status.setText(f"Using offline account {account['username']}")
        elif self.controller.auth_session is None:
            self.account_status.setText(
                f"{account['username']} is saved. Sign in again to use this account."
            )
        else:
            self.account_status.setText(
                f"Signed in as {self.controller.auth_session.username}"
            )

    def _select_account(self, index: int):
        if index < 0:
            return
        try:
            self.controller.select_account(self.account_combo.itemData(index) or "")
        except AppError as error:
            self.last_error = str(error)
            notify.show_error(self, str(error))
            self.refresh_accounts()
            return
        account = next(
            (
                item for item in self.controller.accounts
                if item["id"] == self.controller.selected_account_id
            ),
            None,
        )
        if account:
            self.microsoft_client_id_edit.setText(self.controller.microsoft_client_id)
            self.yggdrasil_server_edit.setText(self.controller.yggdrasil_server)
            self.yggdrasil_client_id_edit.setText(
                self.controller.yggdrasil_client_id
            )
            self.auth_tabs.setCurrentIndex(
                {"microsoft": 0, "yggdrasil": 1, "offline": 2}[
                    account["auth_type"]
                ]
            )
            if account["auth_type"] == "offline":
                self.offline_username_edit.setText(account["username"])
        else:
            self.offline_username_edit.setText(self.controller.player_name)
        self._show_account_status()

    def _update_config(self, **values):
        for key, value in values.items():
            setattr(self.controller, key, value)
        try:
            self.controller.save_config()
        except AppError as error:
            self.last_error = str(error)
            self.account_status.setText(str(error))
            notify.show_error(self, str(error))

    def _login_microsoft(self):
        self._update_config(
            microsoft_client_id=self.microsoft_client_id_edit.text().strip()
        )
        self.microsoft_login_button.setEnabled(False)
        self.runner.start_task(
            "Microsoft sign-in",
            lambda token, report: self.controller.login_microsoft(report, token),
            self._signed_in,
            self._login_failed,
            self._login_cancelled,
            self._auth_progress,
        )

    def _login_yggdrasil(self):
        self._update_config(
            yggdrasil_server=self.yggdrasil_server_edit.text().strip(),
            yggdrasil_client_id=self.yggdrasil_client_id_edit.text().strip(),
        )
        self.yggdrasil_login_button.setEnabled(False)
        self.runner.start_task(
            "Yggdrasil OAuth sign-in",
            lambda token, report: self.controller.login_yggdrasil_oauth(
                report, token
            ),
            self._signed_in,
            self._login_failed,
            self._login_cancelled,
            self._auth_progress,
        )

    def _login_offline(self):
        try:
            account = self.controller.use_offline_account(
                self.offline_username_edit.text()
            )
        except AppError as error:
            self.last_error = str(error)
            self.account_status.setText(str(error))
            notify.show_error(self, str(error))
            return
        self.refresh_accounts()
        notify.show_success(self, f"Using offline account {account['username']}")

    def _auth_progress(self, text: str, _done: int, _total: int):
        self.account_status.setText(text)

    def _signed_in(self, session):
        self.microsoft_login_button.setEnabled(True)
        self.yggdrasil_login_button.setEnabled(True)
        self.refresh_accounts()
        notify.show_success(self, f"Signed in as {session.username}")

    def _login_failed(self, message: str):
        self.microsoft_login_button.setEnabled(True)
        self.yggdrasil_login_button.setEnabled(True)
        self.last_error = message
        self.account_status.setText(message)
        notify.show_error(self, message)

    def _login_cancelled(self):
        self.microsoft_login_button.setEnabled(True)
        self.yggdrasil_login_button.setEnabled(True)
        self._show_account_status()

    def _remove_account(self):
        account_id = self.controller.selected_account_id
        if not account_id:
            return
        try:
            self.controller.remove_account(account_id)
        except AppError as error:
            self.last_error = str(error)
            notify.show_error(self, str(error))
            return
        self.refresh_accounts()

    def _browse_authlib_injector(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select authlib-injector JAR",
            self.controller.authlib_injector_path,
            "JAR files (*.jar);;All files (*)",
        )
        if path:
            self.authlib_path_edit.setText(path)

    def refresh(self, select: str = ""):
        """Reload the installed-version list; ``select`` (or the last launched one) is preselected."""
        want = select or self.select_version.currentText() or self.controller.last_version
        self._ids = []
        self.select_version.clear()
        if self.controller.mc_path:
            try:
                self._ids = [v.id for v in self.controller.local_versions() if v.has_json]
            except AppError as e:
                self.last_error = str(e)
        self.select_version.addItems(self._ids)
        if want in self._ids:
            self.select_version.setCurrentIndex(self._ids.index(want))
        elif self._ids:
            self.select_version.setCurrentIndex(0)

    def _on_progress(self, text: str, done: int, total: int):
        self._progress_state = (text, done, total)
        if self.isVisible():
            self._apply_progress(text, done, total)

    def _apply_progress(self, text: str, done: int, total: int):
        status = f"{text} ({done}/{total})" if total else text
        if self.launch_status.text() != status:
            self.launch_status.setText(status)
        maximum = total or 0
        if self.launch_progress.maximum() != maximum:
            self.launch_progress.setRange(0, maximum)
        if total and self.launch_progress.value() != done:
            self.launch_progress.setValue(done)

    def showEvent(self, event: QShowEvent):
        super().showEvent(event)
        if self._progress_state is not None:
            self._apply_progress(*self._progress_state)

    def _fail(self, msg: str):
        self.launching = False
        self.launch_button.setEnabled(True)
        self.launch_progress.setVisible(False)
        self.last_error = msg
        self.launch_status.setText(msg)
        notify.show_error(self, msg)

    def _cancelled(self):
        self.launching = False
        self.launch_button.setEnabled(True)
        self.launch_progress.setVisible(False)
        self.launch_status.setText("Launch cancelled")

    def launch_game(self):
        if self.launching:
            return
        idx = self.select_version.currentIndex()
        if not self._ids or idx < 0:
            return self._fail("No installed version: install one on the Download page first")
        vid = self._ids[idx]
        selected_account = self.account_combo.currentData()
        if selected_account:
            account = next(
                (
                    item for item in self.controller.accounts
                    if item["id"] == selected_account
                ),
                None,
            )
            if (
                account
                and account["auth_type"] != "offline"
                and self.controller.auth_session is None
            ):
                message = (
                    f"Sign in to the saved {account['auth_type']} account "
                    f"'{account['username']}' before launching"
                )
                self.last_error = message
                self.launch_status.setText(message)
                notify.show_error(self, message)
                return
        self.launching = True
        self.last_error = ""
        self.launch_button.setEnabled(False)
        self.launch_progress.setVisible(True)
        self.launch_progress.setRange(0, 0)
        self.launch_status.setText(f"Preparing {vid}...")
        self.runner.start_task(
            f"Launch {vid}",
            lambda token, report: self.controller.launch(
                vid, report, cancellation=token
            ),
            lambda proc: self._started(vid, proc),
            self._fail,
            self._cancelled,
            self._on_progress,
        )

    def _started(self, vid: str, proc):
        self.launching = False
        self.launch_button.setEnabled(True)
        self.launch_progress.setVisible(False)
        text = f"Started {vid} (pid {getattr(proc, 'pid', '?')})"
        if self.controller.last_launch_save_error:
            text += f"; {self.controller.last_launch_save_error}"
        self.launch_status.setText(text)
        if self.controller.last_launch_save_error:
            notify.show_error(self, text)
        else:
            notify.show_success(self, text)
