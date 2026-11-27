# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'home.ui'
##
## Created by: Qt User Interface Compiler version 6.12.0
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QFormLayout, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QSizePolicy, QSpacerItem,
    QTabWidget, QVBoxLayout, QWidget)

from qfluentwidgets import (BodyLabel, ComboBox, LineEdit, PrimaryPushButton,
    ProgressBar, PushButton, TitleLabel)

class Ui_Home(object):
    def setupUi(self, Home):
        if not Home.objectName():
            Home.setObjectName(u"Home")
        Home.resize(950, 636)
        self.gridLayout = QGridLayout(Home)
        self.gridLayout.setObjectName(u"gridLayout")
        self.news = QFrame(Home)
        self.news.setObjectName(u"news")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.news.sizePolicy().hasHeightForWidth())
        self.news.setSizePolicy(sizePolicy)
        self.news.setMinimumSize(QSize(0, 0))
        self.news.setFrameShape(QFrame.Shape.StyledPanel)
        self.news.setFrameShadow(QFrame.Shadow.Raised)

        self.gridLayout.addWidget(self.news, 3, 2, 1, 1)

        self.verticalSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

        self.gridLayout.addItem(self.verticalSpacer, 2, 1, 1, 1)

        self.titletext = TitleLabel(Home)
        self.titletext.setObjectName(u"titletext")
        self.titletext.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.gridLayout.addWidget(self.titletext, 0, 1, 1, 2)

        self.launch_progress = ProgressBar(Home)
        self.launch_progress.setObjectName(u"launch_progress")
        self.launch_progress.setVisible(False)

        self.gridLayout.addWidget(self.launch_progress, 7, 1, 1, 2)

        self.launch_status = BodyLabel(Home)
        self.launch_status.setObjectName(u"launch_status")

        self.gridLayout.addWidget(self.launch_status, 8, 1, 1, 2)

        self.select_version = ComboBox(Home)
        self.select_version.setObjectName(u"select_version")

        self.gridLayout.addWidget(self.select_version, 6, 1, 1, 1)

        self.launch_button = PrimaryPushButton(Home)
        self.launch_button.setObjectName(u"launch_button")

        self.gridLayout.addWidget(self.launch_button, 6, 2, 1, 1)

        self.auth_frame = QFrame(Home)
        self.auth_frame.setObjectName(u"auth_frame")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Minimum)
        sizePolicy1.setHorizontalStretch(0)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.auth_frame.sizePolicy().hasHeightForWidth())
        self.auth_frame.setSizePolicy(sizePolicy1)
        self.auth_frame.setMinimumSize(QSize(0, 0))
        self.auth_frame.setMaximumSize(QSize(350, 16777215))
        self.auth_frame.setFrameShape(QFrame.Shape.NoFrame)
        self.auth_frame.setFrameShadow(QFrame.Shadow.Plain)
        self.auth_frame_layout = QVBoxLayout(self.auth_frame)
        self.auth_frame_layout.setObjectName(u"auth_frame_layout")
        self.auth_frame_layout.setContentsMargins(8, 8, 8, 8)
        self.auth_tabs = QTabWidget(self.auth_frame)
        self.auth_tabs.setObjectName(u"auth_tabs")
        sizePolicy2 = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        sizePolicy2.setHorizontalStretch(0)
        sizePolicy2.setVerticalStretch(0)
        sizePolicy2.setHeightForWidth(self.auth_tabs.sizePolicy().hasHeightForWidth())
        self.auth_tabs.setSizePolicy(sizePolicy2)
        self.microsoft_tab = QWidget()
        self.microsoft_tab.setObjectName(u"microsoft_tab")
        self.microsoft_form = QFormLayout(self.microsoft_tab)
        self.microsoft_form.setObjectName(u"microsoft_form")
        self.microsoft_client_id_label = QLabel(self.microsoft_tab)
        self.microsoft_client_id_label.setObjectName(u"microsoft_client_id_label")

        self.microsoft_form.setWidget(0, QFormLayout.ItemRole.LabelRole, self.microsoft_client_id_label)

        self.microsoft_client_id_edit = LineEdit(self.microsoft_tab)
        self.microsoft_client_id_edit.setObjectName(u"microsoft_client_id_edit")

        self.microsoft_form.setWidget(0, QFormLayout.ItemRole.FieldRole, self.microsoft_client_id_edit)

        self.microsoft_oauth_help = QLabel(self.microsoft_tab)
        self.microsoft_oauth_help.setObjectName(u"microsoft_oauth_help")
        self.microsoft_oauth_help.setWordWrap(True)

        self.microsoft_form.setWidget(1, QFormLayout.ItemRole.SpanningRole, self.microsoft_oauth_help)

        self.microsoft_login_button = PushButton(self.microsoft_tab)
        self.microsoft_login_button.setObjectName(u"microsoft_login_button")

        self.microsoft_form.setWidget(2, QFormLayout.ItemRole.FieldRole, self.microsoft_login_button)

        self.auth_tabs.addTab(self.microsoft_tab, "")
        self.yggdrasil_tab = QWidget()
        self.yggdrasil_tab.setObjectName(u"yggdrasil_tab")
        self.yggdrasil_form = QFormLayout(self.yggdrasil_tab)
        self.yggdrasil_form.setObjectName(u"yggdrasil_form")
        self.yggdrasil_template_label = QLabel(self.yggdrasil_tab)
        self.yggdrasil_template_label.setObjectName(u"yggdrasil_template_label")

        self.yggdrasil_form.setWidget(0, QFormLayout.ItemRole.LabelRole, self.yggdrasil_template_label)

        self.yggdrasil_template_combo = ComboBox(self.yggdrasil_tab)
        self.yggdrasil_template_combo.setObjectName(u"yggdrasil_template_combo")

        self.yggdrasil_form.setWidget(0, QFormLayout.ItemRole.FieldRole, self.yggdrasil_template_combo)

        self.yggdrasil_server_label = QLabel(self.yggdrasil_tab)
        self.yggdrasil_server_label.setObjectName(u"yggdrasil_server_label")

        self.yggdrasil_form.setWidget(1, QFormLayout.ItemRole.LabelRole, self.yggdrasil_server_label)

        self.yggdrasil_server_edit = LineEdit(self.yggdrasil_tab)
        self.yggdrasil_server_edit.setObjectName(u"yggdrasil_server_edit")

        self.yggdrasil_form.setWidget(1, QFormLayout.ItemRole.FieldRole, self.yggdrasil_server_edit)

        self.yggdrasil_client_id_label = QLabel(self.yggdrasil_tab)
        self.yggdrasil_client_id_label.setObjectName(u"yggdrasil_client_id_label")

        self.yggdrasil_form.setWidget(2, QFormLayout.ItemRole.LabelRole, self.yggdrasil_client_id_label)

        self.yggdrasil_client_id_edit = LineEdit(self.yggdrasil_tab)
        self.yggdrasil_client_id_edit.setObjectName(u"yggdrasil_client_id_edit")

        self.yggdrasil_form.setWidget(2, QFormLayout.ItemRole.FieldRole, self.yggdrasil_client_id_edit)

        self.yggdrasil_oauth_help = QLabel(self.yggdrasil_tab)
        self.yggdrasil_oauth_help.setObjectName(u"yggdrasil_oauth_help")
        self.yggdrasil_oauth_help.setWordWrap(True)

        self.yggdrasil_form.setWidget(3, QFormLayout.ItemRole.FieldRole, self.yggdrasil_oauth_help)

        self.authlib_path_label = QLabel(self.yggdrasil_tab)
        self.authlib_path_label.setObjectName(u"authlib_path_label")

        self.yggdrasil_form.setWidget(4, QFormLayout.ItemRole.LabelRole, self.authlib_path_label)

        self.authlib_path_layout = QHBoxLayout()
        self.authlib_path_layout.setObjectName(u"authlib_path_layout")
        self.authlib_path_edit = LineEdit(self.yggdrasil_tab)
        self.authlib_path_edit.setObjectName(u"authlib_path_edit")

        self.authlib_path_layout.addWidget(self.authlib_path_edit)

        self.browse_authlib_button = PushButton(self.yggdrasil_tab)
        self.browse_authlib_button.setObjectName(u"browse_authlib_button")

        self.authlib_path_layout.addWidget(self.browse_authlib_button)


        self.yggdrasil_form.setLayout(4, QFormLayout.ItemRole.FieldRole, self.authlib_path_layout)

        self.yggdrasil_login_button = PushButton(self.yggdrasil_tab)
        self.yggdrasil_login_button.setObjectName(u"yggdrasil_login_button")

        self.yggdrasil_form.setWidget(5, QFormLayout.ItemRole.FieldRole, self.yggdrasil_login_button)

        self.auth_tabs.addTab(self.yggdrasil_tab, "")
        self.offline_tab = QWidget()
        self.offline_tab.setObjectName(u"offline_tab")
        self.offline_form = QFormLayout(self.offline_tab)
        self.offline_form.setObjectName(u"offline_form")
        self.offline_username_label = QLabel(self.offline_tab)
        self.offline_username_label.setObjectName(u"offline_username_label")

        self.offline_form.setWidget(0, QFormLayout.ItemRole.LabelRole, self.offline_username_label)

        self.offline_username_edit = LineEdit(self.offline_tab)
        self.offline_username_edit.setObjectName(u"offline_username_edit")

        self.offline_form.setWidget(0, QFormLayout.ItemRole.FieldRole, self.offline_username_edit)

        self.offline_login_button = PushButton(self.offline_tab)
        self.offline_login_button.setObjectName(u"offline_login_button")

        self.offline_form.setWidget(1, QFormLayout.ItemRole.FieldRole, self.offline_login_button)

        self.auth_tabs.addTab(self.offline_tab, "")

        self.auth_frame_layout.addWidget(self.auth_tabs)

        self.account_row = QHBoxLayout()
        self.account_row.setObjectName(u"account_row")
        self.account_label = QLabel(self.auth_frame)
        self.account_label.setObjectName(u"account_label")

        self.account_row.addWidget(self.account_label)

        self.account_combo = ComboBox(self.auth_frame)
        self.account_combo.setObjectName(u"account_combo")

        self.account_row.addWidget(self.account_combo)

        self.remove_account_button = PushButton(self.auth_frame)
        self.remove_account_button.setObjectName(u"remove_account_button")

        self.account_row.addWidget(self.remove_account_button)


        self.auth_frame_layout.addLayout(self.account_row)

        self.account_status = QLabel(self.auth_frame)
        self.account_status.setObjectName(u"account_status")
        sizePolicy2.setHeightForWidth(self.account_status.sizePolicy().hasHeightForWidth())
        self.account_status.setSizePolicy(sizePolicy2)
        self.account_status.setMinimumSize(QSize(0, 0))
        self.account_status.setWordWrap(True)

        self.auth_frame_layout.addWidget(self.account_status)


        self.gridLayout.addWidget(self.auth_frame, 3, 1, 2, 1)


        self.retranslateUi(Home)

        self.auth_tabs.setCurrentIndex(1)


        QMetaObject.connectSlotsByName(Home)
    # setupUi

    def retranslateUi(self, Home):
        Home.setWindowTitle(QCoreApplication.translate("Home", u"Minecraft Toolbox", None))
        self.titletext.setText(QCoreApplication.translate("Home", u"Welcome to Minecraft Toolbox!", None))
        self.launch_status.setText("")
        self.select_version.setPlaceholderText(QCoreApplication.translate("Home", u"Select ...", None))
        self.launch_button.setText(QCoreApplication.translate("Home", u"Launch Game", None))
        self.microsoft_client_id_label.setText(QCoreApplication.translate("Home", u"Application ID", None))
        self.microsoft_client_id_edit.setPlaceholderText(QCoreApplication.translate("Home", u"Microsoft Entra client ID", None))
        self.microsoft_oauth_help.setText(QCoreApplication.translate("Home", u"Sign in and consent in your browser. Register a desktop app with the http://localhost redirect URI.", None))
        self.microsoft_login_button.setText(QCoreApplication.translate("Home", u"Add / sign in", None))
        self.auth_tabs.setTabText(self.auth_tabs.indexOf(self.microsoft_tab), QCoreApplication.translate("Home", u"Microsoft", None))
        self.yggdrasil_template_label.setText(QCoreApplication.translate("Home", u"Server template", None))
        self.yggdrasil_server_label.setText(QCoreApplication.translate("Home", u"Server", None))
        self.yggdrasil_server_edit.setPlaceholderText(QCoreApplication.translate("Home", u"https://auth.example/api/yggdrasil", None))
        self.yggdrasil_client_id_label.setText(QCoreApplication.translate("Home", u"OAuth client ID", None))
        self.yggdrasil_client_id_edit.setPlaceholderText(QCoreApplication.translate("Home", u"LittleSkin OAuth application client ID", None))
        self.yggdrasil_oauth_help.setText(QCoreApplication.translate("Home", u"Create an OAuth app in LittleSkin and request device-flow allowlisting.", None))
        self.authlib_path_label.setText(QCoreApplication.translate("Home", u"Authlib-injector", None))
        self.authlib_path_edit.setPlaceholderText(QCoreApplication.translate("Home", u"authlib-injector JAR path", None))
        self.browse_authlib_button.setText(QCoreApplication.translate("Home", u"Browse...", None))
        self.yggdrasil_login_button.setText(QCoreApplication.translate("Home", u"Add / sign in", None))
        self.auth_tabs.setTabText(self.auth_tabs.indexOf(self.yggdrasil_tab), QCoreApplication.translate("Home", u"Yggdrasil", None))
        self.offline_username_label.setText(QCoreApplication.translate("Home", u"Player name", None))
        self.offline_username_edit.setPlaceholderText(QCoreApplication.translate("Home", u"1-16 letters, numbers, or underscores", None))
        self.offline_login_button.setText(QCoreApplication.translate("Home", u"Use offline account", None))
        self.auth_tabs.setTabText(self.auth_tabs.indexOf(self.offline_tab), QCoreApplication.translate("Home", u"Offline", None))
        self.account_label.setText(QCoreApplication.translate("Home", u"Account", None))
        self.remove_account_button.setText(QCoreApplication.translate("Home", u"Remove", None))
        self.account_status.setText("")
    # retranslateUi

