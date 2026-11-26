# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'instances.ui'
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

from qfluentwidgets import (BodyLabel, LineEdit, ListWidget, PushButton,
    SwitchButton)

class Ui_InstancesPage(object):
    def setupUi(self, InstancesPage):
        if not InstancesPage.objectName():
            InstancesPage.setObjectName(u"InstancesPage")
        InstancesPage.resize(700, 420)
        self.verticalLayout = QVBoxLayout(InstancesPage)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.path_label = BodyLabel(InstancesPage)
        self.path_label.setObjectName(u"path_label")

        self.verticalLayout.addWidget(self.path_label)

        self.path_row = QHBoxLayout()
        self.path_row.setObjectName(u"path_row")
        self.path_edit = LineEdit(InstancesPage)
        self.path_edit.setObjectName(u"path_edit")
        self.path_edit.setReadOnly(True)

        self.path_row.addWidget(self.path_edit)

        self.browse_button = PushButton(InstancesPage)
        self.browse_button.setObjectName(u"browse_button")

        self.path_row.addWidget(self.browse_button)


        self.verticalLayout.addLayout(self.path_row)

        self.options_row = QHBoxLayout()
        self.options_row.setObjectName(u"options_row")
        self.isolation_label = BodyLabel(InstancesPage)
        self.isolation_label.setObjectName(u"isolation_label")

        self.options_row.addWidget(self.isolation_label)

        self.isolation_switch = SwitchButton(InstancesPage)
        self.isolation_switch.setObjectName(u"isolation_switch")

        self.options_row.addWidget(self.isolation_switch)

        self.horizontalSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.options_row.addItem(self.horizontalSpacer)

        self.refresh_button = PushButton(InstancesPage)
        self.refresh_button.setObjectName(u"refresh_button")

        self.options_row.addWidget(self.refresh_button)


        self.verticalLayout.addLayout(self.options_row)

        self.version_list = ListWidget(InstancesPage)
        self.version_list.setObjectName(u"version_list")

        self.verticalLayout.addWidget(self.version_list)

        self.edit_button = PushButton(InstancesPage)
        self.edit_button.setObjectName(u"edit_button")

        self.verticalLayout.addWidget(self.edit_button)


        self.retranslateUi(InstancesPage)

        QMetaObject.connectSlotsByName(InstancesPage)
    # setupUi

    def retranslateUi(self, InstancesPage):
        self.path_label.setText(QCoreApplication.translate("InstancesPage", u".minecraft directory", None))
        self.path_edit.setPlaceholderText(QCoreApplication.translate("InstancesPage", u"No .minecraft directory selected", None))
        self.browse_button.setText(QCoreApplication.translate("InstancesPage", u"Browse...", None))
        self.isolation_label.setText(QCoreApplication.translate("InstancesPage", u"Version isolation", None))
        self.refresh_button.setText(QCoreApplication.translate("InstancesPage", u"Rescan", None))
        self.edit_button.setText(QCoreApplication.translate("InstancesPage", u"Edit selected version", None))
        pass
    # retranslateUi

