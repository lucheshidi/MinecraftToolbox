# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'download.ui'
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
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QListWidgetItem, QSizePolicy,
    QSpacerItem, QVBoxLayout, QWidget)

from qfluentwidgets import (BodyLabel, CaptionLabel, CheckBox, ComboBox,
    ListWidget, PrimaryPushButton, ProgressBar, StrongBodyLabel)

class Ui_DownloadPage(object):
    def setupUi(self, DownloadPage):
        if not DownloadPage.objectName():
            DownloadPage.setObjectName(u"DownloadPage")
        DownloadPage.resize(700, 480)
        self.verticalLayout = QVBoxLayout(DownloadPage)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.source_row = QHBoxLayout()
        self.source_row.setObjectName(u"source_row")
        self.source_label = BodyLabel(DownloadPage)
        self.source_label.setObjectName(u"source_label")

        self.source_row.addWidget(self.source_label)

        self.source_combo = ComboBox(DownloadPage)
        self.source_combo.setObjectName(u"source_combo")

        self.source_row.addWidget(self.source_combo)

        self.source_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.source_row.addItem(self.source_spacer)


        self.verticalLayout.addLayout(self.source_row)

        self.game_label = StrongBodyLabel(DownloadPage)
        self.game_label.setObjectName(u"game_label")

        self.verticalLayout.addWidget(self.game_label)

        self.game_row = QHBoxLayout()
        self.game_row.setObjectName(u"game_row")
        self.version_combo = ComboBox(DownloadPage)
        self.version_combo.setObjectName(u"version_combo")
        self.version_combo.setMinimumSize(QSize(200, 0))

        self.game_row.addWidget(self.version_combo)

        self.snapshot_check = CheckBox(DownloadPage)
        self.snapshot_check.setObjectName(u"snapshot_check")

        self.game_row.addWidget(self.snapshot_check)

        self.game_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.game_row.addItem(self.game_spacer)


        self.verticalLayout.addLayout(self.game_row)

        self.loader_label = StrongBodyLabel(DownloadPage)
        self.loader_label.setObjectName(u"loader_label")

        self.verticalLayout.addWidget(self.loader_label)

        self.loader_row = QHBoxLayout()
        self.loader_row.setObjectName(u"loader_row")
        self.loader_list = ListWidget(DownloadPage)
        self.loader_list.setObjectName(u"loader_list")
        self.loader_list.setMaximumSize(QSize(260, 230))

        self.loader_row.addWidget(self.loader_list)

        self.loader_detail = QVBoxLayout()
        self.loader_detail.setObjectName(u"loader_detail")
        self.loader_version_combo = ComboBox(DownloadPage)
        self.loader_version_combo.setObjectName(u"loader_version_combo")

        self.loader_detail.addWidget(self.loader_version_combo)

        self.loader_note = BodyLabel(DownloadPage)
        self.loader_note.setObjectName(u"loader_note")
        self.loader_note.setWordWrap(True)

        self.loader_detail.addWidget(self.loader_note)

        self.fabric_api_check = CheckBox(DownloadPage)
        self.fabric_api_check.setObjectName(u"fabric_api_check")
        self.fabric_api_check.setChecked(True)

        self.loader_detail.addWidget(self.fabric_api_check)

        self.fabric_api_note = CaptionLabel(DownloadPage)
        self.fabric_api_note.setObjectName(u"fabric_api_note")
        self.fabric_api_note.setWordWrap(True)

        self.loader_detail.addWidget(self.fabric_api_note)

        self.detail_spacer = QSpacerItem(20, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.loader_detail.addItem(self.detail_spacer)


        self.loader_row.addLayout(self.loader_detail)


        self.verticalLayout.addLayout(self.loader_row)

        self.progress = ProgressBar(DownloadPage)
        self.progress.setObjectName(u"progress")
        self.progress.setVisible(False)

        self.verticalLayout.addWidget(self.progress)

        self.status_label = BodyLabel(DownloadPage)
        self.status_label.setObjectName(u"status_label")

        self.verticalLayout.addWidget(self.status_label)

        self.install_button = PrimaryPushButton(DownloadPage)
        self.install_button.setObjectName(u"install_button")

        self.verticalLayout.addWidget(self.install_button)

        self.verticalSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.verticalLayout.addItem(self.verticalSpacer)


        self.retranslateUi(DownloadPage)

        QMetaObject.connectSlotsByName(DownloadPage)
    # setupUi

    def retranslateUi(self, DownloadPage):
        self.source_label.setText(QCoreApplication.translate("DownloadPage", u"Download source", None))
        self.game_label.setText(QCoreApplication.translate("DownloadPage", u"1. Minecraft version", None))
        self.version_combo.setPlaceholderText(QCoreApplication.translate("DownloadPage", u"Loading versions...", None))
        self.snapshot_check.setText(QCoreApplication.translate("DownloadPage", u"Show snapshots", None))
        self.loader_label.setText(QCoreApplication.translate("DownloadPage", u"2. Mod loader (optional)", None))
        self.loader_version_combo.setPlaceholderText(QCoreApplication.translate("DownloadPage", u"Loader version", None))
        self.loader_note.setText("")
        self.fabric_api_check.setText(QCoreApplication.translate("DownloadPage", u"Also install Fabric API (recommended)", None))
        self.fabric_api_note.setText(QCoreApplication.translate("DownloadPage", u"Fabric API is a library that most Fabric mods depend on. It is a mod, not a mod loader, so it goes into the mods folder.", None))
        self.status_label.setText("")
        self.install_button.setText(QCoreApplication.translate("DownloadPage", u"Install", None))
        pass
    # retranslateUi

