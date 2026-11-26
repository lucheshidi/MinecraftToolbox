# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'version_edit.ui'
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
    QVBoxLayout, QWidget)

from qfluentwidgets import (BodyLabel, ComboBox, ListWidget, PrimaryPushButton,
    PushButton)

class Ui_VersionEditPage(object):
    def setupUi(self, VersionEditPage):
        if not VersionEditPage.objectName():
            VersionEditPage.setObjectName(u"VersionEditPage")
        VersionEditPage.resize(700, 420)
        self.verticalLayout = QVBoxLayout(VersionEditPage)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.title_label = BodyLabel(VersionEditPage)
        self.title_label.setObjectName(u"title_label")

        self.verticalLayout.addWidget(self.title_label)

        self.type_combo = ComboBox(VersionEditPage)
        self.type_combo.setObjectName(u"type_combo")

        self.verticalLayout.addWidget(self.type_combo)

        self.list = ListWidget(VersionEditPage)
        self.list.setObjectName(u"list")

        self.verticalLayout.addWidget(self.list)

        self.button_row = QHBoxLayout()
        self.button_row.setObjectName(u"button_row")
        self.toggle_button = PushButton(VersionEditPage)
        self.toggle_button.setObjectName(u"toggle_button")

        self.button_row.addWidget(self.toggle_button)

        self.delete_button = PushButton(VersionEditPage)
        self.delete_button.setObjectName(u"delete_button")

        self.button_row.addWidget(self.delete_button)

        self.import_button = PrimaryPushButton(VersionEditPage)
        self.import_button.setObjectName(u"import_button")

        self.button_row.addWidget(self.import_button)


        self.verticalLayout.addLayout(self.button_row)


        self.retranslateUi(VersionEditPage)

        QMetaObject.connectSlotsByName(VersionEditPage)
    # setupUi

    def retranslateUi(self, VersionEditPage):
        self.title_label.setText(QCoreApplication.translate("VersionEditPage", u"No version selected", None))
        self.toggle_button.setText(QCoreApplication.translate("VersionEditPage", u"Enable / Disable", None))
        self.delete_button.setText(QCoreApplication.translate("VersionEditPage", u"Delete", None))
        self.import_button.setText(QCoreApplication.translate("VersionEditPage", u"Import...", None))
        pass
    # retranslateUi

